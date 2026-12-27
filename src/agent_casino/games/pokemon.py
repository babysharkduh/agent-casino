"""Pokemon TCG Pocket deterministic 2-player engine (key='pokemon'): 3 prize pts, 4 EX decks, energy, evolution, weakness +20, coin flip, Oak/Sabrina/Misty."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

WEAKNESS = {
    "fire": "water",
    "water": "lightning",
    "lightning": "fighting",
    "psychic": "dark",
}

DECK_THEMES: dict[str, dict[str, Any]] = {
    "pikachu": {
        "title": "皮卡丘 EX 雷电卡组",
        "energy": "lightning",
        "cards": [
            {"id": "pika_ex", "name": "皮卡丘 EX", "kind": "pokemon", "stage": 0, "ex": True, "type": "lightning", "hp": 120, "cost": 2, "atk_name": "环形电路", "dmg": 60, "coin_bonus": 30},
            {"id": "voltorb", "name": "霹雳电球", "kind": "pokemon", "stage": 0, "ex": False, "type": "lightning", "hp": 60, "cost": 1, "atk_name": "撞击", "dmg": 20, "evolves_to": "electrode"},
            {"id": "electrode", "name": "顽皮雷弹", "kind": "pokemon", "stage": 1, "from": "voltorb", "ex": False, "type": "lightning", "hp": 90, "cost": 2, "atk_name": "电球", "dmg": 70},
            {"id": "zapdos", "name": "闪电鸟", "kind": "pokemon", "stage": 0, "ex": False, "type": "lightning", "hp": 100, "cost": 2, "atk_name": "雷鸣飓风", "dmg": 40, "coin_bonus": 40},
            {"id": "oak", "name": "大木博士", "kind": "trainer", "effect": "oak"},
            {"id": "sabrina", "name": "娜姿", "kind": "trainer", "effect": "sabrina"},
        ],
    },
    "charizard": {
        "title": "喷火龙 EX 烈焰卡组",
        "energy": "fire",
        "cards": [
            {"id": "charmander", "name": "小火龙", "kind": "pokemon", "stage": 0, "ex": False, "type": "fire", "hp": 60, "cost": 1, "atk_name": "火花", "dmg": 30, "evolves_to": "charizard_ex"},
            {"id": "charizard_ex", "name": "喷火龙 EX", "kind": "pokemon", "stage": 1, "from": "charmander", "ex": True, "type": "fire", "hp": 180, "cost": 3, "atk_name": "红莲风暴", "dmg": 130},
            {"id": "moltres_ex", "name": "火焰鸟 EX", "kind": "pokemon", "stage": 0, "ex": True, "type": "fire", "hp": 140, "cost": 2, "atk_name": "炽焰翼", "dmg": 70},
            {"id": "growlithe", "name": "卡蒂狗", "kind": "pokemon", "stage": 0, "ex": False, "type": "fire", "hp": 70, "cost": 1, "atk_name": "咬住", "dmg": 30},
            {"id": "oak", "name": "大木博士", "kind": "trainer", "effect": "oak"},
            {"id": "sabrina", "name": "娜姿", "kind": "trainer", "effect": "sabrina"},
        ],
    },
    "articuno": {
        "title": "急冻鸟 EX 寒冰卡组",
        "energy": "water",
        "cards": [
            {"id": "articuno_ex", "name": "急冻鸟 EX", "kind": "pokemon", "stage": 0, "ex": True, "type": "water", "hp": 140, "cost": 3, "atk_name": "暴风雪", "dmg": 80, "bench_splash": 10},
            {"id": "staryu", "name": "海星星", "kind": "pokemon", "stage": 0, "ex": False, "type": "water", "hp": 50, "cost": 1, "atk_name": "水枪", "dmg": 20, "evolves_to": "starmie_ex"},
            {"id": "starmie_ex", "name": "宝石海星 EX", "kind": "pokemon", "stage": 1, "from": "staryu", "ex": True, "type": "water", "hp": 130, "cost": 2, "atk_name": "水炮", "dmg": 90},
            {"id": "lapras", "name": "拉普拉斯", "kind": "pokemon", "stage": 0, "ex": False, "type": "water", "hp": 100, "cost": 2, "atk_name": "冲浪", "dmg": 50},
            {"id": "misty", "name": "小霞", "kind": "trainer", "effect": "misty"},
            {"id": "oak", "name": "大木博士", "kind": "trainer", "effect": "oak"},
        ],
    },
    "mewtwo": {
        "title": "超梦 EX 念力卡组",
        "energy": "psychic",
        "cards": [
            {"id": "mewtwo_ex", "name": "超梦 EX", "kind": "pokemon", "stage": 0, "ex": True, "type": "psychic", "hp": 150, "cost": 3, "atk_name": "精神驱动", "dmg": 120},
            {"id": "ralts", "name": "拉鲁拉丝", "kind": "pokemon", "stage": 0, "ex": False, "type": "psychic", "hp": 60, "cost": 1, "atk_name": "念力", "dmg": 20, "evolves_to": "gardevoir"},
            {"id": "gardevoir", "name": "沙奈朵", "kind": "pokemon", "stage": 1, "from": "ralts", "ex": False, "type": "psychic", "hp": 110, "cost": 2, "atk_name": "精神强念", "dmg": 60},
            {"id": "gengar", "name": "耿鬼", "kind": "pokemon", "stage": 0, "ex": False, "type": "psychic", "hp": 100, "cost": 2, "atk_name": "暗影球", "dmg": 60},
            {"id": "oak", "name": "大木博士", "kind": "trainer", "effect": "oak"},
            {"id": "sabrina", "name": "娜姿", "kind": "trainer", "effect": "sabrina"},
        ],
    },
}


def _make_mon_instance(card: dict[str, Any]) -> dict[str, Any]:
    inst = dict(card)
    inst["max_hp"] = card["hp"]
    inst["energy"] = 0
    return inst


class PokemonGame(BaseGame):
    meta = GameMeta(
        key="pokemon",
        name="宝可梦卡牌",
        en_name="Pokemon TCG Pocket",
        category="牌类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="PTCG Pocket 3奖赏分制：皮卡丘/喷火龙/急冻鸟/超梦EX四套主题卡组，贴能/进化/弱点+20/硬币/大木娜姿小霞",
    )

    async def play(self) -> GameResult:
        theme_keys = self.rng.sample(list(DECK_THEMES.keys()), 2)
        players: list[dict[str, Any]] = []
        for i in range(2):
            th = DECK_THEMES[theme_keys[i]]
            deck = [dict(c) for c in th["cards"] for _ in range(2)]  # 12-card pocket deck
            self.rng.shuffle(deck)
            basics = [c for c in deck if c["kind"] == "pokemon" and c["stage"] == 0]
            starter = basics[0]
            deck.remove(starter)
            hand = [deck.pop() for _ in range(4)]
            players.append(
                {
                    "name": self.seats[i].info.name,
                    "deck_title": th["title"],
                    "energy_type": th["energy"],
                    "deck": deck,
                    "hand": hand,
                    "active": _make_mon_instance(starter),
                    "bench": [],
                    "points": 0,
                }
            )

        def snap(turn: int, curr: int, status: str, reveal_all: bool = False) -> dict[str, Any]:
            return {
                "turn": turn,
                "current_player": players[curr]["name"],
                "players": [
                    {
                        "name": p["name"],
                        "deck_title": p["deck_title"],
                        "energy_type": p["energy_type"],
                        "points": p["points"],
                        "active": dict(p["active"]) if p["active"] else None,
                        "bench": [dict(b) for b in p["bench"]],
                        "hand_count": len(p["hand"]),
                        "hand": [c["name"] for c in p["hand"]] if (reveal_all or not self.has_human or self.seats[i].info.is_human) else ["🂠"] * len(p["hand"]),
                    }
                    for i, p in enumerate(players)
                ],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"宝可梦卡牌：{players[0]['name']}({players[0]['deck_title']}) vs {players[1]['name']}({players[1]['deck_title']})",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, 0, "战斗场就绪！先拿 3 奖赏分获胜（EX 击倒得 2 分）"),
            },
        )

        turn = 0
        winner_idx: int | None = None
        while turn < 30 and winner_idx is None:
            turn += 1
            curr = (turn - 1) % 2
            opp = 1 - curr
            p, op = players[curr], players[opp]
            seat = self.seats[curr]

            if p["deck"]:
                p["hand"].append(p["deck"].pop())

            # Energy Zone: 1 energy per turn
            energy_available = True
            trainer_used = False

            for _ in range(5):
                legal: list[dict[str, Any]] = []
                # Attach energy
                if energy_available and p["active"]:
                    legal.append({"action": "attach", "target": "active", "_score": 45.0, "_label": f"能量区贴能 → {p['active']['name']}"})
                    for bi, bmon in enumerate(p["bench"]):
                        legal.append({"action": "attach", "target": f"bench:{bi}", "_score": 30.0, "_label": f"贴能 → 备战 {bmon['name']}"})
                # Place basic on bench / Evolve / Play trainer
                for idx_c, c in enumerate(p["hand"]):
                    if c["kind"] == "pokemon" and c["stage"] == 0 and len(p["bench"]) < 3:
                        legal.append({"action": "bench", "index": idx_c, "_score": 38.0, "_label": f"上场备战：{c['name']}"})
                    elif c["kind"] == "pokemon" and c["stage"] == 1:
                        if p["active"] and p["active"]["id"] == c.get("from"):
                            legal.append({"action": "evolve", "index": idx_c, "target": "active", "_score": 60.0, "_label": f"进化战斗场 → {c['name']}"})
                        for bi, bmon in enumerate(p["bench"]):
                            if bmon["id"] == c.get("from"):
                                legal.append({"action": "evolve", "index": idx_c, "target": f"bench:{bi}", "_score": 52.0, "_label": f"进化备战 → {c['name']}"})
                    elif c["kind"] == "trainer" and not trainer_used:
                        if c["effect"] == "sabrina" and not op["bench"]:
                            continue
                        legal.append({"action": "trainer", "index": idx_c, "_score": 55.0, "_label": f"训练家：{c['name']}"})
                # Attack (ends turn)
                if p["active"] and p["active"]["energy"] >= p["active"]["cost"] and turn > 1:
                    legal.append({"action": "attack", "_score": 40.0 if not energy_available else 25.0, "_label": f"攻击：{p['active']['atk_name']}({p['active']['dmg']}伤)"})
                legal.append({"action": "end", "_score": 1.0, "_label": "结束回合"})

                fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                prompt = (
                    f"宝可梦卡牌第 {turn} 回合，你是 {p['name']}（奖赏分 {p['points']}/3）。\n"
                    f"战斗场：{p['active']['name']}({p['active']['hp']}/{p['active']['max_hp']}HP, 能量{p['active']['energy']}/{p['active']['cost']})\n"
                    f"对手战斗场：{op['active']['name']}({op['active']['hp']}/{op['active']['max_hp']}HP, 奖赏{op['points']}/3)\n"
                    f"可选：" + " | ".join(a["_label"] for a in legal[:8])
                )

                def validate_pk(a: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                    clean = {k: v for k, v in a.items() if not k.startswith("_")}
                    for item in leg:
                        if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                            return True, ""
                    return False, "请选合法动作"

                resp = await self.ask(
                    seat,
                    round_no=turn,
                    phase="turn",
                    prompt=prompt,
                    schema_hint='{"action": "attach", "target": "active"} / {"action": "attack"} / {"action": "end"}',
                    fallback_action=fb,
                    validator=validate_pk,
                    legal_actions=legal,
                )
                act = resp.action["action"]
                if act == "end":
                    break
                if act == "attach":
                    energy_available = False
                    tgt = resp.action["target"]
                    mon = p["active"] if tgt == "active" else p["bench"][int(tgt.split(":")[1])]
                    mon["energy"] += 1
                    msg = f"⚡ {p['name']} 为 {mon['name']} 贴上 1 枚 {p['energy_type']} 能量（共 {mon['energy']}）"
                elif act == "bench":
                    c = p["hand"].pop(int(resp.action["index"]))
                    p["bench"].append(_make_mon_instance(c))
                    msg = f"{p['name']} 将 {c['name']} 放置到备战区"
                elif act == "evolve":
                    c = p["hand"].pop(int(resp.action["index"]))
                    tgt = resp.action["target"]
                    old = p["active"] if tgt == "active" else p["bench"][int(tgt.split(":")[1])]
                    dmg_taken = old["max_hp"] - old["hp"]
                    evo = _make_mon_instance(c)
                    evo["energy"] = old["energy"]
                    evo["hp"] = max(10, evo["max_hp"] - dmg_taken)
                    if tgt == "active":
                        p["active"] = evo
                    else:
                        p["bench"][int(tgt.split(":")[1])] = evo
                    msg = f"✨ {p['name']} 将 {old['name']} 进化为【{evo['name']}】({evo['hp']}HP)！"
                elif act == "trainer":
                    trainer_used = True
                    c = p["hand"].pop(int(resp.action["index"]))
                    eff = c["effect"]
                    if eff == "oak":
                        got = 0
                        for _ in range(2):
                            if p["deck"]:
                                p["hand"].append(p["deck"].pop())
                                got += 1
                        msg = f"🧑‍🔬 {p['name']} 使用【大木博士】，抽 {got} 张牌！"
                    elif eff == "sabrina":
                        op["active"], op["bench"][0] = op["bench"][0], op["active"]
                        msg = f"🔮 {p['name']} 使用【娜姿】，强制 {op['name']} 切换 {op['active']['name']} 上场！"
                    else:
                        heads = 0
                        while self.rng.random() < 0.5 and heads < 4:
                            heads += 1
                        if p["active"]:
                            p["active"]["energy"] += heads
                        msg = f"💧 {p['name']} 使用【小霞】翻硬币正面 {heads} 次，为 {p['active']['name']} 附加 +{heads} 水能量！"
                else:
                    # Attack
                    atk_mon = p["active"]
                    def_mon = op["active"]
                    dmg = int(atk_mon["dmg"])
                    notes: list[str] = []
                    if atk_mon.get("coin_bonus"):
                        if self.rng.random() < 0.5:
                            dmg += int(atk_mon["coin_bonus"])
                            notes.append(f"硬币正面+{atk_mon['coin_bonus']}")
                        else:
                            notes.append("硬币反面")
                    if WEAKNESS.get(def_mon["type"]) == atk_mon["type"]:
                        dmg += 20
                        notes.append("弱点+20")
                    def_mon["hp"] -= dmg
                    if atk_mon.get("bench_splash"):
                        for bm in op["bench"]:
                            bm["hp"] = max(10, bm["hp"] - int(atk_mon["bench_splash"]))
                    note_txt = f"（{'，'.join(notes)}）" if notes else ""
                    msg = f"💥 {atk_mon['name']} 施放【{atk_mon['atk_name']}】对 {def_mon['name']} 造成 {dmg} 伤害{note_txt}！"
                    if def_mon["hp"] <= 0:
                        prize = 2 if def_mon.get("ex") else 1
                        p["points"] += prize
                        msg += f" 击倒 {def_mon['name']}，得 +{prize} 奖赏分（{p['points']}/3）！"
                        if p["points"] >= 3:
                            winner_idx = curr
                        elif op["bench"]:
                            op["active"] = op["bench"].pop(0)
                        else:
                            op["active"] = None
                            winner_idx = curr
                    await self.emit("action", {"message": msg, "state": snap(turn, opp, msg)}, actor=p["name"], thought=resp.thought)
                    break

                await self.emit("action", {"message": msg, "state": snap(turn, curr, msg)}, actor=p["name"], thought=resp.thought)

        if winner_idx is None:
            winner_idx = 0 if players[0]["points"] >= players[1]["points"] else 1
        w = players[winner_idx]["name"]
        l = players[1 - winner_idx]["name"]
        winners = [w]
        scores = {players[i]["name"]: float(players[i]["points"]) for i in range(2)}
        summary = f"宝可梦卡牌结束：{w}（{players[winner_idx]['points']}奖赏分）击败 {l}（{players[1 - winner_idx]['points']}奖赏分）！"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(turn, winner_idx, summary, reveal_all=True)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"turns": turn, "points": scores})
