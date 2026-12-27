"""End-to-end Mock tests for all 20 games (0 fallback!) + Modular Web HTTP/SSE/Action + Replay persistence."""

from __future__ import annotations

import asyncio
import json
import urllib.request
from pathlib import Path

import pytest

from agent_casino.games import GAME_REGISTRY
from agent_casino.replay import compute_leaderboard, list_replays, load_replay
from agent_casino.runner import run_match
from agent_casino.web import WebDashboardServer, build_dashboard_html


def test_registry_has_all_23_games() -> None:
    assert len(GAME_REGISTRY) == 23
    for expected in (
        "gomoku", "go", "chess", "chinese_checkers", "doudizhu", "mahjong",
        "uno", "holdem", "blackjack", "pd", "undercover", "werewolf",
        "balatro", "gwent", "hearthstone", "pokemon", "mars", "monopoly", "civ", "sanguosha",
        "tft", "battlegrounds", "backpack",
    ):
        assert expected in GAME_REGISTRY


@pytest.mark.parametrize("game_key", list(GAME_REGISTRY.keys()))
async def test_all_games_mock_e2e_zero_fallback(game_key: str, tmp_path: Path) -> None:
    opts = {}
    if game_key in ("gomoku", "go"):
        opts["board_size"] = 9
    if game_key == "chess":
        opts["max_moves"] = 24
    if game_key == "chinese_checkers":
        opts["max_turns"] = 36
    if game_key in ("holdem", "blackjack"):
        opts["hands"] = 2
    if game_key in ("pd", "monopoly", "sanguosha", "tft", "battlegrounds", "backpack"):
        opts["rounds"] = 4
    if game_key == "mars":
        opts["gens"] = 3
    if game_key == "civ":
        opts["turns"] = 5

    result = await run_match(
        game_key,
        options=opts,
        seed=42,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert result.game == game_key
    assert result.fallback_count == 0, f"{game_key} had {result.fallback_count} fallbacks!"
    assert result.summary
    assert len(result.events) >= 2
    assert result.replay_jsonl and Path(result.replay_jsonl).exists()
    assert result.replay_md and Path(result.replay_md).exists()

    meta, events = load_replay(result.game_id, tmp_path)
    assert meta["game"] == game_key
    assert len(events) == len(result.events)


async def test_web_dashboard_static_sse_and_post_action(tmp_path: Path) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    srv = WebDashboardServer(host="127.0.0.1", port=0, title="Test Casino v1.0")
    url = srv.start()
    try:
        srv.publish({"seq": 1, "kind": "game_start", "game": "mahjong", "payload": {"title": "测试麻将"}})

        with opener.open(f"{url}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert "/static/app.js" in html

        for mod in ("app.js", "render_boards.js", "render_cards.js", "audio.js"):
            with opener.open(f"{url}/static/{mod}", timeout=5) as resp:
                js = resp.read().decode("utf-8")
                assert resp.status == 200 and len(js) > 100

        with opener.open(f"{url}/state", timeout=5) as resp:
            st = json.loads(resp.read().decode("utf-8"))
            assert st["event_count"] == 1

        # Test bidirectional POST /api/action through WebActionBridge
        fut = srv.action_bridge.open_prompt(
            turn_id="R1S1-web1",
            player_id="p1",
            player_name="人类",
            game="gomoku",
            phase="move",
            prompt="落子",
            buttons=[{"label": "H8", "action": {"coord": "H8"}}],
            board_clickable=True,
        )
        req = urllib.request.Request(
            f"{url}/api/action",
            data=json.dumps({"turn_id": "R1S1-web1", "action": {"coord": "H8"}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=5) as resp:
            ack = json.loads(resp.read().decode("utf-8"))
            assert ack["ok"] is True

        got = await asyncio.wait_for(fut, timeout=2.0)
        assert got == {"coord": "H8"}
        srv.action_bridge.close_prompt("R1S1-web1")

        with opener.open(f"{url}/events", timeout=5) as resp:
            line = resp.readline().decode("utf-8").strip()
            assert line.startswith("data: ")
            parsed = json.loads(line[len("data: ") :])
            assert parsed["seq"] == 1
    finally:
        srv.stop()

    assert "app.js" in build_dashboard_html("Check")


async def test_replay_list_interview_and_elo_leaderboard(tmp_path: Path) -> None:
    res1 = await run_match(
        "pd",
        options={"rounds": 2},
        seed=7,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
        persona="trash_talk",
        interview=True,
    )
    assert res1.interviews and len(res1.interviews) == 2
    md_text = Path(res1.replay_md).read_text(encoding="utf-8")  # type: ignore[arg-type]
    assert "## 🎤 赛后采访" in md_text

    await run_match("gomoku", options={"board_size": 9}, seed=9, enable_web=False, replay_dir=tmp_path, quiet=True)
    replays = list_replays(tmp_path)
    assert len(replays) == 2

    board = compute_leaderboard(tmp_path)
    assert board["total_games"] == 2
    assert len(board["leaderboard"]) >= 2
    # Elo ratings shifted away from initial 1200.0 after matches
    elos = [r["elo"] for r in board["leaderboard"]]
    assert any(e != 1200.0 for e in elos)
    assert all(r["tier"] in ("👑宗师", "💎大师", "🥇钻石", "🥈黄金", "🥉白银") for r in board["leaderboard"])


def test_web_server_ignores_client_connection_reset_quietly(capsys: pytest.CaptureFixture[str]) -> None:
    import socket
    import struct
    import time

    srv = WebDashboardServer(port=0, title="RST Silence Test")
    srv.start()
    try:
        # Simulate browser pre-connect / tab-close sending TCP RST before sending request bytes
        s = socket.create_connection(("127.0.0.1", srv.actual_port), timeout=2.0)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        s.close()
        time.sleep(0.15)
    finally:
        srv.stop()

    captured = capsys.readouterr()
    assert "ConnectionResetError" not in captured.err
    assert "Exception occurred during processing of request" not in captured.err
