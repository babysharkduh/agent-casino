"""Multi-variant Poker engine: NLH, Omaha (exact 2+3), 5-Card Draw, 5-Card Stud + WSOP equities & SNG blinds-up."""

from __future__ import annotations

import random
from collections import Counter
from itertools import combinations
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

SUITS = ("♠", "♥", "♣", "♦")
RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A")
RANK_VAL = {r: i + 2 for i, r in enumerate(RANKS)}

HAND_NAMES = {
    9: "皇家同花顺",
    8: "同花顺",
    7: "四条",
    6: "葫芦",
    5: "同花",
    4: "顺子",
    3: "三条",
    2: "两对",
    1: "一对",
    0: "高牌",
}

VARIANT_NAMES = {
    "nlh": "无限注德州扑克 (NLH)",
    "omaha": "底池限注奥马哈 (PLO)",
    "draw5": "五张换牌扑克 (5-Card Draw)",
    "stud5": "五张梭哈 (5-Card Stud)",
}


def make_poker_deck() -> list[str]:
    return [f"{r}{s}" for s in SUITS for r in RANKS]


def _eval_5(cards: tuple[str, ...]) -> tuple[int, tuple[int, ...]]:
    vals = sorted((RANK_VAL[c[0]] for c in cards), reverse=True)
    suits = [c[1] for c in cards]
    is_flush = len(set(suits)) == 1
    uniq = sorted(set(vals), reverse=True)

    is_straight = False
    straight_high = 0
    if len(uniq) == 5:
        if uniq[0] - uniq[4] == 4:
            is_straight = True
            straight_high = uniq[0]
        elif uniq == [14, 5, 4, 3, 2]:
            is_straight = True
            straight_high = 5

    if is_flush and is_straight:
        return (9 if straight_high == 14 else 8, (straight_high,))

    cnt = Counter(vals)
    groups = sorted(cnt.items(), key=lambda x: (-x[1], -x[0]))
    counts = [g[1] for g in groups]
    g_vals = tuple(g[0] for g in groups)

    if counts == [4, 1]:
        return (7, g_vals)
    if counts == [3, 2]:
        return (6, g_vals)
    if is_flush:
        return (5, tuple(vals))
    if is_straight:
        return (4, (straight_high,))
    if counts == [3, 1, 1]:
        return (3, g_vals)
    if counts == [2, 2, 1]:
        return (2, g_vals)
    if counts == [2, 1, 1, 1]:
        return (1, g_vals)
    return (0, tuple(vals))


def evaluate_7cards(cards: list[str]) -> tuple[int, tuple[int, ...], str]:
    assert len(cards) >= 5
    best: tuple[int, tuple[int, ...]] | None = None
    for comb in combinations(cards, 5):
        score = _eval_5(comb)
        if best is None or score > best:
            best = score
    assert best is not None
    return best[0], best[1], HAND_NAMES[best[0]]


def evaluate_omaha(hole4: list[str], board: list[str]) -> tuple[int, tuple[int, ...], str]:
    """Strict Omaha rule: MUST use exactly 2 hole cards + exactly 3 community cards."""
    assert len(hole4) >= 2 and len(board) >= 3
    best: tuple[int, tuple[int, ...]] | None = None
    for h2 in combinations(hole4, 2):
        for b3 in combinations(board, 3):
            score = _eval_5(h2 + b3)
            if best is None or score > best:
                best = score
    assert best is not None
    return best[0], best[1], HAND_NAMES[best[0]]


def compute_side_pots(contributions: dict[str, int], folded: set[str]) -> list[dict[str, Any]]:
    positive_levels = sorted({amt for amt in contributions.values() if amt > 0})
    pots: list[dict[str, Any]] = []
    prev_level = 0
    for level in positive_levels:
        slice_amt = level - prev_level
        contributors = [p for p, amt in contributions.items() if amt >= level]
        pot_size = slice_amt * len(contributors)
        eligible = [p for p in contributors if p not in folded]
        if pot_size > 0:
            if pots and set(pots[-1]["eligible"]) == set(eligible):
                pots[-1]["amount"] += pot_size
            else:
                pots.append({"amount": pot_size, "eligible": eligible})
        prev_level = level
    return pots


def compute_wsop_equities(
    holes: dict[str, list[str]],
    board: list[str],
    folded: set[str],
    *,
    variant: str = "nlh",
    samples: int = 100,
    seed: int = 1337,
) -> dict[str, float]:
    """WSOP-style Monte Carlo real-time win equity percentages for NLH & Omaha."""
    if variant not in ("nlh", "omaha"):
        return {}
    active = [p for p in holes if p not in folded]
    if len(active) < 2:
        return {active[0]: 100.0} if len(active) == 1 else {}

    used = set(board)
    for cs in holes.values():
        used.update(cs)
    remaining = [c for c in make_poker_deck() if c not in used]
    need = max(0, 5 - len(board))
    eval_fn = evaluate_omaha if variant == "omaha" else (lambda h, b: evaluate_7cards(h + b))

    if need == 0:
        scores = {p: eval_fn(holes[p], board)[:2] for p in active}
        best = max(scores.values())
        winners = [p for p, sc in scores.items() if sc == best]
        return {p: round((100.0 / len(winners)) if p in winners else 0.0, 1) for p in active}

    mc_rng = random.Random(seed)
    wins = {p: 0.0 for p in active}
    for _ in range(samples):
        runout = board + mc_rng.sample(remaining, need)
        scores = {p: eval_fn(holes[p], runout)[:2] for p in active}
        best = max(scores.values())
        winners = [p for p, sc in scores.items() if sc == best]
        share = 1.0 / len(winners)
        for w in winners:
            wins[w] += share

    return {p: round(wins[p] / samples * 100.0, 1) for p in active}


def _estimate_strength(hole: list[str], board: list[str], variant: str) -> float:
    if variant == "omaha" and len(board) >= 3:
        cat, _, _ = evaluate_omaha(hole, board)
        return min(0.99, 0.25 + cat * 0.11)
    if variant == "nlh" and len(board) >= 3:
        cat, _, _ = evaluate_7cards(hole + board)
        return min(0.99, 0.25 + cat * 0.11)
    if len(hole) >= 5:
        cat, _, _ = evaluate_7cards(hole)
        return min(0.99, 0.28 + cat * 0.12)
    vals = sorted((RANK_VAL[c[0]] for c in hole), reverse=True)
    if len(vals) >= 2 and vals[0] == vals[1]:
        return min(0.95, 0.56 + (vals[0] - 2) * 0.032)
    avg = sum(vals[:2]) / 2.0
    return max(0.18, min(0.84, avg / 16.5))


def _suggest_draw5_discards(hand: list[str]) -> list[int]:
    """Keep pairs/trips/quads/straights/flushes; discard up to 3 weakest kickers."""
    cat, _, _ = evaluate_7cards(hand)
    if cat >= 4:
        return []
    cnt = Counter(c[0] for c in hand)
    keep_ranks = {r for r, c in cnt.items() if c >= 2}
    if keep_ranks:
        disc = [i for i, c in enumerate(hand) if c[0] not in keep_ranks]
        return disc[:3]
    # Keep highest 2 cards
    order = sorted(range(len(hand)), key=lambda i: RANK_VAL[hand[i][0]])
    return order[:3]


class HoldemGame(BaseGame):
    meta = GameMeta(
        key="holdem",
        name="德州扑克(4变体)",
        en_name="Poker (NLH/Omaha/Draw5/Stud5)",
        category="牌类",
        min_players=2,
        max_players=6,
        default_players=4,
        description="支持 --variant nlh/omaha/draw5/stud5、精确边池、WSOP 实时胜率条、--blinds-up 涨盲与 VPIP/激进度",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        variant = str(self.options.get("variant", "nlh")).strip().lower()
        if variant not in VARIANT_NAMES:
            variant = "nlh"
        num_hands = int(self.options.get("hands", 4))
        starting_stack = int(self.options.get("stack", 1000))
        base_sb = int(self.options.get("sb", 10))
        base_bb = int(self.options.get("bb", 20))
        blinds_up = int(self.options.get("blinds_up", 0))

        stacks = {s.info.name: starting_stack for s in self.seats}
        vpip_hands = {s.info.name: 0 for s in self.seats}
        hands_dealt = {s.info.name: 0 for s in self.seats}
        agg_actions = {s.info.name: {"bets_raises": 0, "calls": 0} for s in self.seats}
        blind_levels_seen: list[tuple[int, int]] = []

        await self.emit(
            "game_start",
            {
                "title": f"{VARIANT_NAMES[variant]}（{n}人局 / {num_hands}手）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": {
                    "variant": variant,
                    "hand_no": 0,
                    "street": "ready",
                    "board": [],
                    "pot": 0,
                    "side_pots": [],
                    "equities": {},
                    "blinds": [base_sb, base_bb],
                    "stacks": dict(stacks),
                    "holes": {},
                    "folded": [],
                    "status": "牌桌就绪",
                },
            },
        )

        dealer_idx = 0
        for hand_no in range(1, num_hands + 1):
            alive = [i for i in range(n) if stacks[self.seats[i].info.name] > 0]
            if len(alive) < 2:
                break

            level = ((hand_no - 1) // blinds_up) if blinds_up > 0 else 0
            sb_amt = base_sb * (2 ** level)
            bb_amt = base_bb * (2 ** level)
            blind_levels_seen.append((sb_amt, bb_amt))

            deck = make_poker_deck()
            self.rng.shuffle(deck)
            holes: dict[str, list[str]] = {}
            upcards: dict[str, list[str]] = {}

            init_cards = 4 if variant == "omaha" else (5 if variant == "draw5" else 2)
            for i in alive:
                nm = self.seats[i].info.name
                holes[nm] = [deck.pop() for _ in range(init_cards)]
                upcards[nm] = [holes[nm][1]] if variant == "stud5" else []
                hands_dealt[nm] += 1

            board: list[str] = []
            folded: set[str] = set()
            contrib: dict[str, int] = {self.seats[i].info.name: 0 for i in alive}
            vpip_marked: set[str] = set()

            while dealer_idx not in alive:
                dealer_idx = (dealer_idx + 1) % n
            pos_d = alive.index(dealer_idx)
            sb_idx = alive[(pos_d + (0 if len(alive) == 2 else 1)) % len(alive)]
            bb_idx = alive[(pos_d + (1 if len(alive) == 2 else 2)) % len(alive)]

            def post_chips(p_name: str, amount: int) -> int:
                actual = min(stacks[p_name], max(0, amount))
                stacks[p_name] -= actual
                contrib[p_name] += actual
                return actual

            sb_name = self.seats[sb_idx].info.name
            bb_name = self.seats[bb_idx].info.name
            if variant == "stud5":
                # Ante for all players in 5-Card Stud
                for i in alive:
                    post_chips(self.seats[i].info.name, sb_amt)
                sb_paid = sb_amt
                bb_paid = sb_amt
            else:
                sb_paid = post_chips(sb_name, sb_amt)
                bb_paid = post_chips(bb_name, bb_amt)

            def snap(street: str, status: str, current_name: str = "", reveal_all: bool = False) -> dict[str, Any]:
                vis_holes: dict[str, list[str]] = {}
                for i in alive:
                    nm = self.seats[i].info.name
                    if reveal_all or not self.has_human or self.seats[i].info.is_human:
                        vis_holes[nm] = list(holes[nm])
                    elif variant == "stud5":
                        vis_holes[nm] = ["🂠", *upcards[nm]]
                    else:
                        vis_holes[nm] = ["🂠"] * len(holes[nm])
                eq = (
                    compute_wsop_equities(holes, board, folded, variant=variant, samples=90, seed=self.seed + hand_no * 31 + len(board))
                    if (variant in ("nlh", "omaha") and (reveal_all or not self.has_human))
                    else {}
                )
                return {
                    "variant": variant,
                    "hand_no": hand_no,
                    "street": street,
                    "board": list(board),
                    "pot": sum(contrib.values()),
                    "side_pots": compute_side_pots(contrib, folded),
                    "equities": eq,
                    "blinds": [sb_amt, bb_amt],
                    "stacks": dict(stacks),
                    "contrib": dict(contrib),
                    "holes": vis_holes,
                    "folded": sorted(folded),
                    "dealer": self.seats[dealer_idx].info.name,
                    "sb": sb_name,
                    "bb": bb_name,
                    "current_player": current_name,
                    "status": status,
                }

            blind_note = f"（涨盲至 {sb_amt}/{bb_amt}！）" if (blinds_up > 0 and level > 0 and (hand_no - 1) % blinds_up == 0) else ""
            await self.emit(
                "phase",
                {
                    "message": f"第 {hand_no} 手开牌 [{variant.upper()}]{blind_note}：盲注/底注 {sb_amt}/{bb_amt}",
                    "state": snap("preflop", f"第 {hand_no} 手开始{blind_note}"),
                },
            )

            async def run_betting_street(street_name: str, order: list[int], initial_bets: dict[str, int] | None = None) -> None:
                active_unfolded = [i for i in alive if self.seats[i].info.name not in folded]
                if len(active_unfolded) <= 1:
                    return
                with_chips = [i for i in active_unfolded if stacks[self.seats[i].info.name] > 0]
                if len(with_chips) <= 1:
                    return

                street_bet = dict(initial_bets) if initial_bets else {self.seats[i].info.name: 0 for i in alive}
                current_bet = max(street_bet.values()) if street_bet else 0
                min_raise = bb_amt
                acted: set[str] = set()
                raises_this_street = 0

                for _ in range(len(alive) * 3):
                    progressed = False
                    for p_idx in order:
                        p_seat = self.seats[p_idx]
                        p_name = p_seat.info.name
                        if p_name in folded or stacks[p_name] <= 0:
                            continue
                        rem_in = [self.seats[k].info.name for k in alive if self.seats[k].info.name not in folded]
                        if len(rem_in) <= 1:
                            return
                        to_call = max(0, current_bet - street_bet[p_name])
                        if p_name in acted and to_call == 0:
                            continue

                        progressed = True
                        strength = _estimate_strength(holes[p_name], board, variant)
                        pot_now = sum(contrib.values())
                        max_bet = (pot_now + to_call * 2) if variant == "omaha" else stacks[p_name]
                        up_info = f" | 明牌：{ {k: v for k, v in upcards.items() if k not in folded} }" if variant == "stud5" else ""
                        prompt = (
                            f"{VARIANT_NAMES[variant]} 第 {hand_no} 手 ({street_name})，你是 {p_name}。\n"
                            f"手牌：{' '.join(holes[p_name])} | 公共牌：{' '.join(board) or '无'}{up_info}\n"
                            f"筹码：{stacks[p_name]} | 底池：{pot_now} | 需跟注：{to_call} | 最小加注：{min_raise}\n"
                            f"可选：fold / {'check' if to_call == 0 else 'call'} / raise / all_in，可附带 talk。"
                        )

                        def validate_act(a: dict[str, Any], tc: int = to_call) -> tuple[bool, str]:
                            act = str(a.get("action", "")).strip().lower()
                            if act not in ("fold", "check", "call", "raise", "all_in"):
                                return False, "action 必须是 fold/check/call/raise/all_in"
                            if act == "check" and tc > 0:
                                return False, f"当前需跟注 {tc}，不能 check"
                            return True, ""

                        fallback = {"action": "check" if to_call == 0 else "call"}
                        resp = await self.ask(
                            p_seat,
                            round_no=hand_no,
                            phase=street_name,
                            prompt=prompt,
                            schema_hint='{"action": "call", "talk": ""}',
                            fallback_action=fallback,
                            validator=validate_act,
                            context={
                                "to_call": to_call,
                                "stack": stacks[p_name],
                                "min_raise": min_raise,
                                "hand_strength": strength,
                            },
                        )
                        act = str(resp.action.get("action", "call")).strip().lower()
                        talk = str(resp.action.get("talk", "")).strip()
                        acted.add(p_name)

                        if act == "fold":
                            folded.add(p_name)
                            msg = f"{p_name} 弃牌 (fold)"
                        elif act == "check":
                            msg = f"{p_name} 过牌 (check)"
                        elif act == "call":
                            paid = post_chips(p_name, to_call)
                            street_bet[p_name] += paid
                            agg_actions[p_name]["calls"] += 1
                            if street_name in ("preflop", "street2", "pre_draw") and paid > 0:
                                vpip_marked.add(p_name)
                            msg = f"{p_name} 跟注 {paid}" + (" (ALL-IN!)" if stacks[p_name] == 0 else "")
                        elif act in ("raise", "all_in"):
                            if act == "all_in" or raises_this_street >= 3:
                                desired = min(stacks[p_name], max_bet) if act == "all_in" else to_call
                            else:
                                raw_amt = int(resp.action.get("amount", to_call + min_raise))
                                desired = min(max_bet, max(to_call + min_raise, raw_amt))
                            paid = post_chips(p_name, desired)
                            street_bet[p_name] += paid
                            if street_bet[p_name] > current_bet:
                                min_raise = max(min_raise, street_bet[p_name] - current_bet)
                                current_bet = street_bet[p_name]
                                acted = {p_name}
                                raises_this_street += 1
                                agg_actions[p_name]["bets_raises"] += 1
                            else:
                                agg_actions[p_name]["calls"] += 1
                            if street_name in ("preflop", "street2", "pre_draw"):
                                vpip_marked.add(p_name)
                            msg = f"{p_name} {'全下 ALL-IN' if stacks[p_name] == 0 else '加注'} {paid}（本街 {street_bet[p_name]}）"
                        else:
                            msg = f"{p_name} 过牌"

                        if talk:
                            msg += f" 💬「{talk}」"
                        self.broadcast(msg, exclude={p_seat.info.player_id})
                        await self.emit(
                            "action",
                            {"message": msg, "talk": talk, "state": snap(street_name, msg, current_name=p_name)},
                            actor=p_name,
                            thought=resp.thought,
                        )

                    pending = [
                        self.seats[k].info.name
                        for k in alive
                        if self.seats[k].info.name not in folded
                        and stacks[self.seats[k].info.name] > 0
                        and (self.seats[k].info.name not in acted or street_bet[self.seats[k].info.name] < current_bet)
                    ]
                    if not pending or not progressed:
                        break

            # Variant-specific street flow
            if variant in ("nlh", "omaha"):
                init_bets = {self.seats[i].info.name: 0 for i in alive}
                init_bets[sb_name] = sb_paid
                init_bets[bb_name] = bb_paid
                pre_order = [alive[(alive.index(bb_idx) + 1 + k) % len(alive)] for k in range(len(alive))]
                post_order = [alive[(pos_d + 1 + k) % len(alive)] for k in range(len(alive))]
                await run_betting_street("preflop", pre_order, init_bets)
                for st_name, cnt_deal in (("flop", 3), ("turn", 1), ("river", 1)):
                    if len([i for i in alive if self.seats[i].info.name not in folded]) <= 1:
                        break
                    board.extend(deck.pop() for _ in range(cnt_deal))
                    await self.emit(
                        "phase",
                        {"message": f"进入 {st_name.upper()}，公共牌：{' '.join(board)}", "state": snap(st_name, f"{st_name.upper()}: {' '.join(board)}")},
                    )
                    await run_betting_street(st_name, post_order)

            elif variant == "draw5":
                init_bets = {self.seats[i].info.name: 0 for i in alive}
                init_bets[sb_name] = sb_paid
                init_bets[bb_name] = bb_paid
                pre_order = [alive[(alive.index(bb_idx) + 1 + k) % len(alive)] for k in range(len(alive))]
                post_order = [alive[(pos_d + 1 + k) % len(alive)] for k in range(len(alive))]
                await run_betting_street("pre_draw", pre_order, init_bets)
                # Discard/Draw 0-3 cards
                for p_idx in post_order:
                    p_seat = self.seats[p_idx]
                    p_name = p_seat.info.name
                    if p_name in folded:
                        continue
                    sug = _suggest_draw5_discards(holes[p_name])
                    resp_d = await self.ask(
                        p_seat,
                        round_no=hand_no,
                        phase="draw",
                        prompt=f"五张换牌阶段，你是 {p_name}，手牌（索引0-4）：{list(enumerate(holes[p_name]))}。请选择弃换 0-3 张的索引列表。",
                        schema_hint='{"discard": [0, 2]} 或 {"discard": []}',
                        fallback_action={"discard": sug},
                        validator=lambda a: (
                            isinstance(a.get("discard", []), list)
                            and len(a.get("discard", [])) <= 3
                            and all(isinstance(x, int) and 0 <= x < 5 for x in a.get("discard", [])),
                            "discard 必须是长度 0-3、元素在 0..4 的整数列表",
                        ),
                        context={"suggested_discards": sug},
                    )
                    idxs = sorted(set(resp_d.action.get("discard", [])))
                    for idx_r in idxs:
                        if deck:
                            holes[p_name][idx_r] = deck.pop()
                    dmsg = f"{p_name} 换了 {len(idxs)} 张牌"
                    self.broadcast(dmsg, exclude={p_seat.info.player_id})
                    await self.emit("action", {"message": dmsg, "state": snap("draw", dmsg, current_name=p_name)}, actor=p_name, thought=resp_d.thought)
                await run_betting_street("post_draw", post_order)

            elif variant == "stud5":
                def stud_order() -> list[int]:
                    # Highest visible upcards acts first
                    rem = [i for i in alive if self.seats[i].info.name not in folded]
                    rem.sort(
                        key=lambda i: sorted((RANK_VAL[c[0]] for c in upcards[self.seats[i].info.name]), reverse=True),
                        reverse=True,
                    )
                    return rem

                await run_betting_street("street2", stud_order())
                for st_no in (3, 4, 5):
                    if len([i for i in alive if self.seats[i].info.name not in folded]) <= 1:
                        break
                    for i in alive:
                        nm = self.seats[i].info.name
                        if nm not in folded and deck:
                            card = deck.pop()
                            holes[nm].append(card)
                            upcards[nm].append(card)
                    leader = self.seats[stud_order()[0]].info.name
                    await self.emit(
                        "phase",
                        {"message": f"五张梭哈第 {st_no} 张明牌派发完毕，明牌最大者 {leader} 先手！", "state": snap(f"street{st_no}", f"第 {st_no} 街：{leader} 先手")},
                    )
                    await run_betting_street(f"street{st_no}", stud_order())

            for nm in vpip_marked:
                vpip_hands[nm] += 1

            # Settlement across main + side pots
            side_pots = compute_side_pots(contrib, folded)
            payout_msgs: list[str] = []
            for idx_pot, pot in enumerate(side_pots):
                eligible = pot["eligible"]
                amt = pot["amount"]
                if not eligible:
                    continue
                if len(eligible) == 1:
                    w = eligible[0]
                    stacks[w] += amt
                    payout_msgs.append(f"{'主池' if idx_pot == 0 else f'边池{idx_pot}'}({amt}) -> {w}（余者弃牌）")
                else:
                    if variant == "omaha":
                        evals = {nm: evaluate_omaha(holes[nm], board) for nm in eligible}
                    elif variant == "nlh":
                        evals = {nm: evaluate_7cards(holes[nm] + board) for nm in eligible}
                    else:
                        evals = {nm: evaluate_7cards(holes[nm]) for nm in eligible}
                    best_rank = max((ev[0], ev[1]) for ev in evals.values())
                    pot_winners = [nm for nm, ev in evals.items() if (ev[0], ev[1]) == best_rank]
                    share = amt // len(pot_winners)
                    rem = amt % len(pot_winners)
                    for k_w, w in enumerate(pot_winners):
                        stacks[w] += share + (1 if k_w < rem else 0)
                    hand_label = evals[pot_winners[0]][2]
                    payout_msgs.append(
                        f"{'主池' if idx_pot == 0 else f'边池{idx_pot}'}({amt}) -> {'/'.join(pot_winners)}（{hand_label}）"
                    )

            end_msg = f"第 {hand_no} 手结算：" + "；".join(payout_msgs)
            self.broadcast(end_msg)
            await self.emit("round_end", {"message": end_msg, "state": snap("showdown", end_msg, reveal_all=True)})
            dealer_idx = (dealer_idx + 1) % n

        best_stack = max(stacks.values())
        winners = [nm for nm, st in stacks.items() if st == best_stack]
        scores = {nm: float(st - starting_stack) for nm, st in stacks.items()}
        player_stats = {}
        for s in self.seats:
            nm = s.info.name
            hd = max(1, hands_dealt[nm])
            br = agg_actions[nm]["bets_raises"]
            cl = agg_actions[nm]["calls"]
            player_stats[nm] = {
                "final_stack": stacks[nm],
                "profit": stacks[nm] - starting_stack,
                "vpip": round(vpip_hands[nm] / hd * 100.0, 1),
                "aggression": round(br / max(1, cl), 2),
            }

        summary = f"{VARIANT_NAMES[variant]} 结束！冠军：{'/'.join(winners)}（最终筹码 {best_stack}，净盈亏 {best_stack - starting_stack:+d}）。"
        await self.emit(
            "game_end",
            {
                "winners": winners,
                "scores": scores,
                "summary": summary,
                "stats": player_stats,
                "state": {
                    "variant": variant,
                    "hand_no": num_hands,
                    "street": "finished",
                    "board": [],
                    "pot": 0,
                    "side_pots": [],
                    "equities": {},
                    "blinds": blind_levels_seen[-1] if blind_levels_seen else [base_sb, base_bb],
                    "stacks": dict(stacks),
                    "holes": {},
                    "folded": [],
                    "status": summary,
                },
            },
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"variant": variant, "blind_levels": blind_levels_seen, "players": player_stats},
        )
