"""Dou Dizhu (Fight the Landlord) deterministic 3-player card game engine."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2", "SJ", "BJ"]
RANK_VAL = {r: i for i, r in enumerate(RANKS)}
SUITS = ["♠", "♥", "♣", "♦"]


def make_deck() -> list[str]:
    deck: list[str] = []
    for r in RANKS[:-2]:
        for s in SUITS:
            deck.append(f"{s}{r}")
    deck.extend(["SJ", "BJ"])
    return deck


def card_rank(card: str) -> str:
    if card in ("SJ", "BJ"):
        return card
    return card[1:] if card[0] in SUITS else card


def card_val(card: str) -> int:
    return RANK_VAL[card_rank(card)]


def sort_cards(cards: list[str]) -> list[str]:
    return sorted(cards, key=lambda c: (card_val(c), c))


def classify_hand(cards: list[str]) -> tuple[str, int, int] | None:
    """Classify a Dou Dizhu play into (hand_type, primary_rank_val, length) or None if invalid."""
    n = len(cards)
    if n == 0:
        return None
    vals = sorted(card_val(c) for c in cards)
    cnt = Counter(vals)
    counts_sorted = sorted(cnt.items(), key=lambda x: (-x[1], x[0]))

    # Rocket
    if n == 2 and vals == [RANK_VAL["SJ"], RANK_VAL["BJ"]]:
        return ("rocket", 99, 2)

    # Single
    if n == 1:
        return ("single", vals[0], 1)

    # Pair
    if n == 2 and len(cnt) == 1:
        return ("pair", vals[0], 2)

    # Triple
    if n == 3 and len(cnt) == 1:
        return ("triple", vals[0], 3)

    # Bomb
    if n == 4 and len(cnt) == 1:
        return ("bomb", vals[0], 4)

    # Triple + 1
    if n == 4 and counts_sorted[0][1] == 3:
        return ("triple_single", counts_sorted[0][0], 4)

    # Triple + pair
    if n == 5 and counts_sorted[0][1] == 3 and counts_sorted[1][1] == 2:
        return ("triple_pair", counts_sorted[0][0], 5)

    # Straight (>=5 consecutive singles, max rank A=11)
    if n >= 5 and len(cnt) == n and max(vals) <= RANK_VAL["A"]:
        if all(vals[i] + 1 == vals[i + 1] for i in range(n - 1)):
            return ("straight", vals[0], n)

    # Pair chain (>=3 consecutive pairs, max rank A)
    if n >= 6 and n % 2 == 0 and all(v == 2 for v in cnt.values()):
        uniq = sorted(cnt.keys())
        if max(uniq) <= RANK_VAL["A"] and all(uniq[i] + 1 == uniq[i + 1] for i in range(len(uniq) - 1)):
            return ("pair_chain", uniq[0], n)

    # Four + two singles / four + two pairs
    if n == 6 and counts_sorted[0][1] == 4:
        return ("four_two_single", counts_sorted[0][0], 6)
    if n == 8 and counts_sorted[0][1] == 4 and len(cnt) == 3 and counts_sorted[1][1] == 2 and counts_sorted[2][1] == 2:
        return ("four_two_pair", counts_sorted[0][0], 8)

    # Airplane (2+ consecutive triples, max rank A) with optional wings
    triples = sorted(v for v, c in cnt.items() if c >= 3 and v <= RANK_VAL["A"])
    if len(triples) >= 2:
        # Try consecutive triple runs of length k >= 2
        for k in range(len(triples), 1, -1):
            for start in range(len(triples) - k + 1):
                run = triples[start : start + k]
                if not all(run[i] + 1 == run[i + 1] for i in range(k - 1)):
                    continue
                if n == 3 * k:
                    return ("airplane", run[0], n)
                if n == 4 * k:
                    return ("airplane_single", run[0], n)
                if n == 5 * k:
                    rem = cnt.copy()
                    for v in run:
                        rem[v] -= 3
                    rem_counts = [c for c in rem.values() if c > 0]
                    if all(c in (2, 4) for c in rem_counts) and sum(rem_counts) == 2 * k:
                        return ("airplane_pair", run[0], n)

    return None


def can_beat(cand: tuple[str, int, int], prev: tuple[str, int, int] | None) -> bool:
    if prev is None:
        return True
    ct, cv, cl = cand
    pt, pv, pl = prev
    if ct == "rocket":
        return True
    if pt == "rocket":
        return False
    if ct == "bomb" and pt != "bomb":
        return True
    if ct == pt and cl == pl and cv > pv:
        return True
    return False


def enumerate_legal_plays(
    hand: list[str],
    prev: tuple[str, int, int] | None,
    max_candidates: int = 32,
) -> list[tuple[list[str], tuple[str, int, int]]]:
    """Enumerate sorted valid candidate plays (up to 32) including primary & secondary kickers."""
    by_val: dict[int, list[str]] = {}
    for c in sort_cards(hand):
        by_val.setdefault(card_val(c), []).append(c)

    vals = sorted(by_val.keys())
    candidates: list[tuple[list[str], tuple[str, int, int]]] = []
    seen: set[tuple[str, ...]] = set()

    def add_if_ok(cards: list[str]) -> None:
        cls = classify_hand(cards)
        if cls is None or not can_beat(cls, prev):
            return
        key = tuple(sort_cards(cards))
        if key not in seen:
            seen.add(key)
            candidates.append((list(key), cls))

    for v in vals:
        cs = by_val[v]
        add_if_ok(cs[:1])
        if len(cs) >= 2:
            add_if_ok(cs[:2])
        if len(cs) >= 3:
            add_if_ok(cs[:3])
            # Triple + single (smallest & second-smallest kickers)
            single_kickers = [kv for kv in vals if kv != v]
            for kv in single_kickers[:2]:
                add_if_ok(cs[:3] + by_val[kv][:1])
            # Triple + pair (smallest & second-smallest pair kickers)
            pair_kickers = [kv for kv in vals if kv != v and len(by_val[kv]) >= 2]
            for kv in pair_kickers[:2]:
                add_if_ok(cs[:3] + by_val[kv][:2])
        if len(cs) == 4:
            add_if_ok(cs[:4])

    # Rocket
    if RANK_VAL["SJ"] in by_val and RANK_VAL["BJ"] in by_val:
        add_if_ok([by_val[RANK_VAL["SJ"]][0], by_val[RANK_VAL["BJ"]][0]])

    # Straights (5..12)
    seq_vals = [v for v in vals if v <= RANK_VAL["A"]]
    for i in range(len(seq_vals)):
        run = [seq_vals[i]]
        for j in range(i + 1, len(seq_vals)):
            if seq_vals[j] == run[-1] + 1:
                run.append(seq_vals[j])
                if len(run) >= 5:
                    add_if_ok([by_val[v][0] for v in run])
            else:
                break

    # Pair chains (>=3 pairs)
    pair_vals = [v for v in seq_vals if len(by_val[v]) >= 2]
    for i in range(len(pair_vals)):
        run = [pair_vals[i]]
        for j in range(i + 1, len(pair_vals)):
            if pair_vals[j] == run[-1] + 1:
                run.append(pair_vals[j])
                if len(run) >= 3:
                    add_if_ok([c for v in run for c in by_val[v][:2]])
            else:
                break

    # Airplanes (2+ consecutive triples)
    tri_vals = [v for v in seq_vals if len(by_val[v]) >= 3]
    for i in range(len(tri_vals)):
        run = [tri_vals[i]]
        for j in range(i + 1, len(tri_vals)):
            if tri_vals[j] == run[-1] + 1:
                run.append(tri_vals[j])
                if len(run) >= 2:
                    base = [c for v in run for c in by_val[v][:3]]
                    add_if_ok(base)
                    rem_singles = [by_val[v][0] for v in vals if v not in run]
                    if len(rem_singles) >= len(run):
                        add_if_ok(base + rem_singles[: len(run)])
                    rem_pairs = [v for v in vals if v not in run and len(by_val[v]) >= 2]
                    if len(rem_pairs) >= len(run):
                        add_if_ok(base + [c for v in rem_pairs[: len(run)] for c in by_val[v][:2]])
            else:
                break

    # Sort: non-bombs before bombs, smaller rank first, longer combos prioritized when leading
    def sort_key(item: tuple[list[str], tuple[str, int, int]]) -> tuple[int, int, int]:
        cards, (t, rv, ln) = item
        bomb_tier = 2 if t == "rocket" else (1 if t == "bomb" else 0)
        if prev is None:
            return (bomb_tier, -ln, rv)
        return (bomb_tier, rv, ln)

    candidates.sort(key=sort_key)
    return candidates[:max_candidates]


TYPE_ZH = {
    "single": "单张",
    "pair": "对子",
    "triple": "三张",
    "triple_single": "三带一",
    "triple_pair": "三带二",
    "straight": "顺子",
    "pair_chain": "连对",
    "airplane": "飞机",
    "airplane_single": "飞机带单",
    "airplane_pair": "飞机带对",
    "four_two_single": "四带二",
    "four_two_pair": "四带两对",
    "bomb": "炸弹",
    "rocket": "王炸",
}


class DoudizhuGame(BaseGame):
    meta = GameMeta(
        key="doudizhu",
        name="斗地主",
        en_name="Dou Dizhu",
        category="牌类",
        min_players=3,
        max_players=3,
        default_players=3,
        description="54 张牌、叫分抢地主、明示底牌、全牌型（含顺子/连对/飞机/炸弹/王炸）、编号合法候选出牌、炸弹与春天翻倍",
    )

    def _hand_eval(self, hand: list[str]) -> int:
        score = 0
        cnt = Counter(card_rank(c) for c in hand)
        if "BJ" in cnt:
            score += 4
        if "SJ" in cnt:
            score += 3
        score += cnt.get("2", 0) * 2
        score += sum(3 for v in cnt.values() if v == 4)
        return score

    def _visible_hands(self, hands: list[list[str]], reveal_all: bool = False) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for i, seat in enumerate(self.seats):
            if reveal_all or not self.has_human or seat.info.is_human:
                out[seat.info.name] = sort_cards(hands[i])
            else:
                out[seat.info.name] = ["🂠"] * len(hands[i])
        return out

    async def play(self) -> GameResult:
        deck = make_deck()
        self.rng.shuffle(deck)
        hands = [sort_cards(deck[0:17]), sort_cards(deck[17:34]), sort_cards(deck[34:51])]
        kitty = sort_cards(deck[51:54])

        landlord_idx: int | None = None
        base_bid = 1
        multiplier = 1
        bombs_played = 0
        last_play_cards: list[str] = []
        last_play_cls: tuple[str, int, int] | None = None
        last_play_idx: int | None = None
        passes_in_row = 0
        plays_count = [0, 0, 0]

        def snap(current_idx: int, status: str, reveal_all: bool = False) -> dict[str, Any]:
            return {
                "hands": self._visible_hands(hands, reveal_all=reveal_all),
                "hand_counts": {self.seats[i].info.name: len(hands[i]) for i in range(3)},
                "kitty": kitty if landlord_idx is not None else ["🂠", "🂠", "🂠"],
                "landlord": self.seats[landlord_idx].info.name if landlord_idx is not None else None,
                "base_bid": base_bid,
                "multiplier": multiplier,
                "bombs": bombs_played,
                "last_play": {
                    "player": self.seats[last_play_idx].info.name if last_play_idx is not None else None,
                    "cards": list(last_play_cards),
                    "type": TYPE_ZH.get(last_play_cls[0], "") if last_play_cls else "",
                },
                "current_player": self.seats[current_idx].info.name,
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": "斗地主（三人标准局）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(0, "发牌完成，开始叫分抢地主"),
            },
        )

        # Bidding phase
        highest_bid = 0
        highest_bidder = 0
        for i in range(3):
            seat = self.seats[i]
            allowed_bids = [0] + [b for b in (1, 2, 3) if b > highest_bid]
            legal = [{"bid": b} for b in allowed_bids]
            prompt = (
                f"斗地主叫分阶段，你是 {seat.info.name}。\n"
                f"你的手牌（17张）：{' '.join(hands[i])}\n"
                f"当前最高叫分：{highest_bid}，可选叫分：{allowed_bids}（0=不叫）。"
            )

            def validate_bid(a: dict[str, Any], allowed: list[int] = allowed_bids) -> tuple[bool, str]:
                try:
                    b = int(a.get("bid", -1))
                except (TypeError, ValueError):
                    return False, "bid 必须为整数"
                return (b in allowed), f"bid 必须是 {allowed} 之一"

            resp = await self.ask(
                seat,
                round_no=0,
                phase="bid",
                prompt=prompt,
                schema_hint='{"bid": 2}',
                fallback_action={"bid": allowed_bids[0]},
                validator=validate_bid,
                legal_actions=legal,
                context={"hand_score": self._hand_eval(hands[i])},
            )
            bid = int(resp.action["bid"])
            if bid > highest_bid:
                highest_bid = bid
                highest_bidder = i
            msg = f"{seat.info.name} 叫 {bid} 分" if bid > 0 else f"{seat.info.name} 不叫"
            self.broadcast(msg, exclude={seat.info.player_id})
            await self.emit("action", {"message": msg, "state": snap((i + 1) % 3, msg)}, actor=seat.info.name, thought=resp.thought)
            if highest_bid == 3:
                break

        landlord_idx = highest_bidder
        base_bid = max(1, highest_bid)
        hands[landlord_idx] = sort_cards(hands[landlord_idx] + kitty)
        ll_name = self.seats[landlord_idx].info.name
        kitty_msg = f"{ll_name} 以 {base_bid} 分成为地主！明示底牌：{' '.join(kitty)}"
        self.broadcast(kitty_msg)
        await self.emit("phase", {"message": kitty_msg, "state": snap(landlord_idx, kitty_msg)})

        # Super Double (超级加倍 ×2) phase
        super_doublers: list[str] = []
        for offset in range(3):
            p_i = (landlord_idx + offset) % 3
            p_seat = self.seats[p_i]
            role_zh = "地主" if p_i == landlord_idx else "农民"
            resp_dbl = await self.ask(
                p_seat,
                round_no=0,
                phase="double",
                prompt=(
                    f"斗地主【超级加倍阶段】，你是 {p_seat.info.name}（{role_zh}），当前倍率 {multiplier}x。\n"
                    f"你的手牌：{' '.join(hands[p_i])}\n"
                    f"是否选择超级加倍（×2）？"
                ),
                schema_hint='{"action": "double"} 或 {"action": "pass"}',
                fallback_action={"action": "pass"},
                validator=lambda a: (str(a.get("action", "")).lower() in ("double", "pass"), "action 须为 double 或 pass"),
                legal_actions=[{"action": "double", "_label": "⚡ 超级加倍 (×2)"}, {"action": "pass", "_label": "不加倍"}],
                context={"hand_score": self._hand_eval(hands[p_i])},
            )
            if str(resp_dbl.action.get("action", "pass")).lower() == "double":
                multiplier *= 2
                super_doublers.append(p_seat.info.name)
                dmsg = f"⚡ {p_seat.info.name}({role_zh}) 选择超级加倍！当前倍率升至 {multiplier}x"
            else:
                dmsg = f"{p_seat.info.name}({role_zh}) 不加倍"
            self.broadcast(dmsg, exclude={p_seat.info.player_id})
            await self.emit("action", {"message": dmsg, "state": snap(p_i, dmsg)}, actor=p_seat.info.name, thought=resp_dbl.thought)

        # Play phase
        current = landlord_idx
        winner_idx = landlord_idx
        turn_no = 0
        while turn_no < 220:
            turn_no += 1
            seat = self.seats[current]
            must_lead = last_play_idx is None or last_play_idx == current
            prev_cls = None if must_lead else last_play_cls

            candidates = enumerate_legal_plays(hands[current], prev_cls)
            legal_choices: list[dict[str, Any]] = []
            lines: list[str] = []
            if not must_lead:
                legal_choices.append({"choice": 0})
                lines.append("0: 不要 / PASS")
            for idx_c, (cards, cls) in enumerate(candidates, start=1):
                legal_choices.append({"choice": idx_c})
                lines.append(f"{idx_c}: [{' '.join(cards)}] ({TYPE_ZH.get(cls[0], cls[0])})")

            fallback_choice = 0 if (not must_lead and not candidates) else legal_choices[0]["choice"]
            if must_lead and candidates:
                fallback_choice = 1

            role_zh = "地主" if current == landlord_idx else "农民"
            prev_desc = (
                "本轮由你先出（必须出牌）"
                if must_lead
                else f"上家 {self.seats[last_play_idx].info.name} 出牌：[{' '.join(last_play_cards)}] ({TYPE_ZH.get(last_play_cls[0], '')})"  # type: ignore[index]
            )
            prompt = (
                f"斗地主第 {turn_no} 手，你是 {seat.info.name}（{role_zh}），当前倍率 {multiplier}x。\n"
                f"手牌（{len(hands[current])}张）：{' '.join(hands[current])}\n"
                f"场上剩余张数：{', '.join(f'{self.seats[k].info.name}:{len(hands[k])}' for k in range(3))}\n"
                f"{prev_desc}\n"
                f"合法候选编号：\n" + "\n".join(lines[:20])
            )

            valid_ids = {c["choice"] for c in legal_choices}

            def validate_play(a: dict[str, Any], allowed: set[int] = valid_ids) -> tuple[bool, str]:
                try:
                    c = int(a.get("choice", -1))
                except (TypeError, ValueError):
                    return False, "choice 必须为整数编号"
                return (c in allowed), f"choice 必须为合法编号之一 ({sorted(allowed)[:10]}...)"

            resp = await self.ask(
                seat,
                round_no=turn_no,
                phase="play",
                prompt=prompt,
                schema_hint='{"choice": 1}',
                fallback_action={"choice": fallback_choice},
                validator=validate_play,
                legal_actions=legal_choices,
            )
            choice = int(resp.action["choice"])

            if choice == 0:
                passes_in_row += 1
                msg = f"{seat.info.name}({role_zh}) 要不起 (PASS)"
                self.broadcast(msg, exclude={seat.info.player_id})
                if passes_in_row >= 2:
                    last_play_cards = []
                    last_play_cls = None
                    last_play_idx = None
                    passes_in_row = 0
                next_p = (current + 1) % 3
                await self.emit("action", {"message": msg, "state": snap(next_p, msg)}, actor=seat.info.name, thought=resp.thought)
                current = next_p
                continue

            played_cards, played_cls = candidates[choice - 1]
            for c in played_cards:
                hands[current].remove(c)
            plays_count[current] += 1
            last_play_cards = played_cards
            last_play_cls = played_cls
            last_play_idx = current
            passes_in_row = 0
            if played_cls[0] in ("bomb", "rocket"):
                bombs_played += 1
                multiplier *= 2
            t_zh = TYPE_ZH.get(played_cls[0], played_cls[0])
            msg = f"{seat.info.name}({role_zh}) 出 {t_zh}：[{' '.join(played_cards)}]（余 {len(hands[current])} 张）"
            self.broadcast(msg, exclude={seat.info.player_id})

            if not hands[current]:
                winner_idx = current
                await self.emit(
                    "action",
                    {"message": msg + " —— 牌已出完！", "state": snap(current, msg, reveal_all=True)},
                    actor=seat.info.name,
                    thought=resp.thought,
                )
                break

            next_p = (current + 1) % 3
            await self.emit("action", {"message": msg, "state": snap(next_p, msg)}, actor=seat.info.name, thought=resp.thought)
            current = next_p

        # Spring / Anti-Spring check
        spring_note = ""
        farmers = [i for i in range(3) if i != landlord_idx]
        if winner_idx == landlord_idx and all(plays_count[f] == 0 for f in farmers):
            multiplier *= 2
            spring_note = "（触发春天 ×2！）"
        elif winner_idx != landlord_idx and plays_count[landlord_idx] <= 1:
            multiplier *= 2
            spring_note = "（触发反春天 ×2！）"

        unit = float(base_bid * multiplier)
        scores: dict[str, float] = {}
        if winner_idx == landlord_idx:
            winners = [self.seats[landlord_idx].info.name]
            for i, s in enumerate(self.seats):
                scores[s.info.name] = unit * 2 if i == landlord_idx else -unit
            summary = f"地主 {self.seats[landlord_idx].info.name} 获胜！底分 {base_bid} × 倍率 {multiplier}{spring_note}，地主 +{unit * 2:.0f}，农民各 -{unit:.0f}。"
        else:
            winners = [self.seats[f].info.name for f in farmers]
            for i, s in enumerate(self.seats):
                scores[s.info.name] = -unit * 2 if i == landlord_idx else unit
            summary = f"农民阵营（{', '.join(winners)}）获胜！底分 {base_bid} × 倍率 {multiplier}{spring_note}，农民各 +{unit:.0f}，地主 -{unit * 2:.0f}。"

        await self.emit(
            "game_end",
            {"winners": winners, "scores": scores, "summary": summary, "state": snap(winner_idx, summary, reveal_all=True)},
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={
                "landlord": self.seats[landlord_idx].info.name,
                "base_bid": base_bid,
                "multiplier": multiplier,
                "bombs": bombs_played,
                "spring": bool(spring_note),
            },
        )
