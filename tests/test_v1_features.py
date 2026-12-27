"""Unit tests for v1.0 upgrades: Herdr multi-workspace & Codex Esc skip, Poker 4 variants + WSOP + blinds-up,
Mahjong xuezhan, Sanguosha 12 generals & spoiler masking, inbox folding, and friendly seat errors."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_casino.games.balatro import JOKER_CATALOG
from agent_casino.games.civ import CIV_HEXES
from agent_casino.games.hearthstone import HS_CARDS
from agent_casino.games.holdem import compute_wsop_equities, evaluate_omaha
from agent_casino.games.mars import MARS_HEXES, MARS_PROJECTS
from agent_casino.games.monopoly import BOARD_24
from agent_casino.games.sanguosha import GENERALS, build_95_sgs_deck, can_play_as_sha, can_play_as_shan, circular_distance
from agent_casino.herdr import HerdrClient, is_harmless_update_prompt
from agent_casino.models import PlayerInfo, TurnRequest
from agent_casino.runner import run_match
from agent_casino.seats import build_web_buttons, fold_inbox_messages, parse_seat_token, parse_seats_arg
from agent_casino.web.server import sanitize_event_for_human


def test_friendly_seat_error_for_unknown_herdr_kind() -> None:
    with pytest.raises(ValueError) as exc_info:
        parse_seat_token("herdr:cfuse")
    msg = str(exc_info.value)
    assert "attach:cfuse" in msg
    assert "herdr:claude:cfuse" in msg


def test_codex_update_prompt_safety_filter() -> None:
    # Safe update banner -> True
    assert is_harmless_update_prompt("Update available 0.42.0 -> 0.43.0\nPress esc to skip")
    # Dangerous prompts -> strictly False!
    assert not is_harmless_update_prompt("Do you trust this folder? Press Enter or esc to cancel")
    assert not is_harmless_update_prompt("Update available - please sign in to continue (esc to cancel)")
    assert not is_harmless_update_prompt("Allow execution of dangerous command? esc to cancel")


async def test_multi_workspace_discover_live_agents() -> None:
    class MultiWsClient(HerdrClient):
        async def run(self, *args, **kwargs):
            if args[:2] == ("workspace", "list"):
                return 0, '{"result":{"workspaces":[{"workspace_id":"w1"},{"workspace_id":"w2"}]}}', ""
            if args[:2] == ("agent", "list"):
                return 0, '{"result":{"agents":[{"agent":"codex","pane_id":"w2:p3","tab_id":"w2:t2","agent_status":"idle"}]}}', ""
            if args[:2] == ("tab", "list"):
                ws = args[args.index("--workspace") + 1] if "--workspace" in args else "w1"
                if ws == "w2":
                    return 0, '{"result":{"tabs":[{"tab_id":"w2:t2","label":"my-codex-tab"}]}}', ""
                return 0, '{"result":{"tabs":[{"tab_id":"w1:t1","label":"main"}]}}', ""
            if args[:2] == ("pane", "list"):
                ws = args[args.index("--workspace") + 1] if "--workspace" in args else "w1"
                if ws == "w2":
                    return 0, '{"result":{"panes":[{"pane_id":"w2:p3","tab_id":"w2:t2","workspace_id":"w2","agent":"codex","agent_status":"idle"}]}}', ""
                return 0, '{"result":{"panes":[{"pane_id":"w1:p1","tab_id":"w1:t1","workspace_id":"w1"}]}}', ""
            return 0, "", ""

    client = MultiWsClient(binary="/bin/true")
    targets = await client.discover_live_agents()
    assert any(t.pane_id == "w2:p3" and t.tab_label == "my-codex-tab" for t in targets)
    resolved = await client.resolve_attach_target("my-codex-tab")
    assert resolved.pane_id == "w2:p3" and resolved.workspace_id == "w2"


async def test_codex_blocked_update_auto_sends_single_esc() -> None:
    class UpdateBannerClient(HerdrClient):
        def __init__(self) -> None:
            super().__init__(binary="/bin/true")
            self.sent_keys: list[tuple[str, ...]] = []

        async def run(self, *args, **kwargs):
            if args[:2] == ("agent", "start"):
                return 1, '{"error":{"code":"agent_blocked","message":"blocked"}}', ""
            if args[:2] == ("pane", "read"):
                return 0, "Codex CLI\nUpdate available: v0.99\nPress esc to skip", ""
            if args[:2] == ("pane", "send-keys"):
                self.sent_keys.append(args)
                return 0, "", ""
            if args[:2] == ("agent", "wait"):
                return 0, '{"result":{"status":"idle"}}', ""
            return 0, "", ""

    c = UpdateBannerClient()
    tgt = await c._start_agent_when_ready("c-codex", "codex", "w8:p9", "casino:test")
    assert tgt.pane_id == "w8:p9"
    assert len(c.sent_keys) == 1 and "escape" in c.sent_keys[0]


def test_inbox_folding_above_12() -> None:
    msgs = [f"事件-{i}" for i in range(1, 16)]
    folded = fold_inbox_messages(msgs)
    assert len(folded) == 9  # 1 folded summary + 8 recent
    assert "已折叠早期 7 条动态" in folded[0]
    assert folded[-1] == "事件-15"


def test_omaha_strict_2_plus_3_and_wsop_equities() -> None:
    # 4 hearts on board, only 1 heart in Omaha hand -> CANNOT make flush!
    cat, _, name = evaluate_omaha(["A♥", "K♠", "Q♦", "J♣"], ["2♥", "5♥", "9♥", "T♥", "3♣"])
    assert cat < 5 and name != "同花"

    # 2 hearts in hand + 3 hearts on board -> Flush!
    cat2, _, name2 = evaluate_omaha(["A♥", "7♥", "Q♦", "J♣"], ["2♥", "5♥", "9♥", "T♠", "3♣"])
    assert cat2 == 5 and name2 == "同花"

    eq = compute_wsop_equities({"P1": ["A♠", "A♥"], "P2": ["2♣", "7♦"]}, [], set(), variant="nlh", samples=80, seed=1)
    assert eq["P1"] > eq["P2"] and abs(eq["P1"] + eq["P2"] - 100.0) < 0.5


@pytest.mark.parametrize("variant", ["nlh", "omaha", "draw5", "stud5"])
async def test_poker_all_4_variants_and_blinds_up(variant: str, tmp_path: Path) -> None:
    res = await run_match(
        "holdem",
        options={"variant": variant, "hands": 4, "blinds_up": 2},
        seed=17,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert res.fallback_count == 0
    assert res.stats["variant"] == variant
    levels = res.stats["blind_levels"]
    if len(levels) >= 3:
        assert levels[2][1] == levels[0][1] * 2  # Blinds doubled after 2 hands!


async def test_mahjong_xuezhan_mode(tmp_path: Path) -> None:
    res = await run_match(
        "mahjong",
        options={"mode": "xuezhan"},
        seed=42,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert res.fallback_count == 0
    assert res.stats["mode"] == "xuezhan"


def test_new_games_catalog_invariants_and_sanguosha_skills() -> None:
    assert len(JOKER_CATALOG) == 17
    assert len(HS_CARDS) == 20
    assert len(MARS_HEXES) == 19
    assert len(MARS_PROJECTS) == 24
    assert len(BOARD_24) == 24
    assert len(CIV_HEXES) == 37
    assert len(GENERALS) == 12
    assert len(build_95_sgs_deck()) == 95

    # 关羽武圣 (red card as 杀) & 赵云龙胆 (杀<->闪)
    red_peach = {"name": "桃", "suit": "♥", "red": True}
    sha_card = {"name": "杀", "suit": "♠", "red": False}
    shan_card = {"name": "闪", "suit": "♦", "red": True}
    assert can_play_as_sha(red_peach, "guanyu")
    assert can_play_as_sha(shan_card, "zhaoyun")
    assert can_play_as_shan(sha_card, "zhaoyun")

    # Circular distance with horses
    p_map = {
        "A": {"equip": {"horse_minus": {"name": "赤兔"}, "horse_plus": None}},
        "B": {"equip": {"horse_minus": None, "horse_plus": {"name": "的卢"}}},
        "C": {"equip": {"horse_minus": None, "horse_plus": None}},
        "D": {"equip": {"horse_minus": None, "horse_plus": None}},
    }
    assert circular_distance(["A", "B", "C", "D"], "A", "C", p_map) == 1  # base 2 - 1(赤兔) = 1
    assert circular_distance(["A", "B", "C", "D"], "C", "B", p_map) == 2  # base 1 + 1(的卢) = 2


def test_human_spoiler_masking_and_web_buttons() -> None:
    ev = {
        "seq": 2,
        "kind": "action",
        "game": "holdem",
        "payload": {"state": {"equities": {"P1": 80.0, "P2": 20.0}}},
    }
    masked = sanitize_event_for_human(ev, has_human=True)
    assert masked["payload"]["state"]["equities"] == {}

    req = TurnRequest(
        turn_id="T1",
        game="gomoku",
        player_id="p1",
        player_name="人类",
        phase="move",
        prompt="落子",
        schema_hint='{"coord":"H8"}',
        fallback_action={"coord": "H8"},
        context={"scored_moves": ["H8", "I7"]},
    )
    btns = build_web_buttons(req)
    assert len(btns) == 2 and btns[0]["action"] == {"coord": "H8"}
