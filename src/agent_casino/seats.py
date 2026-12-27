"""Seat parsing, truncation, inbox folding, persona injection, Mock/Human(Browser+TTY)/Herdr seats."""

from __future__ import annotations

import asyncio
import json
import random
import select
import sys
import time
from abc import ABC, abstractmethod
from typing import Any, Callable

from .herdr import (
    SUPPORTED_HERDR_KINDS,
    AgentBlockedError,
    HerdrClient,
    HerdrError,
    HerdrTarget,
)
from .models import MOCK_STYLES, PERSONAS, GameMeta, PlayerInfo, SeatSpec, TurnRequest, TurnResponse
from .protocol import build_turn_prompt, parse_turn_action

ActionValidator = Callable[[dict[str, Any]], tuple[bool, str]]
ThinkingCallback = Callable[[dict[str, Any]], None]

INBOX_FOLD_THRESHOLD = 12
INBOX_KEEP_RECENT = 8


def parse_seat_token(token: str) -> SeatSpec:
    """Parse a single seat token from `--seats` with friendly errors for unknown herdr kinds."""
    raw = token.strip()
    if not raw:
        raise ValueError("空的席位配置项。")
    parts = raw.split(":")
    head = parts[0].strip().lower()

    if head == "attach":
        if len(parts) < 2 or not parts[1].strip():
            raise ValueError(f"attach 席位缺少目标标识: '{raw}'，格式为 attach:<标签/Agent名/PaneID>[:别名]")
        target = parts[1].strip()
        alias = parts[2].strip() if len(parts) >= 3 else ""
        return SeatSpec(kind="attach", target=target, alias=alias, raw=raw)

    if head == "herdr":
        if len(parts) < 2 or not parts[1].strip():
            raise ValueError(f"herdr 席位缺少 Agent 类型: '{raw}'，格式为 herdr:<kind>[:别名]")
        kind = parts[1].strip().lower()
        if kind not in SUPPORTED_HERDR_KINDS:
            raise ValueError(
                f"未知的 herdr Agent 类型 '{kind}'（支持：{', '.join(SUPPORTED_HERDR_KINDS)}）。\n"
                f"提示：若 '{parts[1].strip()}' 是你已打开的 Tab 标签或会话名，请改用 `attach:{parts[1].strip()}`；"
                f"若要新开 Claude 并起别名，请写 `herdr:claude:{parts[1].strip()}`。"
            )
        alias = parts[2].strip() if len(parts) >= 3 else ""
        return SeatSpec(kind="herdr", target=kind, alias=alias, raw=raw)

    if head == "human":
        alias = parts[1].strip() if len(parts) >= 2 else ""
        return SeatSpec(kind="human", target="human", alias=alias, raw=raw)

    if head == "mock":
        alias = ""
        style = "balanced"
        if len(parts) == 2:
            p1 = parts[1].strip()
            if p1 in MOCK_STYLES:
                style = p1
            else:
                alias = p1
        elif len(parts) >= 3:
            alias = parts[1].strip()
            style_candidate = parts[2].strip().lower()
            if style_candidate and style_candidate not in MOCK_STYLES:
                raise ValueError(
                    f"不支持的 mock 风格 '{style_candidate}'，可选: {', '.join(MOCK_STYLES)}"
                )
            style = style_candidate or "balanced"
        return SeatSpec(kind="mock", target=style, alias=alias, style=style, raw=raw)

    raise ValueError(
        f"无法识别的席位前缀 '{raw}'。支持: attach:<目标>[:别名], herdr:<kind>[:别名], human[:别名], mock[:别名[:风格]]"
    )


def parse_seats_arg(seats_str: str) -> list[SeatSpec]:
    tokens = [t.strip() for t in seats_str.split(",") if t.strip()]
    return [parse_seat_token(t) for t in tokens]


def fit_seats_to_game(specs: list[SeatSpec], meta: GameMeta) -> tuple[list[SeatSpec], list[str]]:
    count = len(specs)
    if count < meta.min_players:
        raise ValueError(
            f"游戏 {meta.name}({meta.key}) 至少需要 {meta.min_players} 位玩家，当前仅提供 {count} 位。"
        )

    warnings: list[str] = []
    if meta.allowed_counts:
        valid = [c for c in sorted(meta.allowed_counts) if c <= count]
        if not valid:
            raise ValueError(
                f"游戏 {meta.name}({meta.key}) 仅支持 {meta.players_label()}，当前提供 {count} 位。"
            )
        target_count = valid[-1]
        if count > target_count:
            ignored = [s.display_name for s in specs[target_count:]]
            warnings.append(
                f"{meta.name} 仅支持 {meta.players_label()}，已自动截取前 {target_count} 位玩家，忽略多余席位: {', '.join(ignored)}"
            )
            return list(specs[:target_count]), warnings
        return list(specs), warnings

    if count > meta.max_players:
        ignored = [s.display_name for s in specs[meta.max_players :]]
        warnings.append(
            f"{meta.name} 最多支持 {meta.max_players} 位玩家，已自动截取前 {meta.max_players} 位，忽略多余席位: {', '.join(ignored)}"
        )
        return list(specs[: meta.max_players]), warnings

    return list(specs), warnings


def default_mock_seats(meta: GameMeta) -> list[SeatSpec]:
    styles = list(MOCK_STYLES)
    specs: list[SeatSpec] = []
    for i in range(meta.default_players):
        st = styles[i % len(styles)]
        specs.append(SeatSpec(kind="mock", target=st, alias=f"Bot-{i + 1}", style=st, raw=f"mock:Bot-{i + 1}:{st}"))
    return specs


def fold_inbox_messages(messages: list[str], threshold: int = INBOX_FOLD_THRESHOLD, keep_recent: int = INBOX_KEEP_RECENT) -> list[str]:
    """Fold early inbox broadcasts when count exceeds threshold to save tokens in long matches."""
    if len(messages) <= threshold:
        return list(messages)
    early = messages[:-keep_recent]
    recent = messages[-keep_recent:]
    head_preview = " | ".join(m[:36] for m in early[:2])
    tail_preview = early[-1][:40]
    folded = f"[已折叠早期 {len(early)} 条动态：{head_preview} … {tail_preview}]"
    return [folded, *recent]


def build_web_buttons(req: TurnRequest) -> list[dict[str, Any]]:
    """Build clickable browser action buttons for all 20 games."""
    buttons: list[dict[str, Any]] = []
    legal = req.legal_actions or []
    ctx = req.context or {}

    if legal:
        for item in legal[:24]:
            clean = {k: v for k, v in item.items() if not k.startswith("_")}
            label = str(item.get("_label") or "")
            if not label:
                if "san" in clean:
                    label = str(clean["san"])
                elif "coord" in clean:
                    label = str(clean["coord"])
                elif "choice" in clean:
                    label = f"选项 {clean['choice']}"
                elif "bid" in clean:
                    label = "不叫" if clean["bid"] == 0 else f"叫 {clean['bid']} 分"
                elif "from" in clean and "to" in clean:
                    label = f"{clean['from']} → {clean['to']}"
                elif "action" in clean:
                    parts = [str(clean["action"])]
                    for k in ("tile", "card", "target", "coord", "color", "index", "id"):
                        if k in clean and clean[k] not in (None, ""):
                            parts.append(str(clean[k]))
                    label = " ".join(parts)
                elif "move" in clean:
                    label = "合作 🤝" if clean["move"] == "cooperate" else "背叛 🗡️"
                elif "target" in clean:
                    label = f"选择 {clean['target']}"
                else:
                    label = json.dumps(clean, ensure_ascii=False)
            buttons.append({"label": label, "action": clean})
        return buttons

    # Games without explicit legal_actions list
    if req.game == "gomoku":
        for coord in (ctx.get("scored_moves") or [])[:12]:
            buttons.append({"label": f"落子 {coord}", "action": {"coord": coord}})
    elif req.game == "holdem":
        to_call = int(ctx.get("to_call", 0))
        min_r = int(ctx.get("min_raise", 20))
        if to_call == 0:
            buttons.append({"label": "过牌 Check", "action": {"action": "check"}})
        else:
            buttons.append({"label": f"跟注 Call ({to_call})", "action": {"action": "call"}})
        buttons.append({"label": f"加注 Raise ({to_call + min_r})", "action": {"action": "raise", "amount": to_call + min_r}})
        buttons.append({"label": "全下 All-in", "action": {"action": "all_in"}})
        buttons.append({"label": "弃牌 Fold", "action": {"action": "fold"}})
    elif req.game in ("pd", "undercover", "werewolf") and req.phase in ("talk", "clue", "wolf_chat", "day_speech", "last_words"):
        buttons.append({"label": "快速默认发言", "action": dict(req.fallback_action)})

    if not buttons:
        buttons.append({"label": "默认推荐动作", "action": dict(req.fallback_action)})
    return buttons


class Seat(ABC):
    """Abstract player seat with passive broadcast inbox folding, persona, & retry/fallback protocol."""

    def __init__(self, info: PlayerInfo, max_retries: int = 2, persona: str = "default") -> None:
        self.info = info
        self.max_retries = max_retries
        self.persona = persona if persona in PERSONAS else "default"
        self.inbox: list[str] = []
        self.on_thinking: ThinkingCallback | None = None

    def notify(self, message: str) -> None:
        if message:
            self.inbox.append(message)

    def drain_inbox(self) -> list[str]:
        raw = list(self.inbox)
        self.inbox.clear()
        return fold_inbox_messages(raw)

    def persona_prefix(self) -> str:
        return PERSONAS.get(self.persona, "")

    @abstractmethod
    async def _raw_turn(
        self,
        req: TurnRequest,
        inbox: list[str],
        retry_feedback: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, str]:
        """Return (parsed_action_or_None, thought, raw_output)."""

    async def interview(self, prompt: str) -> str:
        """Short post-game interview quote."""
        return "这局打得很尽兴，下盘再来！"

    async def request_action(
        self,
        req: TurnRequest,
        validator: ActionValidator | None = None,
    ) -> TurnResponse:
        inbox = self.drain_inbox()
        feedback: str | None = None
        last_raw = ""
        last_thought = ""

        for attempt in range(self.max_retries + 1):
            try:
                action, thought, raw = await self._raw_turn(
                    req,
                    inbox if attempt == 0 else [],
                    retry_feedback=feedback,
                )
            except AgentBlockedError as exc:
                return TurnResponse(
                    turn_id=req.turn_id,
                    player_id=self.info.player_id,
                    action=dict(req.fallback_action),
                    thought=f"[agent_blocked 安全兜底] {exc}",
                    raw_output="",
                    fallback_used=True,
                    retries=attempt,
                    error=str(exc),
                )
            except Exception as exc:  # noqa: BLE001
                last_raw = str(exc)
                feedback = f"调用异常：{exc}"
                continue

            last_raw = raw
            if thought:
                last_thought = thought

            if action is None:
                feedback = f"未检测到合法的 CASINO_ACTION[{req.turn_id}]: {{JSON}} 输出。"
                continue

            if validator is not None:
                ok, reason = validator(action)
                if not ok:
                    feedback = f"动作不合法：{reason}"
                    continue

            return TurnResponse(
                turn_id=req.turn_id,
                player_id=self.info.player_id,
                action=action,
                thought=last_thought,
                raw_output=last_raw,
                fallback_used=False,
                retries=attempt,
            )

        return TurnResponse(
            turn_id=req.turn_id,
            player_id=self.info.player_id,
            action=dict(req.fallback_action),
            thought=last_thought or f"[安全兜底] {feedback or '重试耗尽'}",
            raw_output=last_raw,
            fallback_used=True,
            retries=self.max_retries,
            error=feedback,
        )


class MockSeat(Seat):
    """Zero-token game-aware heuristic strategy bot covering all 20 games and 4 personas."""

    def __init__(self, info: PlayerInfo, seed: int | None = None, persona: str = "default") -> None:
        super().__init__(info, max_retries=1, persona=persona)
        self.rng = random.Random(seed if seed is not None else hash(info.player_id))

    def _flavor(self, base: str) -> str:
        if self.persona == "trash_talk":
            quips = ["就这水平？看我表演！", "别眨眼，这手教你做人。", "压力给到对面！", "稳拿捏，轻轻松松。"]
            return f"{base}（{self.rng.choice(quips)}）"
        if self.persona == "pro":
            return f"[EV优化] {base}"
        if self.persona == "drama":
            quips = ["命运的齿轮开始转动！", "这一刻，胜负将载入史册！", "全桌屏息，见证奇迹！"]
            return f"{base}——{self.rng.choice(quips)}"
        return base

    async def interview(self, prompt: str) -> str:
        is_winner = ("夺冠" in prompt or "恭喜" in prompt) and "垫底" not in prompt
        if self.persona == "trash_talk":
            return (
                "赢得毫无悬念，建议对面回去多练两年再来挑战！"
                if is_winner
                else "这局纯粹手气背，有本事马上开下一局复仇！"
            )
        if self.persona == "drama":
            return (
                "感谢这片波澜壮阔的舞台，每一手决策都是宿命的交响！"
                if is_winner
                else "虽败犹荣，我已在暗处记下了每一笔账，江湖再见！"
            )
        if self.persona == "pro":
            return (
                "整体执行符合正期望策略，关键回合的控池与信息利用决定了胜局。"
                if is_winner
                else "部分关键分支存在方差波动，复盘后会进一步优化中盘决策树。"
            )
        return "很精彩的对局，大家配合得非常有意思！" if is_winner else "这局差点运气，下局争取翻盘！"

    async def _raw_turn(
        self,
        req: TurnRequest,
        inbox: list[str],
        retry_feedback: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, str]:
        style = self.info.style
        ctx = req.context
        game = req.game
        legal = req.legal_actions or []

        # 1. Prisoner's Dilemma
        if game == "pd":
            if req.phase == "talk":
                lines = {
                    "cooperator": "这轮我一定合作，咱们双赢拿高分！",
                    "betrayer": "放心吧，我绝对合作，绝不背刺你（微笑）。",
                    "tit_for_tat": "你上轮怎么对我，我这轮就怎么对你，合作共赢。",
                    "aggressive": "别想着占便宜，敢背叛我就奉陪到底！",
                    "passive": "和平最重要，希望我们都能选合作。",
                    "balanced": "理性博弈，保持合作对双方最有利。",
                }
                msg = self._flavor(lines.get(style, "我们来谈谈合作吧。"))
                return {"message": msg}, self._flavor(f"[{style}] 谈判放话：{msg}"), ""
            opp_last = ctx.get("opponent_last_move")
            if style == "cooperator":
                move = "cooperate"
            elif style == "betrayer":
                move = "defect"
            elif style == "tit_for_tat":
                move = "cooperate" if opp_last is None else opp_last
            elif style == "aggressive":
                move = "defect" if self.rng.random() < 0.7 else "cooperate"
            elif style == "passive":
                move = "cooperate" if self.rng.random() < 0.8 else "defect"
            else:
                move = "cooperate" if (opp_last != "defect" and self.rng.random() < 0.7) else "defect"
            return {"move": move}, self._flavor(f"[{style}] 对手上轮={opp_last}，本轮选择 {move}"), ""

        # 2. Hold'em / Omaha / Draw5 / Stud5
        if game == "holdem":
            if req.phase == "draw":
                discards = ctx.get("suggested_discards", [])
                return {"discard": discards}, self._flavor(f"[{style}] 换牌策略：弃换 {len(discards)} 张"), ""
            to_call = int(ctx.get("to_call", 0))
            stack = int(ctx.get("stack", 0))
            min_raise = int(ctx.get("min_raise", 20))
            strength = float(ctx.get("hand_strength", 0.5))
            talk = ""
            if self.persona == "trash_talk":
                talk = self.rng.choice(["这底池我收定了！", "敢不敢跟到底？", "看你眼神就虚了。"])
            elif style == "aggressive":
                talk = self.rng.choice(["这手牌很强，敢跟吗？", "加注施压！", "all in 了解一下？"])
            elif style == "passive":
                talk = self.rng.choice(["先看看牌面。", "稳一点好。", ""])
            else:
                talk = self.rng.choice(["有意思的牌面。", "让我算算赔率。", ""])

            if style == "aggressive" and stack > to_call + min_raise and (strength > 0.45 or self.rng.random() < 0.3):
                amt = min(stack, to_call + min_raise * self.rng.randint(1, 2))
                return {"action": "raise", "amount": amt, "talk": talk}, self._flavor(f"[{style}] 牌力 {strength:.2f}，主动加注至 {amt}"), ""
            if style == "passive" and to_call > max(40, stack // 4) and strength < 0.45:
                return {"action": "fold", "talk": "牌面太凶，弃牌保筹码。"}, self._flavor(f"[{style}] 跟注代价过高，弃牌"), ""
            if to_call == 0:
                if strength > 0.72 and stack > min_raise:
                    amt = min(stack, min_raise)
                    return {"action": "raise", "amount": amt, "talk": talk}, self._flavor(f"[{style}] 价值下注 {amt}"), ""
                return {"action": "check", "talk": talk}, self._flavor(f"[{style}] 过牌 check"), ""
            if strength < 0.25 and to_call > 20:
                return {"action": "fold", "talk": "不陪了。"}, self._flavor(f"[{style}] 牌力偏弱 {strength:.2f}，弃牌"), ""
            return {"action": "call", "talk": talk}, self._flavor(f"[{style}] 跟注 {to_call}"), ""

        # 3. Blackjack
        if game == "blackjack":
            total = int(ctx.get("total", 0))
            can_double = bool(ctx.get("can_double", False))
            if can_double and total in (10, 11) and style in ("aggressive", "balanced"):
                return {"action": "double"}, self._flavor(f"[{style}] 点数 {total}，双倍加注！"), ""
            threshold = 18 if style == "aggressive" else (16 if style == "passive" else 17)
            act = "hit" if total < threshold else "stand"
            return {"action": act}, self._flavor(f"[{style}] 当前 {total} 点，选择 {act}"), ""

        # 4. Scored / structured legal_actions games
        if legal:
            if game == "mahjong":
                for pref in ("hu", "zimo", "gang", "an_gang", "jia_gang", "pong", "chi"):
                    for cand in legal:
                        if cand.get("action") == pref:
                            if pref == "chi" and style == "passive" and self.rng.random() < 0.4:
                                continue
                            return {k: v for k, v in cand.items() if not k.startswith("_")}, self._flavor(f"[{style}] 触发响应 {pref}"), ""
                preferred = ctx.get("suggested_action")
                if isinstance(preferred, dict):
                    return dict(preferred), self._flavor(f"[{style}] 打出孤张 {preferred.get('tile', '')}"), ""

            if game == "doudizhu":
                if req.phase == "bid":
                    best_bid = max(legal, key=lambda a: a.get("bid", 0))
                    if style == "aggressive" or ctx.get("hand_score", 0) >= 6:
                        return dict(best_bid), self._flavor(f"[{style}] 叫分 {best_bid.get('bid')}"), ""
                    zero = [a for a in legal if a.get("bid") == 0]
                    return dict(zero[0] if zero else legal[0]), self._flavor(f"[{style}] 选择不叫"), ""
                if req.phase == "double":
                    want_double = style == "aggressive" or ctx.get("hand_score", 0) >= 7
                    target_act = "double" if want_double else "pass"
                    for cand in legal:
                        if cand.get("action") == target_act:
                            return dict(cand), self._flavor(f"[{style}] 超级加倍决策：{target_act}"), ""
                non_pass = [a for a in legal if a.get("choice", -1) != 0]
                if non_pass:
                    pick = non_pass[0] if style != "aggressive" else non_pass[min(len(non_pass) - 1, 1)]
                    return dict(pick), self._flavor(f"[{style}] 选择编号 {pick.get('choice')} 出牌"), ""
                return dict(legal[0]), self._flavor(f"[{style}] 要不起 PASS"), ""

            if game in (
                "chinese_checkers",
                "balatro",
                "gwent",
                "hearthstone",
                "pokemon",
                "mars",
                "monopoly",
                "civ",
                "sanguosha",
                "tft",
                "battlegrounds",
                "backpack",
            ):
                # Engine supplies `_score` on candidate legal actions when heuristic ordering helps.
                if any("_score" in a for a in legal):
                    noise = 0.25 if style == "balanced" else 0.1
                    best = max(legal, key=lambda a: float(a.get("_score", 0.0)) + self.rng.uniform(-noise, noise))
                else:
                    best = self.rng.choice(legal)
                cleaned = {k: v for k, v in best.items() if not k.startswith("_")}
                lbl = best.get("_label") or str(cleaned)
                return cleaned, self._flavor(f"[{style}] 决策：{lbl}"), ""

            if game == "gomoku":
                scored = ctx.get("scored_moves")
                if isinstance(scored, list) and scored:
                    top_k = 1 if style == "aggressive" else min(3, len(scored))
                    pick = self.rng.choice(scored[:top_k])
                    return {"coord": pick}, self._flavor(f"[{style}] 落子关键点 {pick}"), ""

            if game == "go":
                scored = ctx.get("scored_moves")
                if isinstance(scored, list) and scored:
                    pick = self.rng.choice(scored[: min(3, len(scored))])
                    return dict(pick), self._flavor(f"[{style}] 布局落子 {pick}"), ""

            if game == "chess":
                scored = ctx.get("scored_moves")
                if isinstance(scored, list) and scored:
                    pick = scored[0] if self.rng.random() < 0.7 else self.rng.choice(scored[: min(4, len(scored))])
                    return {"san": pick}, self._flavor(f"[{style}] 评估走法 {pick}"), ""

            if game == "uno":
                play_moves = [a for a in legal if a.get("action") == "play"]
                if play_moves:
                    pick = dict(play_moves[0])
                    if ctx.get("hand_size", 5) == 2:
                        pick["call_uno"] = True
                    return pick, self._flavor(f"[{style}] 出牌 {pick.get('card')}"), ""
                return dict(legal[0]), self._flavor(f"[{style}] 摸牌"), ""

            pick = dict(self.rng.choice(legal))
            cleaned = {k: v for k, v in pick.items() if not k.startswith("_")}
            return cleaned, self._flavor(f"[{style}] 选择合法动作"), ""

        if game == "gomoku":
            scored = ctx.get("scored_moves")
            if isinstance(scored, list) and scored:
                top_k = 1 if style == "aggressive" else min(3, len(scored))
                pick = self.rng.choice(scored[:top_k])
                return {"coord": pick}, self._flavor(f"[{style}] 落子关键点 {pick}"), ""

        if game == "undercover" and req.phase == "clue":
            word = ctx.get("word", "")
            hints = ctx.get("clue_templates") or [f"这东西生活中挺常见的，和「{word[:1]}」有点沾边。"]
            clue = self.rng.choice(hints)
            return {"clue": clue}, self._flavor(f"[{style}] 围绕词语给出隐晦线索"), ""

        if game == "werewolf" and req.phase in ("wolf_chat", "day_speech", "last_words", "sheriff_speech"):
            role = ctx.get("role", "villager")
            alive = ctx.get("alive_names", [])
            suspect = self.rng.choice(alive) if alive else "大家"
            if req.phase == "wolf_chat":
                msg = f"今晚刀 {suspect} 怎么样？我觉得他像神职。"
            elif req.phase == "sheriff_speech":
                msg = f"我上警竞选警长！我会带队分析票型，建议先关注 {suspect}。"
            elif req.phase == "last_words":
                msg = f"我是{role}，大家注意观察 {suspect} 的发言！"
            else:
                msg = f"我听下来觉得 {suspect} 有点可疑，建议大家关注一下票型。"
            return {"message": self._flavor(msg)}, self._flavor(f"[{style}/{role}] 组织发言"), ""

        return dict(req.fallback_action), self._flavor(f"[{style}] 默认动作"), ""


class HumanSeat(Seat):
    """Interactive human seat racing browser clicks (WebActionBridge) vs non-blocking terminal stdin."""

    def __init__(self, info: PlayerInfo, persona: str = "default", web_bridge: Any | None = None) -> None:
        super().__init__(info, max_retries=2, persona=persona)
        self.web_bridge = web_bridge

    async def interview(self, prompt: str) -> str:
        return "人机大战太刺激了，下次继续！"

    def _parse_human_text(self, raw: str, req: TurnRequest) -> dict[str, Any] | None:
        if not raw:
            return dict(req.fallback_action)
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            if req.game in ("gomoku", "go"):
                return {"coord": raw.upper()}
            if req.game == "chess":
                return {"san": raw}
            if req.game == "doudizhu" and raw.isdigit():
                key = "bid" if req.phase == "bid" else "choice"
                return {key: int(raw)}
            if req.game == "undercover" and req.phase == "clue":
                return {"clue": raw}
            if req.game in ("pd", "werewolf") and req.phase in ("talk", "wolf_chat", "day_speech", "last_words", "sheriff_speech"):
                return {"message": raw}
            # Allow selecting button by 1-based number
            if raw.isdigit() and req.legal_actions:
                idx = int(raw) - 1
                if 0 <= idx < len(req.legal_actions):
                    return {k: v for k, v in req.legal_actions[idx].items() if not k.startswith("_")}
        parsed = parse_turn_action(raw, req.turn_id)
        return parsed.action if parsed else None

    async def _read_stdin_nonblocking(self, cancel_event: asyncio.Event) -> str:
        def _poll() -> str:
            # Windows: select.select() only supports sockets, not console stdin.
            # Use msvcrt.kbhit()/getwch() so terminal typing races cleanly with browser clicks.
            if os.name == "nt":
                try:
                    import msvcrt  # type: ignore[import-not-found]
                except ImportError:
                    return ""
                buf: list[str] = []
                while not cancel_event.is_set():
                    if msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch in ("\r", "\n"):
                            print("", flush=True)
                            return "".join(buf).strip()
                        if ch == "\b":
                            if buf:
                                buf.pop()
                                print("\b \b", end="", flush=True)
                        elif ch in ("\x00", "\xe0"):
                            # Consume second byte of special/arrow key sequence
                            if msvcrt.kbhit():
                                msvcrt.getwch()
                        else:
                            buf.append(ch)
                            print(ch, end="", flush=True)
                    else:
                        time.sleep(0.08)
                return ""

            # macOS / Linux POSIX non-blocking stdin poll
            while not cancel_event.is_set():
                try:
                    ready, _, _ = select.select([sys.stdin], [], [], 0.15)
                except (OSError, ValueError):
                    time.sleep(0.15)
                    continue
                if ready:
                    line = sys.stdin.readline()
                    return line.strip() if line else ""
            return ""

        return await asyncio.to_thread(_poll)

    async def _raw_turn(
        self,
        req: TurnRequest,
        inbox: list[str],
        retry_feedback: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, str]:
        buttons = build_web_buttons(req)
        print("\n" + "=" * 60)
        print(f"轮到你行动 [{self.info.name}] ({req.game} / {req.phase})")
        if inbox:
            print("--- 最新动态 ---")
            for msg in inbox:
                print(f"  * {msg}")
        print(req.prompt)
        if retry_feedback:
            print(f"[提示] {retry_feedback}")
        if self.web_bridge is not None:
            print("💡 可直接在浏览器大屏点击按钮/棋盘落子，或在终端输入 JSON / 编号：")
        else:
            print(f"请输入 JSON（{req.schema_hint}），或直接回车采用默认动作：")

        if self.web_bridge is None:
            raw = await asyncio.to_thread(lambda: input("> ").strip())
            return self._parse_human_text(raw, req), "", raw

        cancel_tty = asyncio.Event()
        web_fut = self.web_bridge.open_prompt(
            turn_id=req.turn_id,
            player_id=self.info.player_id,
            player_name=self.info.name,
            game=req.game,
            phase=req.phase,
            prompt=req.prompt,
            buttons=buttons,
            board_clickable=req.game in ("gomoku", "go"),
        )
        tty_task = asyncio.create_task(self._read_stdin_nonblocking(cancel_tty))
        try:
            done, pending = await asyncio.wait(
                {web_fut, tty_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            cancel_tty.set()
            for task in pending:
                task.cancel()
            if web_fut in done and not web_fut.cancelled():
                act = web_fut.result()
                return (act if isinstance(act, dict) else None), "网页点击操作", json.dumps(act, ensure_ascii=False)
            raw = tty_task.result() if tty_task in done and not tty_task.cancelled() else ""
            return self._parse_human_text(raw, req), "", raw
        finally:
            cancel_tty.set()
            self.web_bridge.close_prompt(req.turn_id)


class HerdrSeat(Seat):
    """Seat backed by a Herdr-managed live LLM agent with thinking heartbeat SSE support."""

    def __init__(
        self,
        info: PlayerInfo,
        client: HerdrClient,
        target: HerdrTarget,
        timeout_ms: int = 90000,
        persona: str = "default",
    ) -> None:
        super().__init__(info, max_retries=2, persona=persona)
        self.client = client
        self.target = target
        self.timeout_ms = timeout_ms

    def _emit_thinking(self, active: bool, phase: str = "") -> None:
        if self.on_thinking is not None:
            self.on_thinking(
                {
                    "active": active,
                    "player": self.info.name,
                    "seat_kind": self.info.seat_kind,
                    "phase": phase,
                    "started_at": int(time.time() * 1000) if active else None,
                }
            )

    async def interview(self, prompt: str) -> str:
        from .protocol import generate_turn_id

        tid = generate_turn_id(99, 1)
        full_prompt = build_turn_prompt(
            turn_id=tid,
            inbox_messages=[],
            prompt_body=(self.persona_prefix() + "\n" + prompt).strip(),
            schema_hint='{"quote": "一句话赛后感言"}',
        )
        self._emit_thinking(True, "interview")
        try:
            parsed, _ = await self.client.prompt_for_action(
                target=self.target.prompt_target,
                prompt=full_prompt,
                turn_id=tid,
                timeout_ms=45000,
            )
            if parsed and parsed.action.get("quote"):
                return str(parsed.action["quote"]).strip()
        except Exception:  # noqa: BLE001
            pass
        finally:
            self._emit_thinking(False, "interview")
        return "很精彩的对局，期待下一场较量！"

    async def _raw_turn(
        self,
        req: TurnRequest,
        inbox: list[str],
        retry_feedback: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, str]:
        prefix = self.persona_prefix()
        body = f"{prefix}\n\n{req.prompt}" if prefix else req.prompt
        full_prompt = build_turn_prompt(
            turn_id=req.turn_id,
            inbox_messages=inbox,
            prompt_body=body,
            schema_hint=req.schema_hint,
            retry_feedback=retry_feedback,
        )
        self._emit_thinking(True, req.phase)
        try:
            parsed, raw = await self.client.prompt_for_action(
                target=self.target.prompt_target,
                prompt=full_prompt,
                turn_id=req.turn_id,
                timeout_ms=self.timeout_ms,
            )
        finally:
            self._emit_thinking(False, req.phase)
        if parsed is None:
            return None, "", raw
        return parsed.action, parsed.thought, raw


async def materialize_seats(
    specs: list[SeatSpec],
    game_key: str,
    cwd: str | None = None,
    herdr_client: HerdrClient | None = None,
    seed: int | None = None,
    persona: str = "default",
    web_bridge: Any | None = None,
) -> tuple[list[Seat], list[str]]:
    client = herdr_client or HerdrClient()
    spawn_indices: list[int] = []
    spawn_args: list[tuple[str, str]] = []
    used_names: dict[str, int] = {}

    def unique_name(base: str) -> str:
        cnt = used_names.get(base, 0) + 1
        used_names[base] = cnt
        return base if cnt == 1 else f"{base}-{cnt}"

    resolved_names = [unique_name(s.display_name) for s in specs]

    for idx, spec in enumerate(specs):
        if spec.kind == "herdr":
            spawn_indices.append(idx)
            safe_kind = "".join(ch for ch in spec.target.lower() if ch.isalnum() or ch in "_-") or "agent"
            safe_game = "".join(ch for ch in game_key.lower() if ch.isalnum() or ch in "_-")[:8]
            nonce = f"{random.randint(100, 999)}"
            agent_name = f"c-{safe_game}-{idx + 1}-{safe_kind}-{nonce}"[:32]
            spawn_args.append((agent_name, spec.target))

    spawned_targets: dict[int, HerdrTarget] = {}
    spawned_panes: list[str] = []
    if spawn_args:
        targets = await client.spawn_balanced_grid(
            agent_specs=spawn_args,
            tab_label=f"casino:{game_key}",
            cwd=cwd,
        )
        for idx, tgt in zip(spawn_indices, targets):
            spawned_targets[idx] = tgt
            if tgt.pane_id:
                spawned_panes.append(tgt.pane_id)

    seats: list[Seat] = []
    for idx, spec in enumerate(specs):
        pid = f"p{idx + 1}"
        name = resolved_names[idx]
        if spec.kind == "mock":
            info = PlayerInfo(player_id=pid, name=name, seat_kind="mock", is_human=False, style=spec.style)
            seats.append(MockSeat(info, seed=(seed + idx * 97) if seed is not None else None, persona=persona))
        elif spec.kind == "human":
            info = PlayerInfo(player_id=pid, name=name, seat_kind="human", is_human=True, style="human")
            seats.append(HumanSeat(info, persona=persona, web_bridge=web_bridge))
        elif spec.kind == "attach":
            tgt = await client.resolve_attach_target(spec.target)
            info = PlayerInfo(
                player_id=pid,
                name=name,
                seat_kind="attach",
                is_human=False,
                style=tgt.agent_kind or "agent",
                pane_id=tgt.pane_id,
            )
            seats.append(HerdrSeat(info, client=client, target=tgt, persona=persona))
        elif spec.kind == "herdr":
            tgt = spawned_targets[idx]
            info = PlayerInfo(
                player_id=pid,
                name=name,
                seat_kind="herdr",
                is_human=False,
                style=spec.target,
                pane_id=tgt.pane_id,
            )
            seats.append(HerdrSeat(info, client=client, target=tgt, persona=persona))
        else:
            raise HerdrError(f"未知席位类型: {spec.kind}")

    return seats, spawned_panes
