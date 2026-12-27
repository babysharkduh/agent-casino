"""Balatro Arena deterministic engine (1-6 players): 8-card hand, 4 hands/3 discards, 17 Jokers & Planet shop."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

SUITS = ("♠", "♥", "♣", "♦")
RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A")
RANK_VAL = {r: i + 2 for i, r in enumerate(RANKS)}
CARD_CHIPS = {r: (11 if r == "A" else (10 if r in ("K", "Q", "J", "T") else int(r))) for r in RANKS}

# Base (chips, mult, zh_name, planet_name)
HAND_BASE: dict[str, tuple[int, int, str, str]] = {
    "high_card": (5, 1, "高牌", "冥王星(Pluto)"),
    "pair": (10, 2, "一对", "水星(Mercury)"),
    "two_pair": (20, 2, "两对", "天王星(Uranus)"),
    "three_kind": (30, 3, "三条", "金星(Venus)"),
    "straight": (30, 4, "顺子", "土星(Saturn)"),
    "flush": (35, 4, "同花", "木星(Jupiter)"),
    "full_house": (40, 4, "葫芦", "地球(Earth)"),
    "four_kind": (60, 7, "四条", "火星(Mars)"),
    "straight_flush": (100, 8, "同花顺", "海王星(Neptune)"),
}

# 17 iconic Jokers
JOKER_CATALOG: list[dict[str, Any]] = [
    {"id": "joker", "name": "经典小丑", "cost": 3, "desc": "+4 倍率", "kind": "flat_mult", "val": 4},
    {"id": "greedy", "name": "贪婪小丑", "cost": 4, "desc": "每张♦ +3 倍率", "kind": "suit_mult", "suit": "♦", "val": 3},
    {"id": "lusty", "name": "热烈小丑", "cost": 4, "desc": "每张♥ +3 倍率", "kind": "suit_mult", "suit": "♥", "val": 3},
    {"id": "wrathful", "name": "暴怒小丑", "cost": 4, "desc": "每张♠ +3 倍率", "kind": "suit_mult", "suit": "♠", "val": 3},
    {"id": "gluttonous", "name": "饕餮小丑", "cost": 4, "desc": "每张♣ +3 倍率", "kind": "suit_mult", "suit": "♣", "val": 3},
    {"id": "jolly", "name": "欢乐小丑", "cost": 4, "desc": "含一对 +8 倍率", "kind": "type_mult", "hand": "pair", "val": 8},
    {"id": "zany", "name": "滑稽小丑", "cost": 4, "desc": "含三条 +12 倍率", "kind": "type_mult", "hand": "three_kind", "val": 12},
    {"id": "mad", "name": "疯狂小丑", "cost": 4, "desc": "含两对 +10 倍率", "kind": "type_mult", "hand": "two_pair", "val": 10},
    {"id": "crazy", "name": "狂野小丑", "cost": 4, "desc": "含顺子 +12 倍率", "kind": "type_mult", "hand": "straight", "val": 12},
    {"id": "droll", "name": "诙谐小丑", "cost": 4, "desc": "含同花 +10 倍率", "kind": "type_mult", "hand": "flush", "val": 10},
    {"id": "sly", "name": "狡黠小丑", "cost": 4, "desc": "含一对 +50 筹码", "kind": "type_chips", "hand": "pair", "val": 50},
    {"id": "wily", "name": "机智小丑", "cost": 4, "desc": "含三条 +100 筹码", "kind": "type_chips", "hand": "three_kind", "val": 100},
    {"id": "clever", "name": "聪明小丑", "cost": 4, "desc": "含两对 +80 筹码", "kind": "type_chips", "hand": "two_pair", "val": 80},
    {"id": "devious", "name": "诡计小丑", "cost": 4, "desc": "含顺子 +100 筹码", "kind": "type_chips", "hand": "straight", "val": 100},
    {"id": "crafty", "name": "精明小丑", "cost": 4, "desc": "含同花 +80 筹码", "kind": "type_chips", "hand": "flush", "val": 80},
    {"id": "steel_joker", "name": "钢铁小丑", "cost": 6, "desc": "×1.5 乘算倍率", "kind": "xmult", "val": 1.5},
    {"id": "cavendish", "name": "卡文迪许香蕉", "cost": 7, "desc": "×3.0 乘算倍率", "kind": "xmult", "val": 3.0},
]
assert len(JOKER_CATALOG) == 17


def classify_balatro_play(cards: list[str]) -> str:
    vals = sorted((RANK_VAL[c[0]] for c in cards), reverse=True)
    suits = [c[1] for c in cards]
    cnt = Counter(vals)
    counts = sorted(cnt.values(), reverse=True)
    is_flush = len(cards) == 5 and len(set(suits)) == 1
    uniq = sorted(set(vals), reverse=True)
    is_straight = len(cards) == 5 and len(uniq) == 5 and (
        uniq[0] - uniq[4] == 4 or uniq == [14, 5, 4, 3, 2]
    )
    if is_flush and is_straight:
        return "straight_flush"
    if counts and counts[0] == 4:
        return "four_kind"
    if counts == [3, 2]:
        return "full_house"
    if is_flush:
        return "flush"
    if is_straight:
        return "straight"
    if counts and counts[0] == 3:
        return "three_kind"
    if len(counts) >= 2 and counts[0] == 2 and counts[1] == 2:
        return "two_pair"
    if counts and counts[0] == 2:
        return "pair"
    return "high_card"


def score_balatro_play(
    cards: list[str],
    jokers: list[dict[str, Any]],
    levels: dict[str, int],
) -> tuple[str, int, float, int]:
    htype = classify_balatro_play(cards)
    base_c, base_m, _, _ = HAND_BASE[htype]
    lvl = levels.get(htype, 1)
    chips = base_c + (lvl - 1) * 20 + sum(CARD_CHIPS[c[0]] for c in cards)
    mult = float(base_m + (lvl - 1) * 2)

    for j in jokers:
        kind = j["kind"]
        if kind == "flat_mult":
            mult += j["val"]
        elif kind == "suit_mult":
            mult += sum(j["val"] for c in cards if c[1] == j["suit"])
        elif kind == "type_mult" and j["hand"] == htype:
            mult += j["val"]
        elif kind == "type_chips" and j["hand"] == htype:
            chips += j["val"]
        elif kind == "xmult":
            mult *= j["val"]

    total = int(round(chips * mult))
    return htype, chips, round(mult, 2), total


def _best_hand_combos(
    hand: list[str],
    jokers: list[dict[str, Any]],
    levels: dict[str, int],
    top_k: int = 6,
) -> list[dict[str, Any]]:
    seen: set[tuple[str, ...]] = set()
    scored: list[tuple[int, list[str], str, int, float]] = []
    for r in range(min(5, len(hand)), 0, -1):
        for comb in combinations(hand, r):
            key = tuple(comb)
            if key in seen:
                continue
            seen.add(key)
            ht, ch, mu, tot = score_balatro_play(list(comb), jokers, levels)
            scored.append((tot, list(comb), ht, ch, mu))
    scored.sort(key=lambda x: x[0], reverse=True)
    out: list[dict[str, Any]] = []
    for tot, cs, ht, ch, mu in scored[:top_k]:
        zh = HAND_BASE[ht][2]
        out.append(
            {
                "action": "play",
                "cards": cs,
                "_score": float(tot),
                "_label": f"打出 [{' '.join(cs)}] ({zh}: {ch}×{mu}={tot})",
            }
        )
    return out


class BalatroGame(BaseGame):
    meta = GameMeta(
        key="balatro",
        name="小丑牌竞技场",
        en_name="Balatro Arena",
        category="牌类",
        min_players=1,
        max_players=6,
        default_players=2,
        description="8 张手牌、4 次出牌/3 次弃换、17 张小丑牌与星球牌商店，构建 Chips × Mult Combo 同场飙分",
    )

    async def play(self) -> GameResult:
        antes = int(self.options.get("antes", 2))
        blind_targets = [220, 520, 1100]

        pstates: dict[str, dict[str, Any]] = {}
        for s in self.seats:
            pstates[s.info.name] = {
                "total_score": 0,
                "ante_score": 0,
                "gold": 6,
                "jokers": [],
                "levels": {k: 1 for k in HAND_BASE},
                "hand": [],
                "hands_left": 4,
                "discards_left": 3,
                "last_combo": None,
                "clears": 0,
            }

        def snap(ante: int, phase: str, current_name: str, status: str) -> dict[str, Any]:
            target = blind_targets[min(ante - 1, len(blind_targets) - 1)] if ante > 0 else blind_targets[0]
            return {
                "ante": ante,
                "total_antes": antes,
                "blind_target": target,
                "phase": phase,
                "current_player": current_name,
                "players": {
                    nm: {
                        "total_score": ps["total_score"],
                        "ante_score": ps["ante_score"],
                        "gold": ps["gold"],
                        "jokers": [{"name": j["name"], "desc": j["desc"]} for j in ps["jokers"]],
                        "hand": list(ps["hand"]),
                        "hands_left": ps["hands_left"],
                        "discards_left": ps["discards_left"],
                        "last_combo": ps["last_combo"],
                        "clears": ps["clears"],
                    }
                    for nm, ps in pstates.items()
                },
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"小丑牌竞技场 Balatro（{len(self.seats)}人 / {antes} 关盲注赛）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, "init", self.seats[0].info.name, "发牌就绪，准备构建 Chips × Mult Combo！"),
            },
        )

        for ante in range(1, antes + 1):
            target = blind_targets[min(ante - 1, len(blind_targets) - 1)]
            await self.emit("phase", {"message": f"🃏 第 {ante}/{antes} 关盲注开启！过关目标：{target} 分", "state": snap(ante, "blind", "", f"第 {ante} 关目标 {target}")})

            for seat in self.seats:
                nm = seat.info.name
                ps = pstates[nm]
                deck = [f"{r}{s}" for s in SUITS for r in RANKS]
                self.rng.shuffle(deck)
                ps["hand"] = [deck.pop() for _ in range(8)]
                ps["ante_score"] = 0
                ps["hands_left"] = 4
                ps["discards_left"] = 3

                while ps["hands_left"] > 0 and ps["ante_score"] < target:
                    combos = _best_hand_combos(ps["hand"], ps["jokers"], ps["levels"], top_k=6)
                    legal = list(combos)
                    # Add a smart discard option if discards remain
                    if ps["discards_left"] > 0 and len(deck) >= 3:
                        weak_cards = sorted(ps["hand"], key=lambda c: RANK_VAL[c[0]])[:3]
                        legal.append(
                            {
                                "action": "discard",
                                "cards": weak_cards,
                                "_score": combos[0]["_score"] * 0.65 if combos else 10.0,
                                "_label": f"弃换 [{' '.join(weak_cards)}]（余 {ps['discards_left']} 次）",
                            }
                        )
                    fallback = {k: v for k, v in legal[0].items() if not k.startswith("_")}
                    prompt = (
                        f"小丑牌第 {ante} 关（目标 {target}，当前 {ps['ante_score']}），你是 {nm}。\n"
                        f"剩余出牌：{ps['hands_left']} | 剩余弃牌：{ps['discards_left']} | 小丑：{[j['name'] for j in ps['jokers']]}\n"
                        f"8张手牌：{' '.join(ps['hand'])}\n"
                        f"推荐选项：\n" + "\n".join(f"- {a['_label']}" for a in legal)
                    )

                    def validate_turn(a: dict[str, Any], hand_now: list[str] = ps["hand"], disc_left: int = ps["discards_left"]) -> tuple[bool, str]:
                        act = str(a.get("action", "")).lower()
                        cards = a.get("cards", [])
                        if act not in ("play", "discard"):
                            return False, "action 必须是 play 或 discard"
                        if act == "discard" and disc_left <= 0:
                            return False, "没有剩余弃牌次数"
                        if not isinstance(cards, list) or not (1 <= len(cards) <= 5):
                            return False, "cards 须为 1-5 张牌"
                        hc = Counter(hand_now)
                        for c in cards:
                            if hc[c] <= 0:
                                return False, f"手牌中缺少 {c}"
                            hc[c] -= 1
                        return True, ""

                    resp = await self.ask(
                        seat,
                        round_no=ante,
                        phase="play",
                        prompt=prompt,
                        schema_hint='{"action": "play", "cards": ["A♠", "A♥"]} 或 {"action": "discard", "cards": ["2♣", "3♦"]}',
                        fallback_action=fallback,
                        validator=validate_turn,
                        legal_actions=legal,
                    )
                    act = str(resp.action["action"]).lower()
                    chosen = list(resp.action["cards"])
                    for c in chosen:
                        ps["hand"].remove(c)
                    while len(ps["hand"]) < 8 and deck:
                        ps["hand"].append(deck.pop())

                    if act == "discard":
                        ps["discards_left"] -= 1
                        msg = f"{nm} 弃换 {len(chosen)} 张牌（余 {ps['discards_left']} 次弃牌）"
                    else:
                        ps["hands_left"] -= 1
                        ht, ch, mu, tot = score_balatro_play(chosen, ps["jokers"], ps["levels"])
                        ps["ante_score"] += tot
                        ps["total_score"] += tot
                        zh = HAND_BASE[ht][2]
                        ps["last_combo"] = {"cards": chosen, "hand": zh, "chips": ch, "mult": mu, "score": tot}
                        msg = f"{nm} 打出 {zh}[{' '.join(chosen)}] → {ch} × {mu} = +{tot} 分！（本关 {ps['ante_score']}/{target}）"

                    await self.emit("action", {"message": msg, "state": snap(ante, "play", nm, msg)}, actor=nm, thought=resp.thought)

                if ps["ante_score"] >= target:
                    ps["clears"] += 1
                    reward = 5 + ps["hands_left"]
                    ps["gold"] += reward
                    cmsg = f"🎉 {nm} 突破第 {ante} 关盲注（{ps['ante_score']} ≥ {target}），奖励 +{reward} 金币！"
                else:
                    ps["gold"] += 2
                    cmsg = f"{nm} 第 {ante} 关得分 {ps['ante_score']}/{target}（获得安慰 +2 金币）"
                await self.emit("round_end", {"message": cmsg, "state": snap(ante, "clear", nm, cmsg)})

                # Shop phase between antes
                if ante < antes:
                    shop_jokers = self.rng.sample([j for j in JOKER_CATALOG if j not in ps["jokers"]], k=2)
                    planet_key = self.rng.choice(["pair", "two_pair", "three_kind", "flush", "straight", "full_house"])
                    planet_name = HAND_BASE[planet_key][3]
                    shop_legal: list[dict[str, Any]] = []
                    for j in shop_jokers:
                        if ps["gold"] >= j["cost"] and len(ps["jokers"]) < 5:
                            shop_legal.append(
                                {
                                    "action": "buy_joker",
                                    "id": j["id"],
                                    "_score": 50.0 if j["kind"] == "xmult" else 30.0,
                                    "_label": f"买小丑 {j['name']}({j['desc']}, ${j['cost']})",
                                }
                            )
                    if ps["gold"] >= 3:
                        shop_legal.append(
                            {
                                "action": "buy_planet",
                                "hand": planet_key,
                                "_score": 22.0,
                                "_label": f"买星球牌 {planet_name} 升级 {HAND_BASE[planet_key][2]} ($3)",
                            }
                        )
                    shop_legal.append({"action": "skip", "_score": 5.0, "_label": "跳过商店存钱"})
                    fb_shop = {k: v for k, v in shop_legal[0].items() if not k.startswith("_")}
                    valid_shop_ids = {(a["action"], a.get("id") or a.get("hand") or "") for a in shop_legal}
                    resp_s = await self.ask(
                        seat,
                        round_no=ante,
                        phase="shop",
                        prompt=f"小丑牌商店，你是 {nm}（持有 ${ps['gold']}）：" + " | ".join(a["_label"] for a in shop_legal),
                        schema_hint='{"action": "buy_joker", "id": "joker"} / {"action": "buy_planet", "hand": "pair"} / {"action": "skip"}',
                        fallback_action=fb_shop,
                        validator=lambda a, vs=valid_shop_ids: (
                            (str(a.get("action", "")).lower(), str(a.get("id") or a.get("hand") or "")) in vs,
                            "请选择商店内可购买项或 skip",
                        ),
                        legal_actions=shop_legal,
                    )
                    s_act = str(resp_s.action["action"]).lower()
                    if s_act == "buy_joker":
                        j_obj = next(j for j in shop_jokers if j["id"] == resp_s.action["id"])
                        ps["gold"] -= j_obj["cost"]
                        ps["jokers"].append(j_obj)
                        smsg = f"🛒 {nm} 购入小丑牌【{j_obj['name']}】({j_obj['desc']})"
                    elif s_act == "buy_planet":
                        ps["gold"] -= 3
                        ps["levels"][planet_key] += 1
                        smsg = f"🪐 {nm} 使用 {planet_name}，{HAND_BASE[planet_key][2]} 升至 Lv.{ps['levels'][planet_key]}！"
                    else:
                        smsg = f"{nm} 离开商店"
                    await self.emit("action", {"message": smsg, "state": snap(ante, "shop", nm, smsg)}, actor=nm, thought=resp_s.thought)

        scores = {nm: float(ps["total_score"]) for nm, ps in pstates.items()}
        best = max(scores.values())
        winners = [nm for nm, sc in scores.items() if sc == best]
        summary = f"小丑牌竞技场结束！冠军：{'/'.join(winners)}（总分 {best:.0f}，过关 {pstates[winners[0]]['clears']}/{antes}）。"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(antes, "done", "", summary)})
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"antes": antes, "clears": {nm: ps["clears"] for nm, ps in pstates.items()}},
        )
