"""Gwent (Witcher 3) deterministic 2-player engine: Bo3, 3 rows, Spy/Scorch/Horn/Decoy/Weather/Hero immunity."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

ROWS = ("melee", "ranged", "siege")
ROW_ZH = {"melee": "近战", "ranged": "远程", "siege": "攻城"}

GWENT_DECK_TEMPLATE: list[dict[str, Any]] = [
    {"id": "geralt", "name": "杰洛特", "row": "melee", "power": 15, "hero": True, "ability": None},
    {"id": "ciri", "name": "希里", "row": "melee", "power": 15, "hero": True, "ability": None},
    {"id": "yennefer", "name": "叶奈法", "row": "ranged", "power": 10, "hero": True, "ability": None},
    {"id": "djikstra", "name": "迪科斯彻", "row": "melee", "power": 4, "hero": False, "ability": "spy"},
    {"id": "thaler", "name": "塔勒", "row": "siege", "power": 1, "hero": False, "ability": "spy"},
    {"id": "catapult", "name": "投石机", "row": "siege", "power": 8, "hero": False, "ability": None},
    {"id": "trebuchet", "name": "巨型投石机", "row": "siege", "power": 6, "hero": False, "ability": None},
    {"id": "ballista", "name": "弩炮", "row": "siege", "power": 6, "hero": False, "ability": None},
    {"id": "archer", "name": "精灵弓手", "row": "ranged", "power": 6, "hero": False, "ability": None},
    {"id": "mage", "name": "术士学徒", "row": "ranged", "power": 5, "hero": False, "ability": None},
    {"id": "knight", "name": "瑞达尼亚骑士", "row": "melee", "power": 7, "hero": False, "ability": None},
    {"id": "infantry", "name": "重甲步兵", "row": "melee", "power": 5, "hero": False, "ability": None},
    {"id": "scorch", "name": "灼烧", "row": "special", "power": 0, "hero": False, "ability": "scorch"},
    {"id": "horn", "name": "指挥号角", "row": "special", "power": 0, "hero": False, "ability": "horn"},
    {"id": "decoy", "name": "诱饵", "row": "special", "power": 0, "hero": False, "ability": "decoy"},
    {"id": "frost", "name": "刺骨冰霜", "row": "weather", "power": 0, "hero": False, "ability": "frost"},
    {"id": "fog", "name": "蔽日浓雾", "row": "weather", "power": 0, "hero": False, "ability": "fog"},
    {"id": "rain", "name": "倾盆大雨", "row": "weather", "power": 0, "hero": False, "ability": "rain"},
    {"id": "clear", "name": "晴天", "row": "weather", "power": 0, "hero": False, "ability": "clear"},
]


def calc_row_power(cards: list[dict[str, Any]], weathered: bool, horned: bool) -> int:
    total = 0
    for c in cards:
        if c.get("hero"):
            total += c["power"]
        else:
            val = 1 if weathered else c["power"]
            if horned:
                val *= 2
            total += val
    return total


class GwentGame(BaseGame):
    meta = GameMeta(
        key="gwent",
        name="昆特牌",
        en_name="Gwent",
        category="牌类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="《巫师3》三局两胜田忌赛马：近战/远程/攻城三排、间谍/灼烧/号角/诱饵/天气与英雄卡免疫",
    )

    async def play(self) -> GameResult:
        p0, p1 = self.seats[0], self.seats[1]
        decks = [[dict(c) for c in GWENT_DECK_TEMPLATE] for _ in range(2)]
        for d in decks:
            self.rng.shuffle(d)
        hands = [[decks[i].pop() for _ in range(10)] for i in range(2)]
        gems = [2, 2]

        weather = {"melee": False, "ranged": False, "siege": False}
        rows: list[dict[str, list[dict[str, Any]]]] = [{r: [] for r in ROWS} for _ in range(2)]
        horns: list[dict[str, bool]] = [{r: False for r in ROWS} for _ in range(2)]
        passed = [False, False]

        def player_total(idx: int) -> int:
            return sum(calc_row_power(rows[idx][r], weather[r], horns[idx][r]) for r in ROWS)

        def snap(rnd: int, current_idx: int, status: str, reveal_all: bool = False) -> dict[str, Any]:
            players_view = []
            for i, s in enumerate(self.seats):
                show_h = reveal_all or not self.has_human or s.info.is_human
                players_view.append(
                    {
                        "name": s.info.name,
                        "gems": gems[i],
                        "passed": passed[i],
                        "total": player_total(i),
                        "hand_count": len(hands[i]),
                        "hand": [f"{c['name']}({c['power']})" for c in hands[i]] if show_h else ["🂠"] * len(hands[i]),
                        "rows": {
                            r: {
                                "power": calc_row_power(rows[i][r], weather[r], horns[i][r]),
                                "horn": horns[i][r],
                                "cards": [{"name": c["name"], "power": c["power"], "hero": bool(c.get("hero"))} for c in rows[i][r]],
                            }
                            for r in ROWS
                        },
                    }
                )
            return {
                "round": rnd,
                "weather": dict(weather),
                "players": players_view,
                "current_player": self.seats[current_idx].info.name,
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"昆特牌 Gwent（{p0.info.name} vs {p1.info.name} · 三局两胜）",
                "players": [p0.info.to_dict(), p1.info.to_dict()],
                "state": snap(1, 0, "各抽 10 张初始手牌，第一局开始！"),
            },
        )

        rnd = 0
        starter = 0
        while gems[0] > 0 and gems[1] > 0 and rnd < 3:
            rnd += 1
            weather = {"melee": False, "ranged": False, "siege": False}
            rows = [{r: [] for r in ROWS} for _ in range(2)]
            horns = [{r: False for r in ROWS} for _ in range(2)]
            passed = [False, False]
            curr = starter

            await self.emit("phase", {"message": f"⚔️ 第 {rnd} 小局开始（红宝石：{p0.info.name} {gems[0]} vs {p1.info.name} {gems[1]}）", "state": snap(rnd, curr, f"第 {rnd} 局开战")})

            while not (passed[0] and passed[1]):
                if passed[curr]:
                    curr = 1 - curr
                    continue
                seat = self.seats[curr]
                opp = 1 - curr
                my_tot, opp_tot = player_total(curr), player_total(opp)

                legal: list[dict[str, Any]] = []
                for idx_c, c in enumerate(hands[curr]):
                    ab = c.get("ability")
                    if ab == "decoy":
                        non_heroes = [(r, u_i, u) for r in ROWS for u_i, u in enumerate(rows[curr][r]) if not u.get("hero")]
                        if not non_heroes:
                            continue
                        r_pick, _, u_pick = max(non_heroes, key=lambda x: x[2]["power"])
                        legal.append(
                            {
                                "action": "play",
                                "index": idx_c,
                                "row": r_pick,
                                "_score": 8.0 + u_pick["power"] * 0.5,
                                "_label": f"诱饵收回 {u_pick['name']}({ROW_ZH[r_pick]})",
                            }
                        )
                    elif ab == "horn":
                        best_r = max(ROWS, key=lambda r: calc_row_power(rows[curr][r], weather[r], False))
                        gain = sum(u["power"] for u in rows[curr][best_r] if not u.get("hero"))
                        legal.append(
                            {
                                "action": "play",
                                "index": idx_c,
                                "row": best_r,
                                "_score": float(gain),
                                "_label": f"指挥号角 → {ROW_ZH[best_r]}(+{gain})",
                            }
                        )
                    else:
                        sc = float(c["power"])
                        if ab == "spy":
                            sc = 18.0
                        elif ab == "scorch":
                            opp_max = max((u["power"] for r in ROWS for u in rows[opp][r] if not u.get("hero")), default=0)
                            my_max = max((u["power"] for r in ROWS for u in rows[curr][r] if not u.get("hero")), default=0)
                            sc = float(opp_max * 2) if opp_max > my_max else -5.0
                        elif ab in ("frost", "fog", "rain"):
                            rmap = {"frost": "melee", "fog": "ranged", "rain": "siege"}[ab]
                            opp_p = calc_row_power(rows[opp][rmap], False, horns[opp][rmap])
                            my_p = calc_row_power(rows[curr][rmap], False, horns[curr][rmap])
                            sc = float(opp_p - my_p)
                        elif ab == "clear":
                            sc = 12.0 if any(weather.values()) else -4.0
                        legal.append(
                            {
                                "action": "play",
                                "index": idx_c,
                                "_score": sc,
                                "_label": f"打出 {c['name']}({c['power']}{'★' if c.get('hero') else ''}{f'/{ab}' if ab else ''})",
                            }
                        )

                # Pass heuristics: pass if already ahead and opponent passed, or far behind in R1/R2 with 2 gems
                pass_score = -2.0
                if passed[opp] and my_tot > opp_tot:
                    pass_score = 100.0
                elif rnd == 1 and my_tot - opp_tot < -18 and len(hands[curr]) <= 7:
                    pass_score = 25.0
                elif not hands[curr]:
                    pass_score = 100.0
                legal.append({"action": "pass", "_score": pass_score, "_label": "本局让过 Pass"})

                fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                prompt = (
                    f"昆特牌第 {rnd} 局，你是 {seat.info.name}（红宝石 {gems[curr]}）。\n"
                    f"战力：你 {my_tot} vs 对手 {opp_tot}（对手{'已让过' if passed[opp] else '未让过'}）| 天气：{weather}\n"
                    f"手牌（{len(hands[curr])}张）：" + ", ".join(f"{i}:{c['name']}({c['power']})" for i, c in enumerate(hands[curr]))
                )
                valid_idxs = {a.get("index") for a in legal if a["action"] == "play"}

                def validate_gw(a: dict[str, Any], vidxs: set[Any] = valid_idxs) -> tuple[bool, str]:
                    act = str(a.get("action", "")).lower()
                    if act == "pass":
                        return True, ""
                    if act == "play" and a.get("index") in vidxs:
                        return True, ""
                    return False, "请选合法的 index 出牌或 pass"

                resp = await self.ask(
                    seat,
                    round_no=rnd,
                    phase="play",
                    prompt=prompt,
                    schema_hint='{"action": "play", "index": 0} 或 {"action": "pass"}',
                    fallback_action=fb,
                    validator=validate_gw,
                    legal_actions=legal,
                )
                act = str(resp.action["action"]).lower()
                if act == "pass":
                    passed[curr] = True
                    msg = f"{seat.info.name} 选择本局让过 Pass（锁定战力 {my_tot}）"
                    await self.emit("action", {"message": msg, "state": snap(rnd, opp, msg)}, actor=seat.info.name, thought=resp.thought)
                    curr = opp
                    continue

                card = hands[curr].pop(int(resp.action["index"]))
                ab = card.get("ability")
                if ab == "spy":
                    rows[opp][card["row"]].append(card)
                    drawn = []
                    for _ in range(2):
                        if decks[curr]:
                            drawn.append(decks[curr].pop())
                    hands[curr].extend(drawn)
                    msg = f"🕵️ {seat.info.name} 打出间谍【{card['name']}】到对手{ROW_ZH[card['row']]}排，抽 {len(drawn)} 张牌！"
                elif ab == "scorch":
                    all_nh = [u["power"] for i in (0, 1) for r in ROWS for u in rows[i][r] if not u.get("hero")]
                    if all_nh:
                        mx = max(all_nh)
                        burned = 0
                        for i in (0, 1):
                            for r in ROWS:
                                before = len(rows[i][r])
                                rows[i][r] = [u for u in rows[i][r] if u.get("hero") or u["power"] < mx]
                                burned += before - len(rows[i][r])
                        msg = f"🔥 {seat.info.name} 施放【灼烧】，摧毁全场 {burned} 张最高战力({mx})非英雄单位！"
                    else:
                        msg = f"🔥 {seat.info.name} 施放【灼烧】（场上无非英雄单位）"
                elif ab == "horn":
                    r_t = str(resp.action.get("row", "melee"))
                    if r_t not in ROWS:
                        r_t = "melee"
                    horns[curr][r_t] = True
                    msg = f"📯 {seat.info.name} 在{ROW_ZH[r_t]}排吹响【指挥号角】（非英雄战力 ×2）！"
                elif ab == "decoy":
                    r_t = str(resp.action.get("row", "melee"))
                    if r_t not in ROWS:
                        r_t = "melee"
                    nh = [u for u in rows[curr][r_t] if not u.get("hero")]
                    if nh:
                        pick = max(nh, key=lambda x: x["power"])
                        rows[curr][r_t].remove(pick)
                        hands[curr].append(pick)
                        msg = f"🎭 {seat.info.name} 用【诱饵】收回 {pick['name']} 回手牌！"
                    else:
                        msg = f"🎭 {seat.info.name} 打出【诱饵】"
                elif ab in ("frost", "fog", "rain"):
                    rmap = {"frost": "melee", "fog": "ranged", "rain": "siege"}[ab]
                    weather[rmap] = True
                    msg = f"🌧️ {seat.info.name} 打出天气牌【{card['name']}】，双方{ROW_ZH[rmap]}排非英雄战力降至 1！"
                elif ab == "clear":
                    weather = {"melee": False, "ranged": False, "siege": False}
                    msg = f"☀️ {seat.info.name} 打出【晴天】，清除所有天气效果！"
                else:
                    rows[curr][card["row"]].append(card)
                    hero_tag = "⭐英雄" if card.get("hero") else ""
                    msg = f"{seat.info.name} 部署 {hero_tag}【{card['name']}】({card['power']}) 至{ROW_ZH[card['row']]}排"

                self.broadcast(msg, exclude={seat.info.player_id})
                await self.emit("action", {"message": msg, "state": snap(rnd, opp, msg)}, actor=seat.info.name, thought=resp.thought)
                curr = opp

            t0, t1 = player_total(0), player_total(1)
            if t0 > t1:
                gems[1] -= 1
                starter = 0
                rmsg = f"🏆 第 {rnd} 小局：{p0.info.name} ({t0}) 击败 {p1.info.name} ({t1})！"
            elif t1 > t0:
                gems[0] -= 1
                starter = 1
                rmsg = f"🏆 第 {rnd} 小局：{p1.info.name} ({t1}) 击败 {p0.info.name} ({t0})！"
            else:
                gems[0] -= 1
                gems[1] -= 1
                rmsg = f"🤝 第 {rnd} 小局平局 ({t0}:{t1})，双方各损 1 颗红宝石！"
            await self.emit("round_end", {"message": rmsg, "state": snap(rnd, starter, rmsg)})
            # Draw 1 reinforcement card for next round
            for i in (0, 1):
                if decks[i]:
                    hands[i].append(decks[i].pop())

        if gems[0] > gems[1]:
            winners = [p0.info.name]
            scores = {p0.info.name: 1.0, p1.info.name: 0.0}
            summary = f"昆特牌三局两胜结束：{p0.info.name} 获胜（剩余红宝石 {gems[0]}:{gems[1]}）！"
        elif gems[1] > gems[0]:
            winners = [p1.info.name]
            scores = {p0.info.name: 0.0, p1.info.name: 1.0}
            summary = f"昆特牌三局两胜结束：{p1.info.name} 获胜（剩余红宝石 {gems[1]}:{gems[0]}）！"
        else:
            winners = []
            scores = {p0.info.name: 0.5, p1.info.name: 0.5}
            summary = "昆特牌激战三局，双方握手言和！"

        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(rnd, 0, summary, reveal_all=True)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"rounds": rnd, "gems": {p0.info.name: gems[0], p1.info.name: gems[1]}})
