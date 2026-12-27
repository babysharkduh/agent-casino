"""Blackjack (21) deterministic engine: 1-6 players vs Dealer, hit/stand/double & 3:2 natural payout."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

SUITS = ("♠", "♥", "♣", "♦")
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


def make_shoe(decks: int = 4) -> list[str]:
    return [f"{r}{s}" for _ in range(decks) for s in SUITS for r in RANKS]


def hand_total(cards: list[str]) -> tuple[int, bool]:
    """Return (best_total, is_soft)."""
    total = 0
    aces = 0
    for c in cards:
        r = c[:-1]
        if r == "A":
            aces += 1
            total += 11
        elif r in ("K", "Q", "J"):
            total += 10
        else:
            total += int(r)
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total, aces > 0


def is_blackjack(cards: list[str]) -> bool:
    return len(cards) == 2 and hand_total(cards)[0] == 21


class BlackjackGame(BaseGame):
    meta = GameMeta(
        key="blackjack",
        name="21点",
        en_name="Blackjack",
        category="牌类",
        min_players=1,
        max_players=6,
        default_players=3,
        description="1-6 人对抗庄家，支持 hit/stand/double 与自然黑杰克 3:2 派彩",
    )

    async def play(self) -> GameResult:
        num_hands = int(self.options.get("hands", 3))
        base_bet = int(self.options.get("bet", 100))
        starting_bank = int(self.options.get("bankroll", 1000))
        bankrolls = {s.info.name: float(starting_bank) for s in self.seats}

        shoe = make_shoe(4)
        self.rng.shuffle(shoe)

        def draw() -> str:
            nonlocal shoe
            if len(shoe) < 20:
                shoe = make_shoe(4)
                self.rng.shuffle(shoe)
            return shoe.pop()

        await self.emit(
            "game_start",
            {
                "title": f"21点（{len(self.seats)}人对抗庄家 / {num_hands}手）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": {
                    "hand_no": 0,
                    "dealer": [],
                    "dealer_total": 0,
                    "hands": {},
                    "bets": {},
                    "bankrolls": dict(bankrolls),
                    "status": "发牌准备",
                },
            },
        )

        for hand_no in range(1, num_hands + 1):
            dealer = [draw(), draw()]
            p_hands = {s.info.name: [draw(), draw()] for s in self.seats}
            bets = {s.info.name: float(base_bet) for s in self.seats}
            for nm in bets:
                bankrolls[nm] -= bets[nm]

            def snap(status: str, reveal_dealer: bool = False, current_name: str = "") -> dict[str, Any]:
                d_cards = list(dealer) if reveal_dealer else [dealer[0], "🂠"]
                d_tot = hand_total(dealer)[0] if reveal_dealer else hand_total([dealer[0]])[0]
                return {
                    "hand_no": hand_no,
                    "dealer": d_cards,
                    "dealer_total": d_tot,
                    "hands": {nm: {"cards": list(cs), "total": hand_total(cs)[0]} for nm, cs in p_hands.items()},
                    "bets": dict(bets),
                    "bankrolls": dict(bankrolls),
                    "current_player": current_name,
                    "status": status,
                }

            await self.emit(
                "phase",
                {
                    "message": f"第 {hand_no} 手开局：庄家明牌 {dealer[0]}",
                    "state": snap(f"第 {hand_no} 手开始，庄家明牌 {dealer[0]}"),
                },
            )

            for seat in self.seats:
                nm = seat.info.name
                cards = p_hands[nm]
                if is_blackjack(cards):
                    msg = f"{nm} 起手黑杰克 21 点！({' '.join(cards)})"
                    await self.emit("action", {"message": msg, "state": snap(msg, current_name=nm)}, actor=nm)
                    continue

                while True:
                    tot, soft = hand_total(cards)
                    if tot >= 21:
                        break
                    can_double = len(cards) == 2 and bankrolls[nm] >= bets[nm]
                    allowed = ["hit", "stand"] + (["double"] if can_double else [])
                    prompt = (
                        f"21点第 {hand_no} 手，你是 {nm}。\n"
                        f"庄家明牌：{dealer[0]} | 你的手牌：{' '.join(cards)}（{tot}{' 软' if soft else ''}点）\n"
                        f"当前下注：{bets[nm]:.0f} | 余额：{bankrolls[nm]:.0f} | 可选：{allowed}"
                    )

                    def validate(a: dict[str, Any], ok_acts: list[str] = allowed) -> tuple[bool, str]:
                        act = str(a.get("action", "")).strip().lower()
                        return (act in ok_acts), f"action 必须是 {ok_acts} 之一"

                    resp = await self.ask(
                        seat,
                        round_no=hand_no,
                        phase="play",
                        prompt=prompt,
                        schema_hint='{"action": "hit"} / {"action": "stand"} / {"action": "double"}',
                        fallback_action={"action": "stand" if tot >= 17 else "hit"},
                        validator=validate,
                        legal_actions=[{"action": x} for x in allowed],
                        context={"total": tot, "can_double": can_double},
                    )
                    act = str(resp.action["action"]).strip().lower()
                    if act == "stand":
                        msg = f"{nm} 停牌 stand（{tot}点）"
                        await self.emit("action", {"message": msg, "state": snap(msg, current_name=nm)}, actor=nm, thought=resp.thought)
                        break
                    if act == "double":
                        bankrolls[nm] -= bets[nm]
                        bets[nm] *= 2
                        c = draw()
                        cards.append(c)
                        nt, _ = hand_total(cards)
                        msg = f"{nm} 加倍 double（下注 {bets[nm]:.0f}），摸 {c} -> {nt}点" + ("（爆牌!）" if nt > 21 else "")
                        await self.emit("action", {"message": msg, "state": snap(msg, current_name=nm)}, actor=nm, thought=resp.thought)
                        break
                    # hit
                    c = draw()
                    cards.append(c)
                    nt, _ = hand_total(cards)
                    msg = f"{nm} 要牌 hit，摸 {c} -> {nt}点" + ("（爆牌!）" if nt > 21 else "")
                    await self.emit("action", {"message": msg, "state": snap(msg, current_name=nm)}, actor=nm, thought=resp.thought)
                    if nt >= 21:
                        break

            # Dealer plays
            while hand_total(dealer)[0] < 17:
                dealer.append(draw())
            d_tot = hand_total(dealer)[0]
            d_bj = is_blackjack(dealer)

            outcomes: list[str] = []
            for seat in self.seats:
                nm = seat.info.name
                cards = p_hands[nm]
                p_tot = hand_total(cards)[0]
                p_bj = is_blackjack(cards)
                bet = bets[nm]
                if p_tot > 21:
                    outcomes.append(f"{nm} 爆牌(-{bet:.0f})")
                elif p_bj and not d_bj:
                    payout = bet * 2.5  # stake + 3:2 profit
                    bankrolls[nm] += payout
                    outcomes.append(f"{nm} 黑杰克 3:2(+{bet * 1.5:.0f})")
                elif d_bj and not p_bj:
                    outcomes.append(f"{nm} 负于庄家黑杰克(-{bet:.0f})")
                elif d_tot > 21 or p_tot > d_tot:
                    bankrolls[nm] += bet * 2
                    outcomes.append(f"{nm} 胜(+{bet:.0f})")
                elif p_tot == d_tot:
                    bankrolls[nm] += bet
                    outcomes.append(f"{nm} 平局(0)")
                else:
                    outcomes.append(f"{nm} 负(-{bet:.0f})")

            end_msg = f"第 {hand_no} 手庄家 {' '.join(dealer)}({d_tot}点) 结算：" + "，".join(outcomes)
            self.broadcast(end_msg)
            await self.emit("round_end", {"message": end_msg, "state": snap(end_msg, reveal_dealer=True)})

        best = max(bankrolls.values())
        winners = [nm for nm, v in bankrolls.items() if v == best]
        scores = {nm: round(v - starting_bank, 1) for nm, v in bankrolls.items()}
        summary = f"21点 {num_hands} 手结束！最佳玩家：{'/'.join(winners)}（最终资金 {best:.0f}，净盈亏 {best - starting_bank:+.0f}）。"
        await self.emit(
            "game_end",
            {
                "winners": winners,
                "scores": scores,
                "summary": summary,
                "state": {"hand_no": num_hands, "dealer": [], "hands": {}, "bankrolls": dict(bankrolls), "status": summary},
            },
        )
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"bankrolls": bankrolls})
