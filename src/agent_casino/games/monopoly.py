"""Global Monopoly deterministic engine (2-6 players): 24-tile metro loop, houses/hotels, color monopoly 2x rent, Chance/Chest, Jail & bankruptcy."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

# 24-tile square metro loop board
BOARD_24: list[dict[str, Any]] = [
    {"pos": 0, "name": "起点 GO", "type": "go"},
    {"pos": 1, "name": "曼谷夜市", "type": "prop", "group": "brown", "price": 80, "rent": 14, "house_cost": 50},
    {"pos": 2, "name": "命运", "type": "chest"},
    {"pos": 3, "name": "河内老街", "type": "prop", "group": "brown", "price": 100, "rent": 18, "house_cost": 50},
    {"pos": 4, "name": "所得税", "type": "tax", "amount": 120},
    {"pos": 5, "name": "东方高铁", "type": "rail", "group": "rail", "price": 180, "rent": 40},
    {"pos": 6, "name": "台北信义", "type": "prop", "group": "sky", "price": 140, "rent": 24, "house_cost": 70},
    {"pos": 7, "name": "机会", "type": "chance"},
    {"pos": 8, "name": "首尔明洞", "type": "prop", "group": "sky", "price": 160, "rent": 28, "house_cost": 70},
    {"pos": 9, "name": "东京银座", "type": "prop", "group": "pink", "price": 200, "rent": 36, "house_cost": 100},
    {"pos": 10, "name": "新加坡滨海", "type": "prop", "group": "pink", "price": 220, "rent": 40, "house_cost": 100},
    {"pos": 11, "name": "探监/监狱", "type": "jail"},
    {"pos": 12, "name": "巴黎香街", "type": "prop", "group": "orange", "price": 240, "rent": 44, "house_cost": 120},
    {"pos": 13, "name": "命运", "type": "chest"},
    {"pos": 14, "name": "伦敦金融城", "type": "prop", "group": "orange", "price": 260, "rent": 48, "house_cost": 120},
    {"pos": 15, "name": "欧洲之星", "type": "rail", "group": "rail", "price": 180, "rent": 40},
    {"pos": 16, "name": "苏黎世湖畔", "type": "prop", "group": "red", "price": 280, "rent": 54, "house_cost": 150},
    {"pos": 17, "name": "机会", "type": "chance"},
    {"pos": 18, "name": "迪拜棕榈岛", "type": "prop", "group": "red", "price": 300, "rent": 58, "house_cost": 150},
    {"pos": 19, "name": "免费停车", "type": "free"},
    {"pos": 20, "name": "旧金山硅谷", "type": "prop", "group": "gold", "price": 340, "rent": 68, "house_cost": 180},
    {"pos": 21, "name": "进监狱!", "type": "goto_jail"},
    {"pos": 22, "name": "纽约华尔街", "type": "prop", "group": "blue", "price": 380, "rent": 80, "house_cost": 200},
    {"pos": 23, "name": "香港中环", "type": "prop", "group": "blue", "price": 400, "rent": 90, "house_cost": 200},
]
assert len(BOARD_24) == 24

COLOR_GROUPS: dict[str, list[int]] = {}
for _t in BOARD_24:
    if _t.get("type") == "prop":
        COLOR_GROUPS.setdefault(_t["group"], []).append(_t["pos"])

CHANCE_CARDS = [
    ("股市大涨，派息 +$150", 150, None),
    ("超速罚单 -$80", -80, None),
    ("直飞起点 GO，领 $200！", 200, 0),
    ("税务审计补缴 -$100", -100, None),
    ("房产估值飙升，获得补贴 +$120", 120, None),
]


class MonopolyGame(BaseGame):
    meta = GameMeta(
        key="monopoly",
        name="环球大富翁",
        en_name="Global Monopoly",
        category="策略",
        min_players=2,
        max_players=6,
        default_players=4,
        description="24格方形都市环线：掷骰买地盖房/酒店、同色垄断租金翻倍、机会/命运、入狱越狱与破产清算",
    )

    async def play(self) -> GameResult:
        players: dict[str, dict[str, Any]] = {
            s.info.name: {"pos": 0, "cash": 1200, "jail": 0, "bankrupt": False}
            for s in self.seats
        }
        owners: dict[int, str] = {}
        houses: dict[int, int] = {}  # 0..4 houses, 5 = hotel

        def net_worth(nm: str) -> int:
            p = players[nm]
            if p["bankrupt"]:
                return 0
            val = p["cash"]
            for pos, ow in owners.items():
                if ow == nm:
                    val += BOARD_24[pos].get("price", 0) + houses.get(pos, 0) * BOARD_24[pos].get("house_cost", 0)
            return val

        def has_monopoly(nm: str, group: str) -> bool:
            positions = COLOR_GROUPS.get(group, [])
            return bool(positions) and all(owners.get(pos) == nm for pos in positions)

        def calc_rent(pos: int) -> int:
            tile = BOARD_24[pos]
            ow = owners.get(pos)
            if not ow:
                return 0
            base = tile.get("rent", 0)
            if tile["type"] == "rail":
                cnt = sum(1 for p_i, o in owners.items() if o == ow and BOARD_24[p_i]["type"] == "rail")
                return base * cnt
            h = houses.get(pos, 0)
            if h > 0:
                return base * (2 + h * 2)  # 5 = hotel -> 12x base
            return base * 2 if has_monopoly(ow, tile["group"]) else base

        def check_bankrupt(nm: str, creditor: str | None = None) -> bool:
            p = players[nm]
            if p["cash"] >= 0:
                return False
            # Liquidate properties
            if creditor and not players[creditor]["bankrupt"]:
                players[creditor]["cash"] += max(0, p["cash"])
            for pos in [k for k, o in owners.items() if o == nm]:
                del owners[pos]
                houses.pop(pos, None)
            p["cash"] = 0
            p["bankrupt"] = True
            return True

        def snap(rnd: int, current_name: str, dice: tuple[int, int] | None, status: str) -> dict[str, Any]:
            return {
                "round": rnd,
                "dice": list(dice) if dice else [],
                "board": BOARD_24,
                "owners": {str(k): v for k, v in owners.items()},
                "houses": {str(k): v for k, v in houses.items()},
                "current_player": current_name,
                "players": {
                    nm: {**p, "net_worth": net_worth(nm)}
                    for nm, p in players.items()
                },
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"环球大富翁（{len(self.seats)}人 / 24格都市环线）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, self.seats[0].info.name, None, "开局各持 $1200，争夺全球地标！"),
            },
        )

        max_rounds = int(self.options.get("rounds", 12))
        for rnd in range(1, max_rounds + 1):
            alive = [s for s in self.seats if not players[s.info.name]["bankrupt"]]
            if len(alive) <= 1:
                break
            for seat in alive:
                nm = seat.info.name
                p = players[nm]
                if p["bankrupt"]:
                    continue

                # Jail handling
                if p["jail"] > 0:
                    j_legal = [{"action": "roll_jail", "_score": 15.0, "_label": "尝试掷双骰越狱"}]
                    if p["cash"] >= 50:
                        j_legal.append({"action": "bail", "_score": 25.0, "_label": "支付 $50 保释金出狱"})
                    resp_j = await self.ask(
                        seat,
                        round_no=rnd,
                        phase="jail",
                        prompt=f"大富翁第 {rnd} 轮，{nm} 在监狱中（余 {p['jail']} 回合，现金 ${p['cash']}）。",
                        schema_hint='{"action": "bail"} 或 {"action": "roll_jail"}',
                        fallback_action={"action": "bail" if p["cash"] >= 50 else "roll_jail"},
                        validator=lambda a: (a.get("action") in ("bail", "roll_jail"), "请选择 bail 或 roll_jail"),
                        legal_actions=j_legal,
                    )
                    if resp_j.action["action"] == "bail" and p["cash"] >= 50:
                        p["cash"] -= 50
                        p["jail"] = 0
                        jmsg = f"🔓 {nm} 支付 $50 保释金出狱！"
                        await self.emit("action", {"message": jmsg, "state": snap(rnd, nm, None, jmsg)}, actor=nm, thought=resp_j.thought)
                    else:
                        d1, d2 = self.rng.randint(1, 6), self.rng.randint(1, 6)
                        if d1 == d2:
                            p["jail"] = 0
                            jmsg = f"🎲 {nm} 掷出双骰 ({d1},{d2}) 越狱成功！"
                            await self.emit("action", {"message": jmsg, "state": snap(rnd, nm, (d1, d2), jmsg)}, actor=nm, thought=resp_j.thought)
                        else:
                            p["jail"] -= 1
                            jmsg = f"🔒 {nm} 掷出 ({d1},{d2}) 未越狱，继续留守监狱"
                            await self.emit("action", {"message": jmsg, "state": snap(rnd, nm, (d1, d2), jmsg)}, actor=nm, thought=resp_j.thought)
                            continue

                d1, d2 = self.rng.randint(1, 6), self.rng.randint(1, 6)
                old_pos = p["pos"]
                new_pos = (old_pos + d1 + d2) % 24
                passed_go = new_pos < old_pos
                p["pos"] = new_pos
                if passed_go:
                    p["cash"] += 200
                tile = BOARD_24[new_pos]
                go_txt = "（经过起点+$200）" if passed_go else ""
                note = f"🎲 {nm} 掷出 {d1}+{d2}={d1 + d2}{go_txt}，抵达【{tile['name']}】"

                ttype = tile["type"]
                if ttype == "goto_jail":
                    p["pos"] = 11
                    p["jail"] = 2
                    note += " → 被送入监狱！"
                    await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)
                    continue
                if ttype == "tax":
                    p["cash"] -= tile["amount"]
                    note += f"，缴纳所得税 -${tile['amount']}"
                    if check_bankrupt(nm):
                        note += " 💥 破产清算！"
                    await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)
                    continue
                if ttype in ("chance", "chest"):
                    desc, delta, jump = self.rng.choice(CHANCE_CARDS)
                    p["cash"] += delta
                    if jump is not None:
                        p["pos"] = jump
                    note += f" 🎴 抽卡：{desc}"
                    if check_bankrupt(nm):
                        note += " 💥 破产清算！"
                    await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)
                    continue

                if ttype in ("prop", "rail"):
                    ow = owners.get(new_pos)
                    if ow is None and p["cash"] >= tile["price"]:
                        legal = [
                            {"action": "buy", "_score": 30.0, "_label": f"买下 {tile['name']} (${tile['price']})"},
                            {"action": "skip", "_score": 5.0, "_label": "放弃购买"},
                        ]
                        resp_b = await self.ask(
                            seat,
                            round_no=rnd,
                            phase="buy",
                            prompt=f"{note}（空地，售价 ${tile['price']}，基础租金 ${tile['rent']}，你的现金 ${p['cash']}）。是否买下？",
                            schema_hint='{"action": "buy"} 或 {"action": "skip"}',
                            fallback_action={"action": "buy"},
                            validator=lambda a: (a.get("action") in ("buy", "skip"), "请选择 buy 或 skip"),
                            legal_actions=legal,
                        )
                        if resp_b.action["action"] == "buy":
                            p["cash"] -= tile["price"]
                            owners[new_pos] = nm
                            mono = "（达成同色垄断 2× 租金！）" if (ttype == "prop" and has_monopoly(nm, tile["group"])) else ""
                            note += f" → 购入产权{mono}"
                        else:
                            note += " → 放弃购买"
                        await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm, thought=resp_b.thought)
                    elif ow and ow != nm:
                        rent = calc_rent(new_pos)
                        p["cash"] -= rent
                        players[ow]["cash"] += rent
                        note += f" → 支付 {ow} 租金 ${rent}"
                        if check_bankrupt(nm, creditor=ow):
                            note += f" 💥 {nm} 破产清算！"
                        await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)
                    elif ow == nm and ttype == "prop" and houses.get(new_pos, 0) < 5 and p["cash"] >= tile["house_cost"]:
                        h_now = houses.get(new_pos, 0)
                        b_lbl = "升级酒店🏨" if h_now == 4 else f"加盖房屋🏠({h_now + 1}栋)"
                        resp_h = await self.ask(
                            seat,
                            round_no=rnd,
                            phase="build",
                            prompt=f"{note}（自有地产），是否花费 ${tile['house_cost']} {b_lbl}？",
                            schema_hint='{"action": "build"} 或 {"action": "skip"}',
                            fallback_action={"action": "build"},
                            validator=lambda a: (a.get("action") in ("build", "skip"), "请选择 build 或 skip"),
                            legal_actions=[{"action": "build", "_score": 24.0, "_label": f"{b_lbl}(${tile['house_cost']})"}, {"action": "skip", "_score": 8.0, "_label": "暂不盖房"}],
                        )
                        if resp_h.action["action"] == "build":
                            p["cash"] -= tile["house_cost"]
                            houses[new_pos] = h_now + 1
                            note += f" → {b_lbl}"
                        await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm, thought=resp_h.thought)
                    else:
                        await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)
                else:
                    await self.emit("action", {"message": note, "state": snap(rnd, nm, (d1, d2), note)}, actor=nm)

        scores = {nm: float(net_worth(nm)) for nm in players}
        best = max(scores.values())
        winners = [nm for nm, sc in scores.items() if sc == best]
        summary = f"环球大富翁结束！商业巨头：{'/'.join(winners)}（总资产 ${best:.0f}）。"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(max_rounds, "", None, summary)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"net_worth": scores})
