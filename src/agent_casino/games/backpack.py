"""Backpack Battles (背包乱斗) deterministic auto-battler (2-4 players).

Features:
- 5x4 (20-cell) grid backpack with multi-cell footprints (1x1, 1x2, 2x1)
- Star-slot adjacency synergies (磨刀石+武器伤, 蓝宝石加速冷却, 红宝石暴击, 毒蘑菇武器附毒, 草药/香蕉联动)
- Automatic adjacent Crafting Recipes (木剑+磨刀石=英雄长剑, 短弓+毒蘑菇=剧毒短弓, 木盾+磨刀石=尖刺重盾, 木剑+红宝石=烈焰魔剑, 草药+药水=强效圣水)
- Explicit grid coordinate placement (top-2 highest synergy/craft slots surfaced in action menu)
- Deterministic 0.5s-tick timeline auto-combat with Stamina, Block, Poison, Regen, Thorns, Crit, and Fatigue
"""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

GRID_COLS = 5
GRID_ROWS = 4

BP_ITEMS: dict[str, dict[str, Any]] = {
    "wood_sword": {"id": "wood_sword", "name": "木剑", "icon": "🗡️", "kind": "weapon", "cost": 3, "w": 1, "h": 2, "dmg": 6, "cd": 2.0, "stam": 1.0, "desc": "伤6 CD2s 耐1"},
    "dagger": {"id": "dagger", "name": "迅捷匕首", "icon": "🔪", "kind": "weapon", "cost": 3, "w": 1, "h": 1, "dmg": 4, "cd": 1.5, "stam": 0.0, "desc": "伤4 CD1.5s 0耐"},
    "short_bow": {"id": "short_bow", "name": "短弓", "icon": "🏹", "kind": "weapon", "cost": 4, "w": 2, "h": 1, "dmg": 7, "cd": 2.0, "stam": 1.0, "desc": "伤7 CD2s 耐1"},
    "vamp_axe": {"id": "vamp_axe", "name": "吸血战斧", "icon": "🪓", "kind": "weapon", "cost": 6, "w": 1, "h": 2, "dmg": 10, "cd": 2.5, "stam": 1.5, "lifesteal": 3, "desc": "伤10 吸血3 CD2.5s"},
    "fire_staff": {"id": "fire_staff", "name": "火焰法杖", "icon": "🔥", "kind": "weapon", "cost": 6, "w": 1, "h": 2, "dmg": 11, "cd": 2.5, "stam": 1.2, "burn": 2, "desc": "伤11 灼烧+2"},
    "wood_shield": {"id": "wood_shield", "name": "橡木盾", "icon": "🛡️", "kind": "armor", "cost": 4, "w": 2, "h": 1, "block": 7, "cd": 2.5, "desc": "护甲+7 CD2.5s"},
    "whetstone": {"id": "whetstone", "name": "磨刀石", "icon": "🪨", "kind": "star", "cost": 3, "w": 1, "h": 1, "star_dmg": 3, "desc": "★相邻武器伤+3"},
    "ruby": {"id": "ruby", "name": "红宝石", "icon": "♦️", "kind": "star", "cost": 4, "w": 1, "h": 1, "star_crit": 0.25, "desc": "★相邻武器暴击+25%"},
    "sapphire": {"id": "sapphire", "name": "蓝宝石", "icon": "💠", "kind": "star", "cost": 4, "w": 1, "h": 1, "star_haste": 0.20, "desc": "★相邻装备提速20%"},
    "herb": {"id": "herb", "name": "回复草药", "icon": "🌿", "kind": "food", "cost": 3, "w": 1, "h": 1, "regen": 2, "cd": 3.0, "desc": "回复+2 ★相邻食物加速"},
    "banana": {"id": "banana", "name": "耐力香蕉", "icon": "🍌", "kind": "food", "cost": 3, "w": 1, "h": 1, "heal": 3, "stam_gain": 1.2, "cd": 3.0, "desc": "回3血+1.2耐 ★相邻食物加速"},
    "poison_shroom": {"id": "poison_shroom", "name": "剧毒蘑菇", "icon": "🍄", "kind": "poison", "cost": 4, "w": 1, "h": 1, "poison": 2, "star_poison": 1, "cd": 3.0, "desc": "挂2毒 ★相邻武器附+1毒"},
    "hp_potion": {"id": "hp_potion", "name": "生命药水", "icon": "🧪", "kind": "potion", "cost": 4, "w": 1, "h": 1, "burst_heal": 14, "desc": "血量<55%瞬回14血"},
    # Crafted Tier-2 Items
    "hero_sword": {"id": "hero_sword", "name": "英雄长剑", "icon": "⚔️", "kind": "weapon", "cost": 8, "w": 1, "h": 2, "dmg": 12, "cd": 1.8, "stam": 1.0, "star_dmg": 2, "crafted": True, "desc": "【合成】伤12 CD1.8s ★相邻武器+2"},
    "venom_bow": {"id": "venom_bow", "name": "剧毒短弓", "icon": "🏹", "kind": "weapon", "cost": 9, "w": 2, "h": 1, "dmg": 10, "cd": 1.8, "stam": 1.0, "on_hit_poison": 2, "crafted": True, "desc": "【合成】伤10 命中+2毒 CD1.8s"},
    "spiked_shield": {"id": "spiked_shield", "name": "尖刺重盾", "icon": "🛡️", "kind": "armor", "cost": 8, "w": 2, "h": 1, "block": 11, "thorns": 3, "cd": 2.2, "crafted": True, "desc": "【合成】护甲+11 反伤尖刺+3"},
    "flame_blade": {"id": "flame_blade", "name": "烈焰魔剑", "icon": "🔥", "kind": "weapon", "cost": 9, "w": 1, "h": 2, "dmg": 14, "cd": 1.9, "stam": 1.1, "burn": 3, "crafted": True, "desc": "【合成】伤14 灼烧+3"},
    "holy_elixir": {"id": "holy_elixir", "name": "强效圣水", "icon": "✨", "kind": "potion", "cost": 8, "w": 1, "h": 1, "burst_heal": 22, "regen": 3, "cd": 3.0, "crafted": True, "desc": "【合成】残血瞬回22+回复+3"},
}

SHOP_ITEM_IDS: list[str] = [k for k, v in BP_ITEMS.items() if not v.get("crafted")]

CRAFT_RECIPES: list[tuple[str, str, str]] = [
    ("wood_sword", "whetstone", "hero_sword"),
    ("short_bow", "poison_shroom", "venom_bow"),
    ("wood_shield", "whetstone", "spiked_shield"),
    ("wood_sword", "ruby", "flame_blade"),
    ("herb", "hp_potion", "holy_elixir"),
]


def item_cells(x: int, y: int, w: int, h: int) -> set[tuple[int, int]]:
    return {(x + dx, y + dy) for dx in range(w) for dy in range(h)}


def cells_adjacent(c1: set[tuple[int, int]], c2: set[tuple[int, int]]) -> bool:
    for x1, y1 in c1:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x1 + dx, y1 + dy) in c2:
                return True
    return False


def valid_placements(bag: list[dict[str, Any]], item_id: str) -> list[tuple[int, int]]:
    meta = BP_ITEMS[item_id]
    w, h = meta["w"], meta["h"]
    occupied: set[tuple[int, int]] = set()
    for it in bag:
        occupied |= item_cells(it["x"], it["y"], it["w"], it["h"])
    out: list[tuple[int, int]] = []
    for y in range(GRID_ROWS - h + 1):
        for x in range(GRID_COLS - w + 1):
            c = item_cells(x, y, w, h)
            if not (c & occupied):
                out.append((x, y))
    return out


def score_placement(bag: list[dict[str, Any]], item_id: str, x: int, y: int) -> tuple[float, int, str | None]:
    """Return (heuristic_score, star_links_count, craft_result_id_or_None)."""
    meta = BP_ITEMS[item_id]
    new_c = item_cells(x, y, meta["w"], meta["h"])
    stars = 0
    craft_res: str | None = None
    for other in bag:
        oc = item_cells(other["x"], other["y"], other["w"], other["h"])
        if not cells_adjacent(new_c, oc):
            continue
        om = BP_ITEMS[other["id"]]
        # Check craft recipe
        for a, b, out_id in CRAFT_RECIPES:
            if {item_id, other["id"]} == {a, b}:
                craft_res = out_id
        # Check star adjacency
        if meta["kind"] == "weapon" and (om.get("star_dmg") or om.get("star_crit") or om.get("star_haste") or om.get("star_poison")):
            stars += 1
        elif om["kind"] == "weapon" and (meta.get("star_dmg") or meta.get("star_crit") or meta.get("star_haste") or meta.get("star_poison")):
            stars += 1
        elif meta.get("star_haste") or om.get("star_haste"):
            stars += 1
        elif meta["kind"] == "food" and om["kind"] == "food":
            stars += 1
    score = (20.0 if craft_res else 0.0) + stars * 6.0 + (2.0 if 1 <= x <= 3 else 0.0)
    return score, stars, craft_res


def apply_adjacent_crafts(bag: list[dict[str, Any]]) -> list[str]:
    """Automatically forge adjacent crafting recipe pairs in the backpack."""
    logs: list[str] = []
    changed = True
    while changed:
        changed = False
        for i in range(len(bag)):
            for j in range(i + 1, len(bag)):
                a, b = bag[i], bag[j]
                ca = item_cells(a["x"], a["y"], a["w"], a["h"])
                cb = item_cells(b["x"], b["y"], b["w"], b["h"])
                if not cells_adjacent(ca, cb):
                    continue
                for r1, r2, out_id in CRAFT_RECIPES:
                    if {a["id"], b["id"]} == {r1, r2}:
                        # Keep anchor position of larger (first) ingredient
                        anchor = a if a["id"] == r1 else b
                        out_meta = BP_ITEMS[out_id]
                        bag.pop(j)
                        bag.pop(i)
                        bag.append(
                            {
                                "id": out_id,
                                "name": out_meta["name"],
                                "icon": out_meta["icon"],
                                "x": anchor["x"],
                                "y": anchor["y"],
                                "w": out_meta["w"],
                                "h": out_meta["h"],
                            }
                        )
                        logs.append(f"⚒️ 相邻合成【{BP_ITEMS[r1]['name']} + {BP_ITEMS[r2]['name']} → {out_meta['icon']}{out_meta['name']}】！")
                        changed = True
                        break
                if changed:
                    break
            if changed:
                break
    return logs


def evaluate_bag_synergies(bag: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute effective runtime stats (dmg/cd/crit/poison) for each placed item based on adjacent ★ slots."""
    runtime: list[dict[str, Any]] = []
    cell_list = [item_cells(it["x"], it["y"], it["w"], it["h"]) for it in bag]
    for idx, it in enumerate(bag):
        meta = BP_ITEMS[it["id"]]
        dmg = int(meta.get("dmg", 0))
        cd = float(meta.get("cd", 0.0))
        crit = 0.05
        on_hit_poison = int(meta.get("on_hit_poison", 0))
        haste = 0.0
        stars_hit = 0
        for jdx, other in enumerate(bag):
            if idx == jdx or not cells_adjacent(cell_list[idx], cell_list[jdx]):
                continue
            om = BP_ITEMS[other["id"]]
            if meta["kind"] == "weapon":
                if om.get("star_dmg"):
                    dmg += int(om["star_dmg"])
                    stars_hit += 1
                if om.get("star_crit"):
                    crit += float(om["star_crit"])
                    stars_hit += 1
                if om.get("star_poison"):
                    on_hit_poison += int(om["star_poison"])
                    stars_hit += 1
            if om.get("star_haste"):
                haste += float(om["star_haste"])
                stars_hit += 1
            if meta["kind"] == "food" and om["kind"] == "food":
                haste += 0.15
                stars_hit += 1
        eff_cd = round(max(0.6, cd / (1.0 + haste)), 2) if cd > 0 else 0.0
        runtime.append(
            {
                "id": it["id"],
                "name": meta["name"],
                "icon": meta["icon"],
                "kind": meta["kind"],
                "dmg": dmg,
                "cd": eff_cd,
                "stam": float(meta.get("stam", 0.0)),
                "crit": min(0.85, crit),
                "lifesteal": int(meta.get("lifesteal", 0)),
                "burn": int(meta.get("burn", 0)),
                "block": int(meta.get("block", 0)),
                "thorns": int(meta.get("thorns", 0)),
                "regen": int(meta.get("regen", 0)),
                "heal": int(meta.get("heal", 0)),
                "stam_gain": float(meta.get("stam_gain", 0.0)),
                "poison": int(meta.get("poison", 0)),
                "on_hit_poison": on_hit_poison,
                "burst_heal": int(meta.get("burst_heal", 0)),
                "stars_hit": stars_hit,
                "next_t": eff_cd if eff_cd > 0 else 999.0,
                "potion_used": False,
            }
        )
    return runtime


def simulate_backpack_duel(
    bag_a: list[dict[str, Any]],
    bag_b: list[dict[str, Any]],
    rng: Any,
    max_hp: int = 50,
) -> dict[str, Any]:
    """Deterministic 0.5s timeline auto-combat between two backpacks."""
    st = {
        "A": {"hp": max_hp, "max_hp": max_hp, "block": 0, "stam": 5.0, "poison": 0, "regen": 0, "thorns": 0, "items": evaluate_bag_synergies(bag_a), "dmg_dealt": 0},
        "B": {"hp": max_hp, "max_hp": max_hp, "block": 0, "stam": 5.0, "poison": 0, "regen": 0, "thorns": 0, "items": evaluate_bag_synergies(bag_b), "dmg_dealt": 0},
    }

    def deal_dmg(atk_side: str, def_side: str, amount: int) -> None:
        if amount <= 0:
            return
        d = st[def_side]
        absorbed = min(d["block"], amount)
        d["block"] -= absorbed
        rem = amount - absorbed
        d["hp"] -= rem
        st[atk_side]["dmg_dealt"] += amount

    for tick in range(1, 51):  # 0.5s .. 25.0s
        t = tick * 0.5
        for side, opp in (("A", "B"), ("B", "A")):
            me = st[side]
            me["stam"] = min(6.0, me["stam"] + 0.5)  # +1.0 stamina/sec
            # Potion trigger when HP < 55%
            for it in me["items"]:
                if it["burst_heal"] > 0 and not it["potion_used"] and me["hp"] < me["max_hp"] * 0.55:
                    it["potion_used"] = True
                    me["hp"] = min(me["max_hp"], me["hp"] + it["burst_heal"])
                    if it["id"] == "holy_elixir":
                        me["poison"] = max(0, me["poison"] - 3)
                if it["cd"] > 0 and t + 1e-6 >= it["next_t"]:
                    it["next_t"] += it["cd"]
                    if it["kind"] == "weapon":
                        if me["stam"] >= it["stam"]:
                            me["stam"] -= it["stam"]
                            raw = it["dmg"]
                            if rng.random() < it["crit"]:
                                raw = int(raw * 1.6)
                            deal_dmg(side, opp, raw)
                            if it["lifesteal"]:
                                me["hp"] = min(me["max_hp"], me["hp"] + it["lifesteal"])
                            if it["burn"]:
                                deal_dmg(side, opp, it["burn"])
                            if it["on_hit_poison"]:
                                st[opp]["poison"] += it["on_hit_poison"]
                            if st[opp]["thorns"] > 0:
                                deal_dmg(opp, side, st[opp]["thorns"])
                    else:
                        if it["block"]:
                            me["block"] += it["block"]
                        if it["thorns"]:
                            me["thorns"] += it["thorns"]
                        if it["regen"]:
                            me["regen"] += it["regen"]
                        if it["heal"]:
                            me["hp"] = min(me["max_hp"], me["hp"] + it["heal"])
                        if it["stam_gain"]:
                            me["stam"] = min(6.0, me["stam"] + it["stam_gain"])
                        if it["poison"]:
                            st[opp]["poison"] += it["poison"]
        # Every 2.0s apply Poison / Regen + Fatigue after 16s
        if tick % 4 == 0:
            for side, opp in (("A", "B"), ("B", "A")):
                me = st[side]
                if me["regen"] > 0:
                    me["hp"] = min(me["max_hp"], me["hp"] + me["regen"])
                if me["poison"] > 0:
                    me["hp"] -= me["poison"]
                    st[opp]["dmg_dealt"] += me["poison"]
                if t >= 16.0:
                    fatigue = int((t - 14.0) * 1.5)
                    me["hp"] -= fatigue

        if st["A"]["hp"] <= 0 or st["B"]["hp"] <= 0:
            break

    ha, hb = max(0, st["A"]["hp"]), max(0, st["B"]["hp"])
    winner = "A" if ha > hb else ("B" if hb > ha else ("A" if st["A"]["dmg_dealt"] >= st["B"]["dmg_dealt"] else "B"))
    return {
        "winner": winner,
        "hp_a": ha,
        "hp_b": hb,
        "dmg_a": st["A"]["dmg_dealt"],
        "dmg_b": st["B"]["dmg_dealt"],
        "stars_a": sum(i["stars_hit"] for i in st["A"]["items"]),
        "stars_b": sum(i["stars_hit"] for i in st["B"]["items"]),
    }


class BackpackBattlesGame(BaseGame):
    meta = GameMeta(
        key="backpack",
        name="背包乱斗",
        en_name="Backpack Battles",
        category="自走棋",
        min_players=2,
        max_players=4,
        default_players=2,
        description="5×4网格背包整理 + 相邻星位联动与合成配方 + 耐力/护甲/中毒时间轴自动决斗",
    )

    async def play(self) -> GameResult:
        max_rounds = int(self.options.get("rounds") or 5)
        players: dict[str, dict[str, Any]] = {}
        for s in self.seats:
            starter_meta = BP_ITEMS["wood_sword"]
            players[s.info.name] = {
                "name": s.info.name,
                "gold": 9,
                "wins": 0,
                "total_dmg": 0,
                "crafts": 0,
                "bag": [
                    {"id": "wood_sword", "name": starter_meta["name"], "icon": starter_meta["icon"], "x": 1, "y": 1, "w": 1, "h": 2}
                ],
                "shop": [],
            }
        seat_by_name = {s.info.name: s for s in self.seats}
        last_duels: list[str] = []

        def roll_shop() -> list[str]:
            return [self.rng.choice(SHOP_ITEM_IDS) for _ in range(4)]

        def snap(rnd: int, phase: str, cur: str | None, status: str) -> dict[str, Any]:
            p_views = []
            for s in self.seats:
                p = players[s.info.name]
                rt = evaluate_bag_synergies(p["bag"])
                p_views.append(
                    {
                        "name": p["name"],
                        "gold": p["gold"],
                        "wins": p["wins"],
                        "total_dmg": p["total_dmg"],
                        "crafts": p["crafts"],
                        "stars": sum(i["stars_hit"] for i in rt),
                        "cols": GRID_COLS,
                        "rows": GRID_ROWS,
                        "bag": [
                            {
                                "id": it["id"],
                                "name": it["name"],
                                "icon": it["icon"],
                                "x": it["x"],
                                "y": it["y"],
                                "w": it["w"],
                                "h": it["h"],
                                "kind": BP_ITEMS[it["id"]]["kind"],
                                "crafted": bool(BP_ITEMS[it["id"]].get("crafted")),
                                "stars": rt[idx]["stars_hit"],
                            }
                            for idx, it in enumerate(p["bag"])
                        ],
                    }
                )
            return {
                "round": rnd,
                "max_rounds": max_rounds,
                "phase": phase,
                "current_player": cur,
                "players": p_views,
                "duels": last_duels[-6:],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"背包乱斗 Backpack Battles（{len(self.seats)}人 / 5×4网格 / 星位联动与合成 / {max_rounds}轮）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, "init", None, "背包已就绪！购买并摆放装备触发相邻★星位与合成！"),
            },
        )

        for rnd in range(1, max_rounds + 1):
            for s in self.seats:
                nm = s.info.name
                p = players[nm]
                if rnd > 1:
                    p["gold"] += 8 + rnd
                p["shop"] = roll_shop()

                for _step in range(3):
                    legal: list[dict[str, Any]] = []
                    for s_idx, iid in enumerate(p["shop"]):
                        meta = BP_ITEMS[iid]
                        if p["gold"] < meta["cost"]:
                            continue
                        coords = valid_placements(p["bag"], iid)
                        if not coords:
                            continue
                        ranked_xy = sorted(
                            ((score_placement(p["bag"], iid, x, y), x, y) for x, y in coords),
                            key=lambda t: t[0][0],
                            reverse=True,
                        )
                        for (sc, stars, cr), x, y in ranked_xy[:2]:
                            tag = f" ⚒️合成{BP_ITEMS[cr]['name']}!" if cr else (f" ★{stars}联动" if stars else "")
                            legal.append(
                                {
                                    "action": "buy",
                                    "index": s_idx,
                                    "x": x,
                                    "y": y,
                                    "_score": 10.0 + sc + meta["cost"],
                                    "_label": f"买 {meta['icon']}{meta['name']}({meta['cost']}金 {meta['w']}×{meta['h']}) 放({x},{y}){tag}",
                                }
                            )
                    if p["gold"] >= 2:
                        legal.append({"action": "reroll", "_score": 4.0, "_label": "刷新商店(2金)"})
                    if len(p["bag"]) >= 5:
                        weak_i = min(range(len(p["bag"])), key=lambda idx: BP_ITEMS[p["bag"][idx]["id"]]["cost"])
                        wi = p["bag"][weak_i]
                        refund = max(1, BP_ITEMS[wi["id"]]["cost"] // 2)
                        legal.append(
                            {
                                "action": "sell",
                                "bag_index": weak_i,
                                "_score": 2.0,
                                "_label": f"出售 {wi['name']}(+{refund}金 腾格)",
                            }
                        )
                    legal.append({"action": "ready", "_score": 3.0 if p["gold"] < 3 else 0.5, "_label": "整理完毕开战 (Ready)"})

                    legal.sort(key=lambda a: a["_score"], reverse=True)
                    legal_show = legal[:10]
                    if not any(a["action"] == "ready" for a in legal_show):
                        legal_show.append({"action": "ready", "_score": 0.5, "_label": "整理完毕开战 (Ready)"})

                    fb = {k: v for k, v in legal_show[0].items() if not k.startswith("_")}
                    bag_s = ", ".join(f"{it['icon']}{it['name']}@({it['x']},{it['y']})" for it in p["bag"])
                    prompt = (
                        f"背包乱斗第 {rnd}/{max_rounds} 轮备战，你是 {nm}（金币 {p['gold']}，胜场 {p['wins']}，背包 5×4）。\n"
                        f"当前背包：{bag_s}\n"
                        f"可选操作（含星位联动与合成提示）：\n" + "\n".join(f"- {a['_label']}" for a in legal_show)
                    )

                    def val_bp(act: dict[str, Any], leg: list[dict[str, Any]] = legal_show) -> tuple[bool, str]:
                        clean = {k: v for k, v in act.items() if not k.startswith("_")}
                        for item in leg:
                            if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                                return True, ""
                        return False, "请从当前合法背包摆放动作中选择"

                    resp = await self.ask(
                        s,
                        phase="pack",
                        prompt=prompt,
                        schema_hint='{"action": "buy", "index": 0, "x": 2, "y": 1}',
                        validator=val_bp,
                        fallback_action=fb,
                        legal_actions=legal_show,
                        round_no=rnd,
                    )
                    act, thought = resp.action, resp.thought
                    kind = act["action"]
                    if kind == "ready":
                        break
                    if kind == "buy":
                        iid = p["shop"].pop(act["index"])
                        meta = BP_ITEMS[iid]
                        p["gold"] -= meta["cost"]
                        p["bag"].append(
                            {
                                "id": iid,
                                "name": meta["name"],
                                "icon": meta["icon"],
                                "x": act["x"],
                                "y": act["y"],
                                "w": meta["w"],
                                "h": meta["h"],
                            }
                        )
                        craft_logs = apply_adjacent_crafts(p["bag"])
                        p["crafts"] += len(craft_logs)
                        msg = f"🎒 {nm} 购入 {meta['icon']}{meta['name']} 置于({act['x']},{act['y']})" + (" " + " ".join(craft_logs) if craft_logs else "")
                        await self.emit("action", {"message": msg, "state": snap(rnd, "pack", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "reroll":
                        p["gold"] -= 2
                        p["shop"] = roll_shop()
                        msg = f"🔄 {nm} 刷新背包商店"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "pack", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "sell":
                        sold = p["bag"].pop(act["bag_index"])
                        refund = max(1, BP_ITEMS[sold["id"]]["cost"] // 2)
                        p["gold"] += refund
                        msg = f"💰 {nm} 出售 {sold['name']} (+{refund}金)"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "pack", nm, msg)}, actor=nm, thought=thought)

            # Duel Phase (pair all players round-robin)
            names = [s.info.name for s in self.seats]
            if len(names) == 2:
                pairs = [(names[0], names[1])]
            else:
                shifted = names[rnd % len(names) :] + names[: rnd % len(names)]
                pairs = [(shifted[i], shifted[i + 1]) for i in range(0, len(shifted) - 1, 2)]
                if len(shifted) % 2 == 1:
                    pairs.append((shifted[-1], shifted[0]))

            duel_logs: list[str] = []
            max_hp = 45 + rnd * 5
            for a_nm, b_nm in pairs:
                res = simulate_backpack_duel(players[a_nm]["bag"], players[b_nm]["bag"], self.rng, max_hp=max_hp)
                players[a_nm]["total_dmg"] += res["dmg_a"]
                players[b_nm]["total_dmg"] += res["dmg_b"]
                if res["winner"] == "A":
                    players[a_nm]["wins"] += 1
                    duel_logs.append(f"⚔️ {a_nm}(余{res['hp_a']}HP ★{res['stars_a']}) 击败 {b_nm}(输出{res['dmg_b']})")
                else:
                    players[b_nm]["wins"] += 1
                    duel_logs.append(f"⚔️ {b_nm}(余{res['hp_b']}HP ★{res['stars_b']}) 击败 {a_nm}(输出{res['dmg_a']})")

            last_duels.extend(duel_logs)
            summary_line = f"第 {rnd} 轮背包决斗：" + " | ".join(duel_logs)
            await self.emit("round_end", {"message": summary_line, "state": snap(rnd, "duel", None, summary_line)})
            self.broadcast(summary_line)

        ranked = sorted(
            self.seats,
            key=lambda s: (players[s.info.name]["wins"], players[s.info.name]["crafts"], players[s.info.name]["total_dmg"]),
            reverse=True,
        )
        champ = ranked[0].info.name
        scores = {
            s.info.name: float(players[s.info.name]["wins"] * 25 + players[s.info.name]["crafts"] * 8 + players[s.info.name]["total_dmg"] * 0.1)
            for s in self.seats
        }
        summary = f"背包乱斗结束！🏆 {champ} 夺冠（{players[champ]['wins']}/{max_rounds} 胜，合成 {players[champ]['crafts']} 件神装，总伤害 {players[champ]['total_dmg']}）。"
        await self.emit("game_end", {"summary": summary, "state": snap(max_rounds, "end", champ, summary)})
        return self.make_result(
            winners=[champ],
            scores=scores,
            summary=summary,
            stats={
                "players": {
                    nm: {
                        "wins": p["wins"],
                        "crafts": p["crafts"],
                        "total_dmg": p["total_dmg"],
                        "bag_items": [it["name"] for it in p["bag"]],
                    }
                    for nm, p in players.items()
                }
            },
        )
