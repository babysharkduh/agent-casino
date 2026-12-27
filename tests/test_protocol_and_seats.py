"""Unit tests for Turn-ID protocol, seat parsing/truncation, inbox batching, and Herdr guards."""

from __future__ import annotations

import pytest

from agent_casino.games import get_game_class
from agent_casino.herdr import AgentBlockedError, HerdrClient, HerdrError, HerdrTarget
from agent_casino.models import PlayerInfo, TurnRequest
from agent_casino.protocol import build_turn_prompt, format_action_line, parse_turn_action, strip_ansi
from agent_casino.seats import HerdrSeat, Seat, fit_seats_to_game, parse_seat_token, parse_seats_arg


def test_parse_turn_action_ignores_old_turns_ansi_and_prompt_examples() -> None:
    turn_id = "R2S5-abcd"
    raw = (
        "\x1b[32m旧回合输出\x1b[0m\n"
        'CASINO_ACTION[R1S1-0000]: {"coord": "A1"}\n'
        f'最后一行必须严格以 `CASINO_ACTION[{turn_id}]: ` 开头并紧跟单行合法 JSON。\n'
        f'示例: CASINO_ACTION[{turn_id}]: {{"coord": "<coord>"}}\n'
        "\x1b[1;35m分析：中心位置 H8 控制力最强，先占天元，再考虑 H9。\x1b[0m\n"
        f'\x1b[33mCASINO_ACTION[{turn_id}]: {{"coord": "H7"}}\x1b[0m\n'
        "等一下，再复核一下，H8 更好！\n"
        f'\x1b[36mCASINO_ACTION[{turn_id}]: {{"coord": "H8"}}\x1b[0m\n'
    )
    parsed = parse_turn_action(raw, turn_id)
    assert parsed is not None
    assert parsed.turn_id == turn_id
    assert parsed.action == {"coord": "H8"}
    assert "H8" in parsed.thought
    assert "\x1b" not in strip_ansi(raw)


def test_parse_turn_action_opencode_stripped_brackets() -> None:
    turn_id = "R10S19-5c71"
    opencode_screen = (
        "  ┃  【回复要求】\n"
        f"  ┃  `CASINO_ACTION[{turn_id}]: ` 开头并紧跟单行合法 JSON。\n"
        '  ┃  JSON 结构说明：{"san": "Nf3"}\n'
        "  ┃\n\n"
        "     + Thought: 987ms\n\n"
        "     被 Bg4+ 将军，白方走 Ke1 回中心，脱离牵制线。\n\n"
        '     CASINO_ACTIONR9S17-c854: {"san": "b3"}\n'
        f'     CASINO_ACTION{turn_id}: {{"san": "Ke1"}}\n\n'
        "     ▣  Build · DeepSeek V4.1 Flash 1214 · 1.7s\n"
    )
    parsed = parse_turn_action(opencode_screen, turn_id)
    assert parsed is not None
    assert parsed.action == {"san": "Ke1"}
    assert "Ke1" in parsed.thought
    assert "+ Thought:" not in parsed.thought


def test_parse_seat_tokens_and_truncation() -> None:
    specs = parse_seats_arg("attach:claude-1:张三,herdr:codex:李四,human:我,mock:老六:aggressive,mock:多余Bot:passive")
    assert len(specs) == 5
    assert specs[0].kind == "attach" and specs[0].target == "claude-1" and specs[0].alias == "张三"
    assert specs[1].kind == "herdr" and specs[1].target == "codex" and specs[1].alias == "李四"
    assert specs[2].kind == "human" and specs[2].alias == "我"
    assert specs[3].kind == "mock" and specs[3].alias == "老六" and specs[3].style == "aggressive"

    # Gomoku max 2 -> truncates 5 to 2 with warning
    gomoku_meta = get_game_class("gomoku").meta
    fitted, warns = fit_seats_to_game(specs, gomoku_meta)
    assert len(fitted) == 2
    assert warns and "忽略多余席位" in warns[0]

    # Chinese Checkers discrete counts (2, 3, 6): 5 seats -> truncates to 3
    cc_meta = get_game_class("chinese_checkers").meta
    fitted_cc, warns_cc = fit_seats_to_game(specs, cc_meta)
    assert len(fitted_cc) == 3
    assert warns_cc and "2/3/6" in warns_cc[0]

    # Fewer than min_players raises ValueError
    with pytest.raises(ValueError):
        fit_seats_to_game([parse_seat_token("mock:solo")], get_game_class("doudizhu").meta)


async def test_seat_inbox_batching_retry_and_fallback() -> None:
    class FlakySeat(Seat):
        def __init__(self) -> None:
            super().__init__(PlayerInfo("p1", "Flaky", "mock"), max_retries=2)
            self.calls: list[tuple[list[str], str | None]] = []

        async def _raw_turn(self, req, inbox, retry_feedback=None):
            self.calls.append((list(inbox), retry_feedback))
            if len(self.calls) == 1:
                return {"x": 999}, "首次尝试", ""
            return {"x": 2}, "纠错成功", ""

    seat = FlakySeat()
    seat.notify("玩家2出了3")
    seat.notify("玩家3要不起")
    req = TurnRequest(
        turn_id="T1",
        game="test",
        player_id="p1",
        player_name="Flaky",
        phase="play",
        prompt="choose x",
        schema_hint='{"x": 1}',
        fallback_action={"x": 1},
    )
    resp = await seat.request_action(req, validator=lambda a: (a.get("x") in (1, 2), "x 必须为 1 或 2"))
    assert resp.action == {"x": 2}
    assert not resp.fallback_used
    assert resp.retries == 1
    assert seat.calls[0][0] == ["玩家2出了3", "玩家3要不起"]
    assert seat.calls[1][0] == []
    assert seat.calls[1][1] is not None


async def test_herdr_self_attach_forbidden_and_blocked_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HERDR_PANE_ID", "pane-self-99")
    client = HerdrClient(binary="/bin/true")
    with pytest.raises(HerdrError, match="禁止自附着"):
        await client.resolve_attach_target("pane-self-99")

    # Blocked agent immediately falls back cleanly
    class BlockedClient(HerdrClient):
        async def prompt_for_action(self, *args, **kwargs):
            raise AgentBlockedError("agent_blocked")

    hseat = HerdrSeat(
        PlayerInfo("p1", "H", "attach", pane_id="pane-1"),
        client=BlockedClient(binary="/bin/true"),
        target=HerdrTarget(pane_id="pane-1", agent_name="a1"),
    )
    req = TurnRequest(
        turn_id="T2",
        game="gomoku",
        player_id="p1",
        player_name="H",
        phase="move",
        prompt="move",
        schema_hint='{"coord":"H8"}',
        fallback_action={"coord": "H8"},
    )
    resp = await hseat.request_action(req)
    assert resp.fallback_used is True
    assert resp.action == {"coord": "H8"}
    assert "agent_blocked" in resp.thought


async def test_herdr_stalled_grace_polling() -> None:
    turn_id = "R1S1-beef"

    class StalledThenReadyClient(HerdrClient):
        def __init__(self) -> None:
            super().__init__(binary="/bin/true")
            self.reads = 0

        async def run(self, *args, **kwargs):
            return 1, "", "herdr:agent_prompt_stalled"

        async def read_output(self, target: str, lines: int = 150) -> str:
            self.reads += 1
            if self.reads < 2:
                return "thinking..."
            return "想好了\n" + format_action_line(turn_id, {"coord": "E5"})

    client = StalledThenReadyClient()
    parsed, _ = await client.prompt_for_action("a1", build_turn_prompt(turn_id=turn_id, inbox_messages=[], prompt_body="go", schema_hint="{}"), turn_id, stall_grace_sec=3.0)
    assert parsed is not None
    assert parsed.action == {"coord": "E5"}
    assert client.reads == 2


async def test_herdr_09_json_envelope_discovery_and_pane_target(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HERDR_PANE_ID", "w5:pA")

    class EnvelopeClient(HerdrClient):
        async def run(self, *args, **kwargs):
            cmd = args[:2]
            if cmd == ("agent", "list"):
                return 0, '{"id":"cli:agent:list","result":{"agents":[{"agent":"opencode","agent_status":"idle","pane_id":"w5:pB","tab_id":"w5:tB","terminal_title_stripped":"OpenCode"},{"agent":"agy","agent_status":"working","pane_id":"w5:pA","tab_id":"w5:tA"}]},"type":"agent_list"}', ""
            if cmd == ("tab", "list"):
                return 0, '{"id":"cli:tab:list","result":{"tabs":[{"label":"opencode","tab_id":"w5:tB"},{"label":"agy","tab_id":"w5:tA"}]},"type":"tab_list"}', ""
            if cmd == ("pane", "list"):
                return 0, '{"id":"cli:pane:list","result":{"panes":[{"agent":"opencode","agent_status":"idle","pane_id":"w5:pB","tab_id":"w5:tB"},{"agent":"agy","agent_status":"working","pane_id":"w5:pA","tab_id":"w5:tA"}]},"type":"pane_list"}', ""
            return 0, "", ""

    client = EnvelopeClient(binary="/bin/true")
    tgt = await client.resolve_attach_target("opencode")
    assert tgt.pane_id == "w5:pB"
    assert tgt.agent_kind == "opencode"
    assert tgt.prompt_target == "w5:pB"

    # Attempting to attach to agy (which occupies current $HERDR_PANE_ID=w5:pA) is blocked
    with pytest.raises(HerdrError, match="禁止自附着"):
        await client.resolve_attach_target("agy")


async def test_herdr_spawn_retries_agent_pane_busy_and_focuses_workspace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HERDR_WORKSPACE_ID", "w8")

    class BusyThenReadySpawnClient(HerdrClient):
        def __init__(self) -> None:
            super().__init__(binary="/bin/true")
            self.calls: list[tuple[str, ...]] = []
            self.start_attempts: dict[str, int] = {}

        async def run(self, *args, **kwargs):
            self.calls.append(args)
            if args[:2] == ("tab", "create"):
                return 0, '{"id":"cli:tab:create","result":{"tab":{"tab_id":"w8:t2"},"root_pane":{"pane_id":"w8:p3"}}}', ""
            if args[:2] == ("pane", "split"):
                return 0, '{"id":"cli:pane:split","result":{"pane":{"pane_id":"w8:p4"}}}', ""
            if args[:2] == ("agent", "start"):
                pane_id = args[args.index("--pane") + 1]
                self.start_attempts[pane_id] = self.start_attempts.get(pane_id, 0) + 1
                if self.start_attempts[pane_id] == 1:
                    return 1, '{"error":{"code":"agent_pane_busy","message":"agent target pane is not an available shell"}}', ""
                return 0, '{"id":"cli:agent:start","result":{"status":"idle"}}', ""
            return 0, "", ""

    client = BusyThenReadySpawnClient()
    targets = await client.spawn_balanced_grid([("c-chess-1-opencode", "opencode"), ("c-chess-2-agy", "agy")], "casino:chess")
    assert [t.pane_id for t in targets] == ["w8:p3", "w8:p4"]
    assert client.start_attempts == {"w8:p3": 2, "w8:p4": 2}
    tab_call = client.calls[0]
    assert "--focus" in tab_call
    assert "--workspace" in tab_call and "w8" in tab_call
