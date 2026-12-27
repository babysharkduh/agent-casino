"""Terraforming Mars deterministic engine (2-4 players): 19-hex map, 4 megacorps, 24 projects, explicit hex selection."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

HEX_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))

MARS_CORPS = [
    {"name": "信用集团 Credicor", "mc": 34, "steel": 2, "plant": 1, "heat": 1, "bonus": "高起始资金"},
    {"name": "生态线 Ecoline", "mc": 24, "steel": 1, "plant": 4, "heat": 0, "bonus": "绿植加速"},
    {"name": "太阳神 Helion", "mc": 28, "steel": 1, "plant": 0, "heat": 4, "bonus": "热能升温"},
    {"name": "塔尔西斯 Tharsis", "mc": 26, "steel": 2, "plant": 1, "heat": 1, "bonus": "城市大师"},
]

# 24 Project Cards
MARS_PROJECTS: list[dict[str, Any]] = [
    {"id": "p01", "name": "巨型小行星", "cost": 14, "temp": 2, "oceans": 0, "o2": 0, "vp": 1, "tile": None},
    {"id": "p02", "name": "彗星撞击", "cost": 16, "temp": 1, "oceans": 1, "o2": 0, "vp": 1, "tile": "ocean"},
    {"id": "p03", "name": "极地冰盖融化", "cost": 15, "temp": 0, "oceans": 2, "o2": 0, "vp": 0, "tile": "ocean"},
    {"id": "p04", "name": "生态林区", "cost": 13, "temp": 0, "oceans": 0, "o2": 1, "vp": 1, "tile": "greenery"},
    {"id": "p05", "name": "苔原育林", "cost": 12, "temp": 0, "oceans": 0, "o2": 1, "vp": 1, "tile": "greenery"},
    {"id": "p06", "name": "火星穹顶城", "cost": 15, "temp": 0, "oceans": 0, "o2": 0, "vp": 1, "tile": "city"},
    {"id": "p07", "name": "地下热泵", "cost": 9, "temp": 1, "oceans": 0, "o2": 0, "vp": 0, "tile": None},
    {"id": "p08", "name": "核能裂变堆", "cost": 11, "temp": 2, "oceans": 0, "o2": 0, "vp": 0, "tile": None},
    {"id": "p09", "name": "轨道反光镜", "cost": 10, "temp": 1, "oceans": 0, "o2": 0, "vp": 1, "tile": None},
    {"id": "p10", "name": "蓝藻投放", "cost": 8, "temp": 0, "oceans": 0, "o2": 1, "vp": 0, "tile": None},
    {"id": "p11", "name": "深海钻探", "cost": 10, "temp": 0, "oceans": 1, "o2": 0, "vp": 0, "tile": "ocean"},
    {"id": "p12", "name": "温室气体工厂", "cost": 12, "temp": 2, "oceans": 0, "o2": 0, "vp": 0, "tile": None},
    {"id": "p13", "name": "首都特区", "cost": 18, "temp": 0, "oceans": 0, "o2": 0, "vp": 2, "tile": "city"},
    {"id": "p14", "name": "红杉生态园", "cost": 14, "temp": 0, "oceans": 0, "o2": 1, "vp": 2, "tile": "greenery"},
    {"id": "p15", "name": "地下含水层", "cost": 11, "temp": 0, "oceans": 1, "o2": 0, "vp": 1, "tile": "ocean"},
    {"id": "p16", "name": "轨道电梯", "cost": 13, "temp": 0, "oceans": 0, "o2": 0, "vp": 2, "mc_prod": 3, "tile": None},
    {"id": "p17", "name": "火山发电站", "cost": 10, "temp": 1, "oceans": 0, "o2": 0, "vp": 1, "mc_prod": 2, "tile": None},
    {"id": "p18", "name": "火星大学", "cost": 9, "temp": 0, "oceans": 0, "o2": 0, "vp": 2, "mc_prod": 1, "tile": None},
    {"id": "p19", "name": "人工降雨", "cost": 12, "temp": 0, "oceans": 1, "o2": 1, "vp": 0, "tile": "ocean"},
    {"id": "p20", "name": "氮气冰导入", "cost": 15, "temp": 1, "oceans": 0, "o2": 1, "vp": 2, "tile": None},
    {"id": "p21", "name": "峡谷新镇", "cost": 14, "temp": 0, "oceans": 0, "o2": 0, "vp": 1, "tile": "city"},
    {"id": "p22", "name": "耐寒针叶林", "cost": 11, "temp": 0, "oceans": 0, "o2": 1, "vp": 1, "tile": "greenery"},
    {"id": "p23", "name": "太阳能矩阵", "cost": 8, "temp": 0, "oceans": 0, "o2": 0, "vp": 1, "mc_prod": 3, "tile": None},
    {"id": "p24", "name": "火星纪念碑", "cost": 16, "temp": 0, "oceans": 0, "o2": 0, "vp": 4, "tile": None},
]
assert len(MARS_PROJECTS) == 24


def build_19_mars_hexes() -> list[tuple[int, int]]:
    cells = [(q, r) for q in range(-2, 3) for r in range(-2, 3) if abs(-q - r) <= 2]
    assert len(cells) == 19
    return sorted(cells)


MARS_HEXES = build_19_mars_hexes()
OCEAN_SPOTS = {(0, 0), (1, 0), (0, -1), (-1, 1), (1, -1), (-2, 1), (2, -1), (0, 2), (-1, -1)}


def hex_key(c: tuple[int, int]) -> str:
    return f"{c[0]},{c[1]}"


class MarsGame(BaseGame):
    meta = GameMeta(
        key="mars",
        name="重塑火星",
        en_name="Terraforming Mars",
        category="策略",
        min_players=2,
        max_players=4,
        default_players=3,
        description="19格六边形火星地图、4大星际公司、温/氧/海三大全局竞赛、24张项目卡与显式选格建林/建城",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        corps = self.rng.sample(MARS_CORPS, n)
        deck = [dict(c) for c in MARS_PROJECTS]
        self.rng.shuffle(deck)

        temp = -30  # -30 -> +8 (19 steps)
        oxygen = 0  # 0 -> 14
        oceans = 0  # 0 -> 9
        tiles: dict[tuple[int, int], dict[str, str]] = {}  # coord -> {"type": ocean|greenery|city, "owner": name}

        players: dict[str, dict[str, Any]] = {}
        for i, s in enumerate(self.seats):
            c = corps[i]
            players[s.info.name] = {
                "corp": c["name"],
                "tr": 20,
                "mc": c["mc"],
                "mc_prod": 4,
                "vp": 0,
                "hand": [deck.pop() for _ in range(3)],
            }

        def adjacent_stats(coord: tuple[int, int]) -> tuple[int, int]:
            q, r = coord
            adj_oceans = 0
            adj_greens = 0
            for dq, dr in HEX_DIRS:
                t = tiles.get((q + dq, r + dr))
                if not t:
                    continue
                if t["type"] == "ocean":
                    adj_oceans += 1
                elif t["type"] == "greenery":
                    adj_greens += 1
            return adj_oceans, adj_greens

        def top_hex_candidates(tile_kind: str) -> list[tuple[tuple[int, int], int, int, float]]:
            land_spots = [c for c in MARS_HEXES if c not in tiles and c not in OCEAN_SPOTS]
            if not land_spots:
                land_spots = [c for c in MARS_HEXES if c not in tiles]
            scored: list[tuple[tuple[int, int], int, int, float]] = []
            for c in land_spots:
                ao, ag = adjacent_stats(c)
                if tile_kind == "city":
                    val = ag * 6.0 + ao * 2.5
                else:
                    val = ao * 3.0 + ag * 1.5
                scored.append((c, ao, ag, val))
            scored.sort(key=lambda x: (-x[3], x[0]))
            return scored[:2]

        def compute_vp(nm: str) -> int:
            p = players[nm]
            total = p["tr"] + p["vp"]
            for coord, t in tiles.items():
                if t["owner"] == nm and t["type"] == "greenery":
                    total += 1
                elif t["owner"] == nm and t["type"] == "city":
                    _, ag = adjacent_stats(coord)
                    total += ag
            return total

        def snap(gen: int, current_name: str, status: str) -> dict[str, Any]:
            return {
                "gen": gen,
                "temp": temp,
                "oxygen": oxygen,
                "oceans": oceans,
                "hexes": [[q, r] for q, r in MARS_HEXES],
                "ocean_spots": [hex_key(c) for c in OCEAN_SPOTS],
                "tiles": {hex_key(c): dict(t) for c, t in tiles.items()},
                "current_player": current_name,
                "players": {
                    nm: {
                        "corp": p["corp"],
                        "tr": p["tr"],
                        "mc": p["mc"],
                        "vp": compute_vp(nm),
                        "hand_count": len(p["hand"]),
                    }
                    for nm, p in players.items()
                },
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"重塑火星 Terraforming Mars（{n}人 / 19格火星地图）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, self.seats[0].info.name, "第 1 世代：温度 -30°C / 氧气 0% / 海洋 0/9"),
            },
        )

        max_gens = int(self.options.get("gens", 5))
        for gen in range(1, max_gens + 1):
            if temp >= 8 and oxygen >= 14 and oceans >= 9:
                break
            for seat in self.seats:
                nm = seat.info.name
                p = players[nm]
                for _ in range(2):  # 2 actions per generation
                    legal: list[dict[str, Any]] = []
                    # Project cards in hand
                    for idx_c, card in enumerate(p["hand"]):
                        if p["mc"] < card["cost"]:
                            continue
                        if card["tile"] in ("greenery", "city"):
                            cands = top_hex_candidates(card["tile"])
                            for coord, ao, ag, sc in cands:
                                ck = hex_key(coord)
                                legal.append(
                                    {
                                        "action": "project",
                                        "index": idx_c,
                                        "coord": ck,
                                        "_score": 25.0 + sc + card["vp"] * 4,
                                        "_label": f"项目[{card['name']}](${card['cost']}) @ ({ck}) [海返+{ao * 2}MC/邻林{ag}]",
                                    }
                                )
                        else:
                            legal.append(
                                {
                                    "action": "project",
                                    "index": idx_c,
                                    "_score": 22.0 + card["vp"] * 4 + card["temp"] * 4 + card["o2"] * 4 + card["oceans"] * 5,
                                    "_label": f"项目[{card['name']}](${card['cost']})",
                                }
                            )
                    # Standard projects: Greenery (18MC) & City (20MC) with explicit top-2 hex coordinates!
                    if p["mc"] >= 18:
                        for coord, ao, ag, sc in top_hex_candidates("greenery"):
                            ck = hex_key(coord)
                            legal.append(
                                {
                                    "action": "std_greenery",
                                    "coord": ck,
                                    "_score": 19.0 + sc,
                                    "_label": f"标准造林($18) @ ({ck}) [海返+{ao * 2}MC/邻林{ag}]",
                                }
                            )
                    if p["mc"] >= 20:
                        for coord, ao, ag, sc in top_hex_candidates("city"):
                            ck = hex_key(coord)
                            legal.append(
                                {
                                    "action": "std_city",
                                    "coord": ck,
                                    "_score": 20.0 + sc,
                                    "_label": f"标准建城($20) @ ({ck}) [海返+{ao * 2}MC/邻林{ag}]",
                                }
                            )
                    if p["mc"] >= 14 and temp < 8:
                        legal.append({"action": "std_asteroid", "_score": 16.0, "_label": "标准小行星($14, 温度+2°C, TR+1)"})
                    if p["mc"] >= 15 and oceans < 9:
                        legal.append({"action": "std_ocean", "_score": 17.0, "_label": "标准海洋($15, 海洋+1, TR+1)"})
                    legal.append({"action": "pass", "_score": 1.0, "_label": "结束本世代行动"})

                    fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                    prompt = (
                        f"重塑火星 第{gen}世代，你是 {nm}（{p['corp']} | MC:${p['mc']} | TR:{p['tr']} | VP:{compute_vp(nm)}）。\n"
                        f"火星状态：温度 {temp}°C / 氧气 {oxygen}% / 海洋 {oceans}/9\n"
                        f"可选行动：\n" + "\n".join(f"- {a['_label']}" for a in legal[:10])
                    )

                    def validate_mars(a: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                        clean = {k: v for k, v in a.items() if not k.startswith("_")}
                        for item in leg:
                            if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                                return True, ""
                        return False, "请选合法行动及六边形坐标"

                    resp = await self.ask(
                        seat,
                        round_no=gen,
                        phase="action",
                        prompt=prompt,
                        schema_hint='{"action": "std_greenery", "coord": "0,1"} 或 {"action": "pass"}',
                        fallback_action=fb,
                        validator=validate_mars,
                        legal_actions=legal,
                    )
                    act = resp.action["action"]
                    if act == "pass":
                        break

                    def place_tile(kind: str, coord_str: str | None) -> str:
                        nonlocal oceans, oxygen
                        if kind == "ocean":
                            spot = next((c for c in OCEAN_SPOTS if c not in tiles), None) or next((c for c in MARS_HEXES if c not in tiles), None)
                            if spot and oceans < 9:
                                tiles[spot] = {"type": "ocean", "owner": nm}
                                oceans += 1
                                p["tr"] += 1
                                return f"在 ({hex_key(spot)}) 铺设海洋"
                            return ""
                        if not coord_str:
                            return ""
                        q, r = (int(x) for x in coord_str.split(","))
                        coord = (q, r)
                        if coord not in tiles:
                            ao, ag = adjacent_stats(coord)
                            tiles[coord] = {"type": kind, "owner": nm}
                            rebate = ao * 2
                            p["mc"] += rebate
                            if kind == "greenery" and oxygen < 14:
                                oxygen += 1
                                p["tr"] += 1
                            return f"在 ({coord_str}) 建{'森林' if kind == 'greenery' else '城市'}（邻海返利+{rebate}MC, 邻林{ag}）"
                        return ""

                    if act == "project":
                        card = p["hand"].pop(int(resp.action["index"]))
                        p["mc"] -= card["cost"]
                        p["vp"] += card["vp"]
                        p["mc_prod"] += card.get("mc_prod", 0)
                        for _ in range(card["temp"]):
                            if temp < 8:
                                temp += 2
                                p["tr"] += 1
                        for _ in range(card["o2"]):
                            if oxygen < 14 and card["tile"] != "greenery":
                                oxygen += 1
                                p["tr"] += 1
                        note = place_tile(card["tile"], resp.action.get("coord")) if card["tile"] else ""
                        msg = f"🚀 {nm} 实施项目【{card['name']}】{note}"
                    elif act == "std_greenery":
                        p["mc"] -= 18
                        note = place_tile("greenery", resp.action["coord"])
                        msg = f"🌲 {nm} {note}"
                    elif act == "std_city":
                        p["mc"] -= 20
                        note = place_tile("city", resp.action["coord"])
                        msg = f"🏙️ {nm} {note}"
                    elif act == "std_asteroid":
                        p["mc"] -= 14
                        if temp < 8:
                            temp += 2
                            p["tr"] += 1
                        msg = f"☄️ {nm} 引导小行星升温至 {temp}°C"
                    else:
                        p["mc"] -= 15
                        note = place_tile("ocean", None)
                        msg = f"🌊 {nm} {note}"

                    await self.emit("action", {"message": msg, "state": snap(gen, nm, msg)}, actor=nm, thought=resp.thought)

            # Production phase
            for nm, p in players.items():
                p["mc"] += p["tr"] + p["mc_prod"]
                if deck and len(p["hand"]) < 5:
                    p["hand"].append(deck.pop())
            await self.emit("round_end", {"message": f"第 {gen} 世代生产结算完成（温 {temp}°C / 氧 {oxygen}% / 海 {oceans}/9）", "state": snap(gen, "", f"第 {gen} 世代完成")})

        scores = {nm: float(compute_vp(nm)) for nm in players}
        best = max(scores.values())
        winners = [nm for nm, sc in scores.items() if sc == best]
        summary = f"重塑火星结束！总冠军：{'/'.join(winners)}（{best:.0f} VP；最终环境：温 {temp}°C / 氧 {oxygen}% / 海 {oceans}/9）。"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(max_gens, "", summary)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"temp": temp, "oxygen": oxygen, "oceans": oceans, "tiles": len(tiles)})
