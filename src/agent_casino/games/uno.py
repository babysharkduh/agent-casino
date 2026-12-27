"""UNO deterministic game engine: full 108-card deck, skip/reverse(2p=skip)/+2/+4 wild & UNO! call."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

UNO_COLORS = ("R", "Y", "G", "B")
COLOR_ZH = {"R": "红", "Y": "黄", "G": "绿", "B": "蓝"}


def build_108_uno_deck() -> list[str]:
    """Build standard 108-card UNO deck."""
    deck: list[str] = []
    for c in UNO_COLORS:
        deck.append(f"{c}-0")
        for val in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "Skip", "Reverse", "Draw2"):
            deck.append(f"{c}-{val}")
            deck.append(f"{c}-{val}")
    for _ in range(4):
        deck.append("Wild")
        deck.append("Wild4")
    assert len(deck) == 108
    return deck


def card_parts(card: str) -> tuple[str | None, str]:
    if card in ("Wild", "Wild4"):
        return None, card
    c, v = card.split("-", 1)
    return c, v


def is_playable(card: str, top_card: str, active_color: str) -> bool:
    c, v = card_parts(card)
    if c is None:
        return True
    _, top_v = card_parts(top_card)
    return c == active_color or v == top_v


class UnoGame(BaseGame):
    meta = GameMeta(
        key="uno",
        name="UNO",
        en_name="UNO",
        category="牌类",
        min_players=2,
        max_players=6,
        default_players=4,
        description="108 张完整牌堆，跳过/反转（2人反转=跳过）/+2/+4变色与 UNO! 喊话",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        deck = build_108_uno_deck()
        self.rng.shuffle(deck)
        hands: list[list[str]] = [[deck.pop() for _ in range(7)] for _ in range(n)]
        discard: list[str] = []

        # Flip first non-wild card as starter
        while True:
            starter = deck.pop()
            if starter not in ("Wild", "Wild4"):
                discard.append(starter)
                break
            deck.insert(0, starter)

        active_color = card_parts(discard[-1])[0] or "R"
        direction = 1
        current = 0
        uno_shouts: list[str] = []

        def draw_one() -> str | None:
            if not deck:
                if len(discard) <= 1:
                    return None
                top = discard.pop()
                deck.extend(discard)
                discard.clear()
                discard.append(top)
                self.rng.shuffle(deck)
            return deck.pop() if deck else None

        def snap(status: str, reveal_all: bool = False) -> dict[str, Any]:
            vis_hands: dict[str, list[str]] = {}
            for i, s in enumerate(self.seats):
                if reveal_all or not self.has_human or s.info.is_human:
                    vis_hands[s.info.name] = list(hands[i])
                else:
                    vis_hands[s.info.name] = ["UNO"] * len(hands[i])
            return {
                "top_card": discard[-1],
                "active_color": active_color,
                "direction": "顺时针" if direction == 1 else "逆时针",
                "deck_remaining": len(deck),
                "hands": vis_hands,
                "hand_counts": {self.seats[i].info.name: len(hands[i]) for i in range(n)},
                "current_player": self.seats[current].info.name,
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"UNO（{n}人局 / 108张）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(f"起始牌：{discard[-1]}（当前颜色 {COLOR_ZH[active_color]}）"),
            },
        )

        winner_idx: int | None = None
        turns = 0
        while turns < 260:
            turns += 1
            seat = self.seats[current]
            top = discard[-1]
            playable = [c for c in hands[current] if is_playable(c, top, active_color)]

            legal: list[dict[str, Any]] = []
            # Preferred color for wild = most frequent color in hand
            color_counts = {c: sum(1 for card in hands[current] if card.startswith(f"{c}-")) for c in UNO_COLORS}
            best_color = max(UNO_COLORS, key=lambda c: color_counts[c])
            for c in sorted(set(playable)):
                if c in ("Wild", "Wild4"):
                    legal.append({"action": "play", "card": c, "color": best_color})
                else:
                    legal.append({"action": "play", "card": c})
            legal.append({"action": "draw"})

            fallback = legal[0]
            prompt = (
                f"UNO 第 {turns} 手，你是 {seat.info.name}。\n"
                f"牌堆顶：{top} | 当前有效颜色：{active_color}({COLOR_ZH[active_color]}) | 方向：{'顺时针' if direction == 1 else '逆时针'}\n"
                f"你的手牌（{len(hands[current])}张）：{' '.join(hands[current])}\n"
                f"可出牌：{playable or ['无可出牌，只能 draw']}"
            )

            def validate(a: dict[str, Any], can_play: list[str] = playable) -> tuple[bool, str]:
                act = str(a.get("action", "")).strip().lower()
                if act == "draw":
                    return True, ""
                if act == "play":
                    card = str(a.get("card", "")).strip()
                    if card not in can_play:
                        return False, f"牌 '{card}' 当前不可出"
                    if card in ("Wild", "Wild4"):
                        col = str(a.get("color", "")).strip().upper()
                        if col not in UNO_COLORS:
                            return False, "变色牌必须指定 color 为 R/Y/G/B"
                    return True, ""
                return False, "action 必须为 play 或 draw"

            resp = await self.ask(
                seat,
                round_no=turns,
                phase="play",
                prompt=prompt,
                schema_hint='{"action": "play", "card": "R-5", "call_uno": false} 或 {"action": "play", "card": "Wild", "color": "B"} 或 {"action": "draw"}',
                fallback_action=fallback,
                validator=validate,
                legal_actions=legal,
                context={"hand_size": len(hands[current])},
            )
            act = str(resp.action.get("action", "draw")).strip().lower()
            if act == "draw":
                drawn = draw_one()
                if drawn:
                    hands[current].append(drawn)
                msg = f"{seat.info.name} 摸了一张牌（余 {len(hands[current])} 张）"
                self.broadcast(msg, exclude={seat.info.player_id})
                current = (current + direction) % n
                await self.emit("action", {"message": msg, "state": snap(msg)}, actor=seat.info.name, thought=resp.thought)
                continue

            card = str(resp.action["card"]).strip()
            hands[current].remove(card)
            discard.append(card)
            c_col, c_val = card_parts(card)
            if c_col is None:
                active_color = str(resp.action.get("color", best_color)).strip().upper()
                if active_color not in UNO_COLORS:
                    active_color = best_color
            else:
                active_color = c_col

            extra = ""
            if len(hands[current]) == 1:
                if resp.action.get("call_uno", True):
                    uno_shouts.append(seat.info.name)
                    extra += " 并高喊 UNO!"
                else:
                    # Forgot to shout UNO -> 1 card penalty
                    p_card = draw_one()
                    if p_card:
                        hands[current].append(p_card)
                    extra += "（忘记喊 UNO，罚摸 1 张）"

            if not hands[current]:
                winner_idx = current
                msg = f"{seat.info.name} 打出 {card}，清手获胜！"
                await self.emit("action", {"message": msg, "state": snap(msg, reveal_all=True)}, actor=seat.info.name, thought=resp.thought)
                break

            step = 1
            if c_val == "Skip":
                step = 2
                extra += "（跳过下家）"
            elif c_val == "Reverse":
                if n == 2:
                    step = 2
                    extra += "（2人局反转=跳过对手）"
                else:
                    direction *= -1
                    extra += "（方向反转）"
            elif c_val == "Draw2":
                victim = (current + direction) % n
                for _ in range(2):
                    d = draw_one()
                    if d:
                        hands[victim].append(d)
                step = 2
                extra += f"（{self.seats[victim].info.name} 罚摸 2 张并跳过）"
            elif c_val == "Wild4":
                victim = (current + direction) % n
                for _ in range(4):
                    d = draw_one()
                    if d:
                        hands[victim].append(d)
                step = 2
                extra += f"（变色为 {COLOR_ZH[active_color]}，{self.seats[victim].info.name} 罚摸 4 张并跳过）"
            elif c_val == "Wild":
                extra += f"（变色为 {COLOR_ZH[active_color]}）"

            msg = f"{seat.info.name} 打出 {card}{extra}"
            self.broadcast(msg, exclude={seat.info.player_id})
            current = (current + direction * step) % n
            await self.emit("action", {"message": msg, "state": snap(msg)}, actor=seat.info.name, thought=resp.thought)

        if winner_idx is None:
            winner_idx = min(range(n), key=lambda i: len(hands[i]))
            w_name = self.seats[winner_idx].info.name
            summary = f"达到回合上限，{w_name} 以最少手牌（{len(hands[winner_idx])} 张）获胜！"
        else:
            w_name = self.seats[winner_idx].info.name
            summary = f"{w_name} 在第 {turns} 手率先出完所有手牌赢得 UNO 冠军！"

        scores = {self.seats[i].info.name: (100.0 if i == winner_idx else float(-len(hands[i]) * 5)) for i in range(n)}
        winners = [w_name]
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(summary, reveal_all=True)})
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"turns": turns, "uno_shouts": uno_shouts},
        )
