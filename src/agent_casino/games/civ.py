"""Mini Civ 4X deterministic engine (2-4 players): 37-hex continent, 4 civs, 4-era tech, 6 wonders, formal alliance (+4G) & betrayal (-10 culture)."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

CIVS = [
    {"id": "china", "name": "中华", "color": "#ef4444", "start": (-2, 0), "bonus": "科技+1"},
    {"id": "rome", "name": "罗马", "color": "#a855f7", "start": (2, 0), "bonus": "军团+2战力"},
    {"id": "egypt", "name": "埃及", "color": "#eab308", "start": (0, -2), "bonus": "奇观折扣-2金"},
    {"id": "mongolia", "name": "蒙古", "color": "#38bdf8", "start": (0, 2), "bonus": "铁骑机动"},
]

TECH_TREE = [
    {"era": 1, "id": "writing", "name": "文字", "cost": 6},
    {"era": 2, "id": "feudalism", "name": "封建制度", "cost": 10},
    {"era": 3, "id": "industrial", "name": "工业化", "cost": 14},
    {"era": 4, "id": "spaceflight", "name": "星际航行(科技胜利)", "cost": 18},
]

WONDERS = [
    {"id": "great_wall", "name": "万里长城", "cost": 10, "culture": 6, "defense": 3},
    {"id": "pyramids", "name": "大金字塔", "cost": 10, "culture": 6, "defense": 1},
    {"id": "library", "name": "亚历山大图书馆", "cost": 11, "culture": 5, "science": 3},
    {"id": "colosseum", "name": "罗马斗兽场", "cost": 11, "culture": 7, "defense": 2},
    {"id": "terracotta", "name": "兵马俑", "cost": 12, "culture": 5, "army": 3},
    {"id": "spaceport", "name": "环球航天港", "cost": 14, "culture": 8, "science": 4},
]


def build_37_civ_hexes() -> list[tuple[int, int]]:
    cells = [(q, r) for q in range(-3, 4) for r in range(-3, 4) if abs(-q - r) <= 3]
    assert len(cells) == 37
    return sorted(cells)


CIV_HEXES = build_37_civ_hexes()


def hex_dist(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs((-a[0] - a[1]) - (-b[0] - b[1])))


class CivGame(BaseGame):
    meta = GameMeta(
        key="civ",
        name="迷你文明 4X",
        en_name="Mini Civ 4X",
        category="策略",
        min_players=2,
        max_players=4,
        default_players=4,
        description="37格六边形大陆、中华/罗马/埃及/蒙古4大文明、4时代科技、6奇观、正式结盟(+4金)与背刺扣10文化",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        picked_civs = CIVS[:n]
        players: dict[str, dict[str, Any]] = {}
        for i, s in enumerate(self.seats):
            c = picked_civs[i]
            players[s.info.name] = {
                "civ": c["name"],
                "color": c["color"],
                "capital": c["start"],
                "army_pos": c["start"],
                "army": 5 + (2 if c["id"] == "rome" else 0),
                "city_hp": 12,
                "gold": 8,
                "science": 0,
                "culture": 10,
                "tech_idx": 0,
                "wonders": [],
                "alive": True,
            }

        available_wonders = [dict(w) for w in WONDERS]
        alliances: set[tuple[str, str]] = set()

        def pair_key(a: str, b: str) -> tuple[str, str]:
            return (a, b) if a < b else (b, a)

        def calc_score(nm: str) -> float:
            p = players[nm]
            if not p["alive"]:
                return 0.0
            return float(p["tech_idx"] * 15 + len(p["wonders"]) * 18 + p["culture"] + p["gold"] * 0.5 + p["army"] * 2)

        def snap(turn: int, current_name: str, status: str) -> dict[str, Any]:
            return {
                "turn": turn,
                "hexes": [[q, r] for q, r in CIV_HEXES],
                "alliances": [[a, b] for a, b in sorted(alliances)],
                "available_wonders": [w["name"] for w in available_wonders],
                "current_player": current_name,
                "players": {
                    nm: {
                        "civ": p["civ"],
                        "color": p["color"],
                        "capital": list(p["capital"]),
                        "army_pos": list(p["army_pos"]),
                        "army": p["army"],
                        "city_hp": p["city_hp"],
                        "gold": p["gold"],
                        "science": p["science"],
                        "culture": p["culture"],
                        "era": p["tech_idx"],
                        "wonders": list(p["wonders"]),
                        "alive": p["alive"],
                        "score": round(calc_score(nm), 1),
                    }
                    for nm, p in players.items()
                },
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"迷你文明 4X（{n}大文明 / 37格六边形大陆）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, self.seats[0].info.name, "四大文明起兵大陆：科技 / 征服 / 奇观 / 分数四线争霸！"),
            },
        )

        max_turns = int(self.options.get("turns", 10))
        victory_reason = ""
        winner_name: str | None = None

        for turn in range(1, max_turns + 1):
            if winner_name:
                break
            for seat in self.seats:
                nm = seat.info.name
                p = players[nm]
                if not p["alive"] or winner_name:
                    continue

                # Turn income
                p["gold"] += 4
                p["science"] += 4 + (1 if p["civ"] == "中华" else 0)
                p["culture"] += 2

                others = [s.info.name for s in self.seats if s.info.name != nm and players[s.info.name]["alive"]]
                if not others:
                    winner_name = nm
                    victory_reason = "征服胜利"
                    break

                legal: list[dict[str, Any]] = []
                # 1. Research next era tech
                if p["tech_idx"] < len(TECH_TREE):
                    nxt_t = TECH_TREE[p["tech_idx"]]
                    if p["science"] >= nxt_t["cost"]:
                        legal.append({"action": "research", "_score": 55.0 + p["tech_idx"] * 10, "_label": f"研发 {nxt_t['name']}(耗{nxt_t['cost']}科研)"})
                # 2. Build a World Wonder
                if available_wonders:
                    w0 = available_wonders[0]
                    w_cost = max(4, w0["cost"] - (2 if p["civ"] == "埃及" else 0))
                    if p["gold"] >= w_cost:
                        legal.append({"action": "wonder", "id": w0["id"], "_score": 48.0, "_label": f"建造奇观【{w0['name']}】({w_cost}金)"})
                # 3. Formal Diplomatic Alliance (+4 Gold both!)
                for ot in others:
                    if pair_key(nm, ot) not in alliances:
                        legal.append({"action": "ally", "target": ot, "_score": 32.0 if turn <= 3 else 18.0, "_label": f"正式结盟 {ot}（双方立获+4金）"})
                # 4. Recruit army
                if p["gold"] >= 5:
                    legal.append({"action": "recruit", "_score": 26.0, "_label": "征召军团(+3战力, 耗5金)"})
                # 5. March / Siege enemy capital (note betrayal penalty if allied!)
                for ot in others:
                    is_ally = pair_key(nm, ot) in alliances
                    pen_txt = " ⚠️撕毁盟约扣10文化" if is_ally else ""
                    sc = (35.0 if p["army"] >= players[ot]["army"] + 2 else 16.0) - (20.0 if is_ally else 0.0)
                    legal.append({"action": "attack", "target": ot, "_score": sc, "_label": f"行军攻打 {ot}({players[ot]['civ']}){pen_txt}"})
                legal.append({"action": "develop", "_score": 15.0, "_label": "内政发展(+3科研 +3金 +2文化)"})

                fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                prompt = (
                    f"迷你文明 4X 第 {turn}/{max_turns} 回合，你是 {nm}（{p['civ']} | 金:{p['gold']} 科:{p['science']} 文:{p['culture']} 军:{p['army']} 时代:{p['tech_idx']}/4 奇观:{len(p['wonders'])}）。\n"
                    f"当前盟约：{sorted(alliances)}\n"
                    f"可选行动：\n" + "\n".join(f"- {a['_label']}" for a in legal[:10])
                )

                def validate_civ(a: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                    clean = {k: v for k, v in a.items() if not k.startswith("_")}
                    for item in leg:
                        if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                            return True, ""
                    return False, "请选合法文明行动"

                resp = await self.ask(
                    seat,
                    round_no=turn,
                    phase="turn",
                    prompt=prompt,
                    schema_hint='{"action": "research"} / {"action": "ally", "target": "Bot-2"} / {"action": "attack", "target": "Bot-2"}',
                    fallback_action=fb,
                    validator=validate_civ,
                    legal_actions=legal,
                )
                act = resp.action["action"]
                if act == "research":
                    nxt_t = TECH_TREE[p["tech_idx"]]
                    p["science"] -= nxt_t["cost"]
                    p["tech_idx"] += 1
                    msg = f"🔬 {nm}({p['civ']}) 突破第 {p['tech_idx']} 时代科技【{nxt_t['name']}】！"
                    if p["tech_idx"] >= len(TECH_TREE):
                        winner_name = nm
                        victory_reason = "科技胜利"
                elif act == "wonder":
                    w_obj = next(w for w in available_wonders if w["id"] == resp.action["id"])
                    w_cost = max(4, w_obj["cost"] - (2 if p["civ"] == "埃及" else 0))
                    p["gold"] -= w_cost
                    available_wonders.remove(w_obj)
                    p["wonders"].append(w_obj["name"])
                    p["culture"] += w_obj.get("culture", 0)
                    p["science"] += w_obj.get("science", 0)
                    p["army"] += w_obj.get("army", 0)
                    p["city_hp"] += w_obj.get("defense", 0)
                    msg = f"🏛️ {nm}({p['civ']}) 建成世界奇观【{w_obj['name']}】！"
                    if len(p["wonders"]) >= 3:
                        winner_name = nm
                        victory_reason = "奇观胜利"
                elif act == "ally":
                    tgt = resp.action["target"]
                    alliances.add(pair_key(nm, tgt))
                    p["gold"] += 4
                    players[tgt]["gold"] += 4
                    msg = f"🤝 正式结盟：{nm}({p['civ']}) 与 {tgt}({players[tgt]['civ']}) 签署同盟条约，双方各立获 +4 金！"
                elif act == "recruit":
                    p["gold"] -= 5
                    p["army"] += 3
                    msg = f"⚔️ {nm}({p['civ']}) 扩充军团，总战力升至 {p['army']}"
                elif act == "attack":
                    tgt = resp.action["target"]
                    tp = players[tgt]
                    betray_note = ""
                    pk = pair_key(nm, tgt)
                    if pk in alliances:
                        alliances.remove(pk)
                        p["culture"] -= 10
                        betray_note = "（🗡️ 撕毁盟约背刺！扣除 10 文化！）"
                    # March army toward target capital and clash
                    aq, ar = p["army_pos"]
                    cq, cr = tp["capital"]
                    step_q = 0 if cq == aq else (1 if cq > aq else -1)
                    step_r = 0 if cr == ar else (1 if cr > ar else -1)
                    nxt_pos = (aq + step_q, ar + step_r)
                    if nxt_pos in CIV_HEXES:
                        p["army_pos"] = nxt_pos
                    dmg = max(2, p["army"] - tp["army"] // 2)
                    tp["city_hp"] -= dmg
                    tp["army"] = max(2, tp["army"] - 2)
                    p["army"] = max(2, p["army"] - 1)
                    msg = f"🔥 {nm} 进攻 {tgt} 造成城防 -{dmg}（余 {max(0, tp['city_hp'])}）{betray_note}"
                    if tp["city_hp"] <= 0:
                        tp["alive"] = False
                        msg += f" 🏴 攻陷 {tgt} 首都！"
                        if len([x for x in players.values() if x["alive"]]) <= 1:
                            winner_name = nm
                            victory_reason = "征服胜利"
                else:
                    p["science"] += 3
                    p["gold"] += 3
                    p["culture"] += 2
                    msg = f"🌾 {nm}({p['civ']}) 休养生息（科研+3 金+3 文化+2）"

                self.broadcast(msg, exclude={seat.info.player_id})
                await self.emit("action", {"message": msg, "state": snap(turn, nm, msg)}, actor=nm, thought=resp.thought)

        scores = {nm: calc_score(nm) for nm in players}
        if winner_name:
            winners = [winner_name]
            summary = f"迷你文明 4X 结束！{winner_name}({players[winner_name]['civ']}) 达成【{victory_reason}】！"
        else:
            best = max(scores.values())
            winners = [nm for nm, sc in scores.items() if sc == best]
            victory_reason = "分数胜利"
            summary = f"迷你文明 4X 历时 {max_turns} 回合结束：{'/'.join(winners)} 达成【分数胜利】（{best:.1f}分）！"

        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(max_turns, "", summary)})
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"victory_type": victory_reason, "alliances_remaining": [list(a) for a in sorted(alliances)]},
        )
