"""Mini Hearthstone deterministic 2-player engine: 20 HP, 4 classes, mana 1->10, Taunt/Charge/Divine Shield/Battlecry/Deathrattle, 20 cards."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

HERO_CLASSES = [
    {"key": "mage", "name": "法师", "power": "火焰冲击(2费打2)"},
    {"key": "hunter", "name": "猎人", "power": "稳固射击(2费打英雄2)"},
    {"key": "warrior", "name": "战士", "power": "全副武装(2费+2护甲)"},
    {"key": "priest", "name": "牧师", "power": "次级治疗(2费回2血)"},
]

# 20 classic mini-Hearthstone cards
HS_CARDS: list[dict[str, Any]] = [
    {"id": "wisp", "name": "小精灵", "cost": 1, "type": "minion", "atk": 2, "hp": 1, "kw": []},
    {"id": "squire", "name": "银色侍从", "cost": 1, "type": "minion", "atk": 1, "hp": 1, "kw": ["divine_shield"]},
    {"id": "boar", "name": "石牙野猪", "cost": 1, "type": "minion", "atk": 2, "hp": 1, "kw": ["charge"]},
    {"id": "leper", "name": "麻风侏儒", "cost": 1, "type": "minion", "atk": 2, "hp": 1, "kw": ["deathrattle_dmg2"]},
    {"id": "goldshire", "name": "闪金镇步兵", "cost": 1, "type": "minion", "atk": 1, "hp": 3, "kw": ["taunt"]},
    {"id": "croc", "name": "淡水鳄", "cost": 2, "type": "minion", "atk": 2, "hp": 3, "kw": []},
    {"id": "novice", "name": "工程师学徒", "cost": 2, "type": "minion", "atk": 1, "hp": 2, "kw": ["battlecry_draw1"]},
    {"id": "loot", "name": "战利品贮藏者", "cost": 2, "type": "minion", "atk": 2, "hp": 1, "kw": ["deathrattle_draw1"]},
    {"id": "frostbolt", "name": "寒冰箭", "cost": 2, "type": "spell", "effect": "dmg3"},
    {"id": "wolfrider", "name": "狼骑兵", "cost": 3, "type": "minion", "atk": 3, "hp": 1, "kw": ["charge"]},
    {"id": "scarlet", "name": "血色十字军", "cost": 3, "type": "minion", "atk": 3, "hp": 1, "kw": ["divine_shield"]},
    {"id": "grizzly", "name": "铁鬃灰熊", "cost": 3, "type": "minion", "atk": 3, "hp": 3, "kw": ["taunt"]},
    {"id": "intellect", "name": "奥术智慧", "cost": 3, "type": "spell", "effect": "draw2"},
    {"id": "shieldblock", "name": "盾牌格挡", "cost": 3, "type": "spell", "effect": "armor5_draw1"},
    {"id": "senjin", "name": "森金持盾卫士", "cost": 4, "type": "minion", "atk": 3, "hp": 5, "kw": ["taunt"]},
    {"id": "yeti", "name": "冰风雪人", "cost": 4, "type": "minion", "atk": 4, "hp": 5, "kw": []},
    {"id": "fireball", "name": "火球术", "cost": 4, "type": "spell", "effect": "dmg5"},
    {"id": "holy_nova", "name": "神圣新星", "cost": 5, "type": "spell", "effect": "aoe2_heal2"},
    {"id": "argent_cmd", "name": "银色指挥官", "cost": 6, "type": "minion", "atk": 4, "hp": 2, "kw": ["charge", "divine_shield"]},
    {"id": "boulderfist", "name": "石拳食人魔", "cost": 6, "type": "minion", "atk": 6, "hp": 7, "kw": []},
]
assert len(HS_CARDS) == 20


class HearthstoneGame(BaseGame):
    meta = GameMeta(
        key="hearthstone",
        name="迷你炉石传说",
        en_name="Mini Hearthstone",
        category="牌类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="20血对战，4职业英雄技能+法力水晶递增+嘲讽/冲锋/圣盾/战吼/亡语+20张经典卡牌",
    )

    async def play(self) -> GameResult:
        chosen_classes = self.rng.sample(HERO_CLASSES, 2)
        decks = [[dict(c) for c in HS_CARDS] for _ in range(2)]
        for d in decks:
            self.rng.shuffle(d)

        players = [
            {
                "name": self.seats[i].info.name,
                "cls": chosen_classes[i],
                "hp": 20,
                "armor": 0,
                "mana": 0,
                "max_mana": 0,
                "hp_used": False,
                "hand": [decks[i].pop() for _ in range(3 + i)],
                "board": [],  # list of minion dicts with can_attack, shield, etc.
                "fatigue": 0,
            }
            for i in range(2)
        ]

        def deal_hero_dmg(target_idx: int, dmg: int) -> None:
            p = players[target_idx]
            if p["armor"] >= dmg:
                p["armor"] -= dmg
            else:
                rem = dmg - p["armor"]
                p["armor"] = 0
                p["hp"] -= rem

        def draw_card(idx: int) -> str:
            p = players[idx]
            if decks[idx]:
                c = decks[idx].pop()
                if len(p["hand"]) < 10:
                    p["hand"].append(c)
                    return c["name"]
                return f"{c['name']}(爆牌)"
            p["fatigue"] += 1
            deal_hero_dmg(idx, p["fatigue"])
            return f"疲劳-{p['fatigue']}血"

        def cleanup_dead() -> list[str]:
            notes: list[str] = []
            for idx in (0, 1):
                opp = 1 - idx
                alive_m = []
                for m in players[idx]["board"]:
                    if m["hp"] <= 0:
                        notes.append(f"{m['name']}阵亡")
                        if "deathrattle_dmg2" in m["kw"]:
                            deal_hero_dmg(opp, 2)
                            notes.append(f"{m['name']}亡语打敌方英雄2点")
                        if "deathrattle_draw1" in m["kw"]:
                            draw_card(idx)
                            notes.append(f"{m['name']}亡语抽1牌")
                    else:
                        alive_m.append(m)
                players[idx]["board"] = alive_m
            return notes

        def snap(turn: int, curr: int, status: str, reveal_all: bool = False) -> dict[str, Any]:
            return {
                "turn": turn,
                "current_player": players[curr]["name"],
                "players": [
                    {
                        "name": p["name"],
                        "class": p["cls"]["name"],
                        "power": p["cls"]["power"],
                        "hp": p["hp"],
                        "armor": p["armor"],
                        "mana": p["mana"],
                        "max_mana": p["max_mana"],
                        "deck_count": len(decks[i]),
                        "hand_count": len(p["hand"]),
                        "hand": [f"{c['name']}({c['cost']}费)" for c in p["hand"]] if (reveal_all or not self.has_human or self.seats[i].info.is_human) else ["🂠"] * len(p["hand"]),
                        "board": [
                            {
                                "name": m["name"],
                                "atk": m["atk"],
                                "hp": m["hp"],
                                "taunt": "taunt" in m["kw"],
                                "shield": bool(m.get("shield")),
                                "can_attack": bool(m.get("can_attack")),
                            }
                            for m in p["board"]
                        ],
                    }
                    for i, p in enumerate(players)
                ],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"迷你炉石：{players[0]['name']}({players[0]['cls']['name']}) vs {players[1]['name']}({players[1]['cls']['name']})",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, 0, "对战开始！法力水晶 1→10 递增"),
            },
        )

        turn = 0
        while turn < 36 and players[0]["hp"] > 0 and players[1]["hp"] > 0:
            turn += 1
            curr = (turn - 1) % 2
            opp = 1 - curr
            p = players[curr]
            op = players[opp]
            seat = self.seats[curr]

            p["max_mana"] = min(10, p["max_mana"] + 1)
            p["mana"] = p["max_mana"]
            p["hp_used"] = False
            for m in p["board"]:
                m["can_attack"] = True
            drawn = draw_card(curr)
            if p["hp"] <= 0 or op["hp"] <= 0:
                break

            await self.emit("phase", {"message": f"第 {turn} 回合：{p['name']}({p['mana']}费) 抽到 {drawn}", "state": snap(turn, curr, f"{p['name']} 回合 ({p['mana']}费)")})

            # Up to 6 sub-actions per turn
            for _ in range(6):
                if p["hp"] <= 0 or op["hp"] <= 0:
                    break
                legal: list[dict[str, Any]] = []
                # Playable cards
                for idx_c, c in enumerate(p["hand"]):
                    if c["cost"] <= p["mana"]:
                        if c["type"] == "minion" and len(p["board"]) >= 6:
                            continue
                        sc = c["cost"] * 5.0 + (8.0 if c["type"] == "spell" else c.get("atk", 1) * 2.0)
                        legal.append({"action": "play", "index": idx_c, "_score": sc, "_label": f"打出 {c['name']}({c['cost']}费)"})
                # Hero power
                if not p["hp_used"] and p["mana"] >= 2:
                    legal.append({"action": "hero_power", "_score": 11.0, "_label": f"英雄技能：{p['cls']['power']}"})
                # Attacks
                taunts = [i for i, m in enumerate(op["board"]) if "taunt" in m["kw"]]
                for a_i, m in enumerate(p["board"]):
                    if not m.get("can_attack"):
                        continue
                    if taunts:
                        t_i = taunts[0]
                        legal.append({"action": "attack", "attacker": a_i, "target": t_i, "_score": 14.0 + m["atk"], "_label": f"{m['name']}({m['atk']}/{m['hp']}) 攻击嘲讽 {op['board'][t_i]['name']}"})
                    else:
                        legal.append({"action": "attack", "attacker": a_i, "target": "hero", "_score": 16.0 + m["atk"] * 2, "_label": f"{m['name']}({m['atk']}/{m['hp']}) 直击敌方英雄"})
                        for t_i, tm in enumerate(op["board"]):
                            if m["atk"] >= tm["hp"]:
                                legal.append({"action": "attack", "attacker": a_i, "target": t_i, "_score": 15.0 + tm["atk"] * 2, "_label": f"{m['name']} 解掉 {tm['name']}"})
                legal.append({"action": "end", "_score": 0.0, "_label": "结束回合"})

                if len(legal) == 1:
                    break
                fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                opp_board_desc = [f"{m['name']}({m['atk']}/{m['hp']})" for m in op["board"]]
                my_board_desc = [f"{m['name']}({m['atk']}/{m['hp']})" for m in p["board"]]
                prompt = (
                    f"迷你炉石第 {turn} 回合，你是 {p['name']}({p['cls']['name']} {p['hp']}血+{p['armor']}甲，法力 {p['mana']}/{p['max_mana']})。\n"
                    f"对手：{op['name']}({op['hp']}血+{op['armor']}甲)，敌方随从：{opp_board_desc}\n"
                    f"我方随从：{my_board_desc}\n"
                    f"可选操作：" + " | ".join(a["_label"] for a in legal[:10])
                )

                def validate_hs(a: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                    clean = {k: v for k, v in a.items() if not k.startswith("_")}
                    for item in leg:
                        ref = {k: v for k, v in item.items() if not k.startswith("_")}
                        if clean == ref:
                            return True, ""
                    return False, "请从当前合法操作中选择"

                resp = await self.ask(
                    seat,
                    round_no=turn,
                    phase="action",
                    prompt=prompt,
                    schema_hint='{"action": "play", "index": 0} / {"action": "attack", "attacker": 0, "target": "hero"} / {"action": "hero_power"} / {"action": "end"}',
                    fallback_action=fb,
                    validator=validate_hs,
                    legal_actions=legal,
                )
                act = resp.action["action"]
                if act == "end":
                    break
                if act == "play":
                    c = p["hand"].pop(int(resp.action["index"]))
                    p["mana"] -= c["cost"]
                    if c["type"] == "minion":
                        minion = {
                            "name": c["name"],
                            "atk": c["atk"],
                            "hp": c["hp"],
                            "kw": list(c["kw"]),
                            "shield": "divine_shield" in c["kw"],
                            "can_attack": "charge" in c["kw"],
                        }
                        p["board"].append(minion)
                        extra = ""
                        if "battlecry_draw1" in c["kw"]:
                            d1 = draw_card(curr)
                            extra = f"（战吼抽牌：{d1}）"
                        msg = f"{p['name']} 召唤随从【{c['name']}】({c['atk']}/{c['hp']}){extra}"
                    else:
                        eff = c["effect"]
                        if eff == "dmg3":
                            deal_hero_dmg(opp, 3)
                            msg = f"❄️ {p['name']} 施放【寒冰箭】打 {op['name']} 3点！"
                        elif eff == "dmg5":
                            deal_hero_dmg(opp, 5)
                            msg = f"🔥 {p['name']} 施放【火球术】轰击 {op['name']} 5点！"
                        elif eff == "draw2":
                            draw_card(curr)
                            draw_card(curr)
                            msg = f"✨ {p['name']} 施放【奥术智慧】抽 2 张牌！"
                        elif eff == "armor5_draw1":
                            p["armor"] += 5
                            draw_card(curr)
                            msg = f"🛡️ {p['name']} 施放【盾牌格挡】+5护甲并抽1牌！"
                        else:
                            for em in op["board"]:
                                if em.get("shield"):
                                    em["shield"] = False
                                else:
                                    em["hp"] -= 2
                            deal_hero_dmg(opp, 2)
                            p["hp"] = min(20, p["hp"] + 2)
                            cleanup_dead()
                            msg = f"✨ {p['name']} 施放【神圣新星】全场敌方打2并自回2血！"
                elif act == "hero_power":
                    p["mana"] -= 2
                    p["hp_used"] = True
                    ck = p["cls"]["key"]
                    if ck in ("mage", "hunter"):
                        deal_hero_dmg(opp, 2)
                        msg = f"⚡ {p['name']} 发动英雄技能，对 {op['name']} 造成 2 点伤害！"
                    elif ck == "warrior":
                        p["armor"] += 2
                        msg = f"🛡️ {p['name']} 发动全副武装，获得 +2 护甲！"
                    else:
                        p["hp"] = min(20, p["hp"] + 2)
                        msg = f"💚 {p['name']} 发动治疗术，回复 2 点生命！"
                else:
                    att = p["board"][int(resp.action["attacker"])]
                    att["can_attack"] = False
                    tgt = resp.action["target"]
                    if tgt == "hero":
                        deal_hero_dmg(opp, att["atk"])
                        msg = f"⚔️ {p['name']} 的 {att['name']} 攻击 {op['name']} 造成 {att['atk']} 点伤害！"
                    else:
                        def_m = op["board"][int(tgt)]
                        if def_m.get("shield"):
                            def_m["shield"] = False
                        else:
                            def_m["hp"] -= att["atk"]
                        if att.get("shield"):
                            att["shield"] = False
                        else:
                            att["hp"] -= def_m["atk"]
                        notes = cleanup_dead()
                        msg = f"⚔️ {att['name']} 撞击 {def_m['name']}" + (f"（{'，'.join(notes)}）" if notes else "")

                await self.emit("action", {"message": msg, "state": snap(turn, curr, msg)}, actor=p["name"], thought=resp.thought)

        p0, p1 = players[0], players[1]
        if p0["hp"] > p1["hp"]:
            winners = [p0["name"]]
            scores = {p0["name"]: 1.0, p1["name"]: 0.0}
        elif p1["hp"] > p0["hp"]:
            winners = [p1["name"]]
            scores = {p0["name"]: 0.0, p1["name"]: 1.0}
        else:
            winners = []
            scores = {p0["name"]: 0.5, p1["name"]: 0.5}

        summary = f"迷你炉石结束：{p0['name']}({max(0, p0['hp'])}血) vs {p1['name']}({max(0, p1['hp'])}血)，胜者：{'/'.join(winners) or '平局'}！"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(turn, 0, summary, reveal_all=True)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"turns": turn, "final_hp": {p0["name"]: p0["hp"], p1["name"]: p1["hp"]}})
