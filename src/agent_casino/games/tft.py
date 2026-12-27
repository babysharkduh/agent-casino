"""Mini TFT (迷你金铲铲 / 云顶之弈) deterministic auto-battler (2-6 players).

Features:
- Hextech Augment 3-choose-1 (海克斯强化 3 选 1) at Round 1 & Round 4
- Low-HP-first Shared Carousel Draft (低血量优先共享选秀) at Round 3 & Round 6
- Economy with interest (10g -> +1g up to +5g), win/loss streaks, XP leveling, shop reroll
- Automatic 3-of-a-kind Star-Up (★ -> ★★ -> ★★★)
- 12 Champions across 4 Traits (护卫/法师/神射手/刺客) & deterministic tick-based auto-combat
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

CHAMPIONS: list[dict[str, Any]] = [
    {"id": "garen", "name": "盖伦", "cost": 1, "traits": ["护卫"], "hp": 320, "atk": 32, "armor": 12, "spell": "审判旋风", "spell_dmg": 70},
    {"id": "ahri", "name": "阿狸", "cost": 1, "traits": ["法师"], "hp": 220, "atk": 28, "armor": 4, "spell": "欺诈宝珠", "spell_dmg": 95},
    {"id": "ashe", "name": "寒冰", "cost": 1, "traits": ["神射手"], "hp": 230, "atk": 38, "armor": 5, "spell": "万箭齐发", "spell_dmg": 80},
    {"id": "zed", "name": "劫", "cost": 1, "traits": ["刺客"], "hp": 240, "atk": 42, "armor": 5, "spell": "影奥义", "spell_dmg": 85},
    {"id": "leona", "name": "蕾欧娜", "cost": 2, "traits": ["护卫"], "hp": 420, "atk": 36, "armor": 18, "spell": "日蚀护盾", "spell_dmg": 85},
    {"id": "lux", "name": "拉克丝", "cost": 2, "traits": ["法师"], "hp": 270, "atk": 34, "armor": 6, "spell": "终极闪光", "spell_dmg": 140},
    {"id": "jinx", "name": "金克丝", "cost": 2, "traits": ["神射手"], "hp": 280, "atk": 48, "armor": 6, "spell": "超究极死神飞弹", "spell_dmg": 130},
    {"id": "katarina", "name": "卡特琳娜", "cost": 2, "traits": ["刺客"], "hp": 300, "atk": 50, "armor": 7, "spell": "死亡莲华", "spell_dmg": 135},
    {"id": "ornn", "name": "奥恩", "cost": 3, "traits": ["护卫", "法师"], "hp": 540, "atk": 46, "armor": 22, "spell": "熔铸之神召唤", "spell_dmg": 165},
    {"id": "viktor", "name": "维克托", "cost": 3, "traits": ["法师", "神射手"], "hp": 340, "atk": 44, "armor": 8, "spell": "混乱风暴", "spell_dmg": 210},
    {"id": "jhin", "name": "烬", "cost": 3, "traits": ["神射手", "刺客"], "hp": 350, "atk": 68, "armor": 8, "spell": "完美谢幕", "spell_dmg": 195},
    {"id": "akali", "name": "阿卡丽", "cost": 3, "traits": ["刺客", "护卫"], "hp": 390, "atk": 64, "armor": 12, "spell": "表里杀缭乱", "spell_dmg": 185},
]
CHAMP_BY_ID: dict[str, dict[str, Any]] = {c["id"]: c for c in CHAMPIONS}

TRAIT_BONUSES: dict[str, str] = {
    "护卫": "2/4人 全队护甲 +15/+35",
    "法师": "2/4人 全队技能伤害 +30%/+70%",
    "神射手": "2/4人 全队攻击 +25%/+60%",
    "刺客": "2/4人 全队暴击率 +25%/+55%",
}

HEXTECH_AUGMENTS: list[dict[str, Any]] = [
    {"id": "rich_get_richer", "name": "利滚利", "tier": "金", "desc": "立刻获得 +12 金币，最大利息提升至 7"},
    {"id": "cybernetic", "name": "源计划植入", "tier": "金", "desc": "全体棋子 +120 生命、+12 攻击"},
    {"id": "thrill_hunt", "name": "狩猎律动", "tier": "银", "desc": "每次击杀敌方棋子回复 140 生命"},
    {"id": "trade_sector", "name": "D个痛快", "tier": "金", "desc": "每回合额外获 +2 金币，首刷免费"},
    {"id": "celestial", "name": "星界赐福", "tier": "银", "desc": "全队获得 20% 全能吸血"},
    {"id": "jeweled_lotus", "name": "珠光莲花", "tier": "彩", "desc": "全队技能可暴击，暴击率 +25%"},
    {"id": "metabolic", "name": "代谢增速器", "tier": "金", "desc": "小小英雄立刻回 +10 血，每回合 +2 血"},
    {"id": "binary_airdrop", "name": "二进制空投", "tier": "彩", "desc": "立刻获得 1 张随机 3 费核心棋子与 1 件装备"},
    {"id": "stand_united", "name": "并肩作战", "tier": "金", "desc": "每激活 1 个羁绊，全队 +10 攻、+50 血"},
    {"id": "level_up", "name": "升级咯！", "tier": "彩", "desc": "立刻升 1 级人口上限并获得 +4 金币"},
    {"id": "featherweights", "name": "羽量级选手", "tier": "银", "desc": "1-2 费棋子攻击与技能伤害 +30%"},
    {"id": "golden_ticket", "name": "黄金门票", "tier": "彩", "desc": "立刻 +6 金币，每次买棋额外返还 1 金币"},
]
AUGMENT_BY_ID: dict[str, dict[str, Any]] = {a["id"]: a for a in HEXTECH_AUGMENTS}

CAROUSEL_ITEMS: list[dict[str, Any]] = [
    {"id": "ie", "name": "无尽之刃", "atk": 22, "hp": 0, "armor": 0, "crit": 0.25, "desc": "+22攻 +25%暴击"},
    {"id": "warmog", "name": "狂徒铠甲", "atk": 0, "hp": 220, "armor": 10, "crit": 0.0, "desc": "+220血 +10护甲"},
    {"id": "blue_buff", "name": "蓝霸符", "atk": 8, "hp": 60, "armor": 0, "crit": 0.0, "mana_bonus": 1, "desc": "初始蓝量+1 +8攻"},
    {"id": "bt", "name": "饮血剑", "atk": 16, "hp": 100, "armor": 5, "crit": 0.0, "lifesteal": 0.2, "desc": "+16攻 +20%吸血"},
    {"id": "guinsoo", "name": "鬼索狂暴之刃", "atk": 26, "hp": 40, "armor": 0, "crit": 0.1, "desc": "+26攻 +10%暴击"},
    {"id": "sunfire", "name": "日炎斗篷", "atk": 6, "hp": 180, "armor": 16, "crit": 0.0, "desc": "+180血 +16护甲"},
]


def compute_tft_synergies(units: list[dict[str, Any]]) -> dict[str, int]:
    """Count unique champions per trait on the board."""
    seen_ids: set[str] = set()
    counts: Counter[str] = Counter()
    for u in units:
        cid = u["id"]
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        for tr in CHAMP_BY_ID[cid]["traits"]:
            counts[tr] += 1
    return dict(counts)


def star_up_roster(roster: list[dict[str, Any]]) -> list[str]:
    """Automatically merge 3 identical (id, star) units into star+1 (up to ★★★)."""
    notices: list[str] = []
    changed = True
    while changed:
        changed = False
        for star in (1, 2):
            by_id: dict[str, list[int]] = {}
            for idx, u in enumerate(roster):
                if u["star"] == star:
                    by_id.setdefault(u["id"], []).append(idx)
            for cid, idxs in by_id.items():
                if len(idxs) >= 3:
                    pick = idxs[:3]
                    merged_items: list[dict[str, Any]] = []
                    for i in pick:
                        merged_items.extend(roster[i].get("items", []))
                    for i in reversed(pick):
                        roster.pop(i)
                    roster.append(
                        {
                            "id": cid,
                            "name": CHAMP_BY_ID[cid]["name"],
                            "cost": CHAMP_BY_ID[cid]["cost"],
                            "star": star + 1,
                            "items": merged_items[:3],
                        }
                    )
                    notices.append(f"✨ {CHAMP_BY_ID[cid]['name']} 合成 {'★' * (star + 1)}！")
                    changed = True
                    break
            if changed:
                break
    return notices


def _deploy_best_units(roster: list[dict[str, Any]], cap: int) -> list[dict[str, Any]]:
    ranked = sorted(
        roster,
        key=lambda u: (u["star"] * 10 + u["cost"] * 2 + len(u.get("items", [])) * 3),
        reverse=True,
    )
    return ranked[:cap]


def simulate_tft_combat(
    board_a: list[dict[str, Any]],
    aug_a: set[str],
    board_b: list[dict[str, Any]],
    aug_b: set[str],
    rng: Any,
) -> tuple[str, int, int]:
    """Deterministic auto-combat returning (winner: 'A'|'B'|'draw', surv_a, surv_b)."""
    star_mult = {1: 1.0, 2: 1.75, 3: 3.0}

    def build_team(board: list[dict[str, Any]], augs: set[str]) -> list[dict[str, Any]]:
        syn = compute_tft_synergies(board)
        active_syn_cnt = sum(1 for v in syn.values() if v >= 2)
        armor_bonus = 35 if syn.get("护卫", 0) >= 4 else (15 if syn.get("护卫", 0) >= 2 else 0)
        spell_mult = 1.7 if syn.get("法师", 0) >= 4 else (1.3 if syn.get("法师", 0) >= 2 else 1.0)
        atk_mult = 1.6 if syn.get("神射手", 0) >= 4 else (1.25 if syn.get("神射手", 0) >= 2 else 1.0)
        crit_bonus = 0.55 if syn.get("刺客", 0) >= 4 else (0.25 if syn.get("刺客", 0) >= 2 else 0.0)
        if "jeweled_lotus" in augs:
            crit_bonus += 0.25

        team: list[dict[str, Any]] = []
        for u in board:
            base = CHAMP_BY_ID[u["id"]]
            sm = star_mult.get(u["star"], 1.0)
            hp = int(base["hp"] * sm)
            atk = int(base["atk"] * sm * atk_mult)
            spell_dmg = int(base["spell_dmg"] * sm * spell_mult)
            armor = base["armor"] + armor_bonus
            crit = 0.1 + crit_bonus
            lifesteal = 0.2 if "celestial" in augs else 0.0
            mana = 0
            if "cybernetic" in augs:
                hp += 120
                atk += 12
            if "stand_united" in augs:
                hp += 50 * active_syn_cnt
                atk += 10 * active_syn_cnt
            if "featherweights" in augs and base["cost"] <= 2:
                atk = int(atk * 1.3)
                spell_dmg = int(spell_dmg * 1.3)
            for it in u.get("items", []):
                hp += int(it.get("hp", 0))
                atk += int(it.get("atk", 0))
                armor += int(it.get("armor", 0))
                crit += float(it.get("crit", 0.0))
                lifesteal += float(it.get("lifesteal", 0.0))
                mana += int(it.get("mana_bonus", 0))
            team.append(
                {
                    "name": u["name"],
                    "hp": hp,
                    "max_hp": hp,
                    "atk": atk,
                    "spell_dmg": spell_dmg,
                    "armor": armor,
                    "crit": min(0.95, crit),
                    "lifesteal": min(0.6, lifesteal),
                    "mana": mana,
                    "thrill": "thrill_hunt" in augs,
                    "spell_crit": "jeweled_lotus" in augs,
                    "front": "护卫" in base["traits"],
                }
            )
        team.sort(key=lambda x: (0 if x["front"] else 1, -x["max_hp"]))
        return team

    ta = build_team(board_a, aug_a)
    tb = build_team(board_b, aug_b)

    for _tick in range(40):
        alive_a = [u for u in ta if u["hp"] > 0]
        alive_b = [u for u in tb if u["hp"] > 0]
        if not alive_a or not alive_b:
            break
        for side, attackers, defenders in (("A", alive_a, alive_b), ("B", alive_b, alive_a)):
            for att in attackers:
                if att["hp"] <= 0:
                    continue
                live_def = [d for d in defenders if d["hp"] > 0]
                if not live_def:
                    break
                target = live_def[0]
                att["mana"] += 1
                is_spell = att["mana"] >= 3
                if is_spell:
                    att["mana"] = 0
                    raw = att["spell_dmg"]
                    if att["spell_crit"] and rng.random() < att["crit"]:
                        raw = int(raw * 1.45)
                else:
                    raw = att["atk"]
                    if rng.random() < att["crit"]:
                        raw = int(raw * 1.5)
                dmg = max(12, int(raw * (100.0 / (100.0 + target["armor"]))))
                target["hp"] -= dmg
                if att["lifesteal"] > 0:
                    att["hp"] = min(att["max_hp"], att["hp"] + int(dmg * att["lifesteal"]))
                if target["hp"] <= 0 and att["thrill"]:
                    att["hp"] = min(att["max_hp"], att["hp"] + 140)

    sa = sum(1 for u in ta if u["hp"] > 0)
    sb = sum(1 for u in tb if u["hp"] > 0)
    if sa > sb:
        return "A", sa, sb
    if sb > sa:
        return "B", sa, sb
    hp_a = sum(max(0, u["hp"]) for u in ta)
    hp_b = sum(max(0, u["hp"]) for u in tb)
    if hp_a > hp_b:
        return "A", sa, sb
    if hp_b > hp_a:
        return "B", sa, sb
    return "draw", sa, sb


class TFTGame(BaseGame):
    meta = GameMeta(
        key="tft",
        name="迷你金铲铲",
        en_name="Mini TFT",
        category="自走棋",
        min_players=2,
        max_players=6,
        default_players=4,
        description="海克斯强化3选1 + 低血量优先共享选秀 + 3合1升星羁绊自走棋",
    )

    async def play(self) -> GameResult:
        max_rounds = int(self.options.get("rounds") or 8)
        players: dict[str, dict[str, Any]] = {}
        for s in self.seats:
            starter = self.rng.choice([c for c in CHAMPIONS if c["cost"] == 1])
            players[s.info.name] = {
                "name": s.info.name,
                "hp": 40,
                "gold": 6,
                "level": 3,
                "xp": 0,
                "wins": 0,
                "streak": 0,
                "eliminated_round": 0,
                "augments": [],
                "roster": [
                    {"id": starter["id"], "name": starter["name"], "cost": starter["cost"], "star": 1, "items": []}
                ],
                "shop": [],
            }
        seat_by_name = {s.info.name: s for s in self.seats}
        carousel_pool: list[dict[str, Any]] = []
        last_combats: list[str] = []

        def roll_shop(level: int) -> list[dict[str, Any]]:
            weights = [65, 25, 10] if level <= 3 else ([45, 35, 20] if level == 4 else [28, 37, 35])
            shop = []
            for _ in range(4):
                tier = self.rng.choices([1, 2, 3], weights=weights, k=1)[0]
                pool = [c for c in CHAMPIONS if c["cost"] == tier]
                c = self.rng.choice(pool)
                shop.append({"id": c["id"], "name": c["name"], "cost": c["cost"], "traits": list(c["traits"])})
            return shop

        def snap(rnd: int, phase: str, cur: str | None, status: str) -> dict[str, Any]:
            p_views = []
            for s in self.seats:
                p = players[s.info.name]
                board = _deploy_best_units(p["roster"], p["level"])
                syn = compute_tft_synergies(board)
                p_views.append(
                    {
                        "name": p["name"],
                        "hp": max(0, p["hp"]),
                        "alive": p["hp"] > 0,
                        "gold": p["gold"],
                        "level": p["level"],
                        "wins": p["wins"],
                        "augments": [AUGMENT_BY_ID[a]["name"] for a in p["augments"]],
                        "synergies": syn,
                        "board": [
                            {
                                "name": u["name"],
                                "cost": u["cost"],
                                "star": u["star"],
                                "items": [it["name"] for it in u.get("items", [])],
                            }
                            for u in board
                        ],
                        "bench_count": max(0, len(p["roster"]) - len(board)),
                    }
                )
            return {
                "round": rnd,
                "max_rounds": max_rounds,
                "phase": phase,
                "current_player": cur,
                "players": p_views,
                "carousel": [
                    {"idx": i, "champ": it["champ"]["name"], "cost": it["champ"]["cost"], "item": it["item"]["name"]}
                    for i, it in enumerate(carousel_pool)
                ],
                "combats": last_combats[-6:],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"迷你金铲铲 TFT（{len(self.seats)}人 / 海克斯3选1 / 低血量优先选秀）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, "init", None, "对局开始！海克斯科技与共享选秀准备就绪"),
            },
        )

        for rnd in range(1, max_rounds + 1):
            alive_names = [s.info.name for s in self.seats if players[s.info.name]["hp"] > 0]
            if len(alive_names) <= 1:
                break

            # 1) Hextech Augment 3-choose-1 at Round 1 and Round 4
            if rnd in (1, 4):
                await self.emit(
                    "phase",
                    {
                        "message": f"🔮 第 {rnd} 回合【海克斯强化 3 选 1】开启！",
                        "state": snap(rnd, "augment", None, f"第 {rnd} 回合：海克斯强化 3 选 1"),
                    },
                )
                for nm in alive_names:
                    p = players[nm]
                    avail = [a for a in HEXTECH_AUGMENTS if a["id"] not in p["augments"]]
                    offers = self.rng.sample(avail, k=min(3, len(avail)))
                    legal = [
                        {
                            "action": "augment",
                            "id": a["id"],
                            "_score": 12.0 if a["tier"] == "彩" else (9.0 if a["tier"] == "金" else 6.0),
                            "_label": f"[{a['tier']}] {a['name']}：{a['desc']}",
                        }
                        for a in offers
                    ]
                    fb = {"action": "augment", "id": offers[0]["id"]}
                    prompt = (
                        f"迷你金铲铲第 {rnd} 回合【海克斯强化 3 选 1】，你是 {nm}（HP {p['hp']}，金币 {p['gold']}，Lv.{p['level']}）。\n"
                        + "\n".join(f"- id={a['id']} [{a['tier']}] {a['name']}：{a['desc']}" for a in offers)
                    )

                    def val_aug(act: dict[str, Any], valid_ids: set[str] = {a["id"] for a in offers}) -> tuple[bool, str]:
                        if act.get("action") == "augment" and act.get("id") in valid_ids:
                            return True, ""
                        return False, f"请从候选海克斯中选择：{sorted(valid_ids)}"

                    resp = await self.ask(
                        seat_by_name[nm],
                        phase="augment",
                        prompt=prompt,
                        schema_hint='{"action": "augment", "id": "cybernetic"}',
                        validator=val_aug,
                        fallback_action=fb,
                        legal_actions=legal,
                        round_no=rnd,
                    )
                    act, thought = resp.action, resp.thought
                    aid = act["id"]
                    p["augments"].append(aid)
                    aug = AUGMENT_BY_ID[aid]
                    extra_note = ""
                    if aid == "rich_get_richer":
                        p["gold"] += 12
                    elif aid == "metabolic":
                        p["hp"] += 10
                    elif aid == "level_up":
                        p["level"] = min(7, p["level"] + 1)
                        p["gold"] += 4
                    elif aid == "golden_ticket":
                        p["gold"] += 6
                    elif aid == "binary_airdrop":
                        c3 = self.rng.choice([c for c in CHAMPIONS if c["cost"] == 3])
                        it = self.rng.choice(CAROUSEL_ITEMS)
                        p["roster"].append({"id": c3["id"], "name": c3["name"], "cost": 3, "star": 1, "items": [dict(it)]})
                        star_up_roster(p["roster"])
                        extra_note = f"（空投 {c3['name']}+{it['name']}）"
                    msg = f"🔮 {nm} 选择海克斯【[{aug['tier']}]{aug['name']}】{extra_note}"
                    await self.emit("action", {"message": msg, "state": snap(rnd, "augment", nm, msg)}, actor=nm, thought=thought)
                    self.broadcast(msg, exclude={seat_by_name[nm].info.player_id})

            # 2) Low-HP-First Shared Carousel Draft at Round 3 and Round 6
            if rnd in (3, 6) and len(alive_names) >= 2:
                carousel_pool = []
                for _ in range(len(alive_names) + 2):
                    tier = self.rng.choices([2, 3], weights=[45, 55], k=1)[0]
                    c = self.rng.choice([ch for ch in CHAMPIONS if ch["cost"] == tier])
                    it = self.rng.choice(CAROUSEL_ITEMS)
                    carousel_pool.append({"champ": c, "item": it})
                # Strict low-HP-first order
                draft_order = sorted(
                    alive_names,
                    key=lambda nm: (players[nm]["hp"], players[nm]["wins"], nm),
                )
                order_desc = " → ".join(f"{nm}({players[nm]['hp']}HP)" for nm in draft_order)
                await self.emit(
                    "phase",
                    {
                        "message": f"🎡 第 {rnd} 回合【低血量优先共享选秀】开启！顺位：{order_desc}",
                        "state": snap(rnd, "carousel", draft_order[0], f"共享选秀（低血先选）：{order_desc}"),
                    },
                )
                for nm in draft_order:
                    p = players[nm]
                    legal = [
                        {
                            "action": "carousel",
                            "pick": i,
                            "_score": float(slot["champ"]["cost"] * 5 + (8 if any(u["id"] == slot["champ"]["id"] for u in p["roster"]) else 0)),
                            "_label": f"选 #{i}: {slot['champ']['name']}({slot['champ']['cost']}费) + {slot['item']['name']}({slot['item']['desc']})",
                        }
                        for i, slot in enumerate(carousel_pool)
                    ]
                    fb = {"action": "carousel", "pick": 0}
                    prompt = (
                        f"迷你金铲铲【低血量优先共享选秀】，轮到 {nm}（HP {p['hp']}）挑选！\n"
                        + "\n".join(a["_label"] for a in legal)
                    )

                    def val_car(act: dict[str, Any], max_i: int = len(carousel_pool)) -> tuple[bool, str]:
                        pk = act.get("pick")
                        if act.get("action") == "carousel" and isinstance(pk, int) and 0 <= pk < max_i:
                            return True, ""
                        return False, f"pick 需为 0..{max_i - 1}"

                    resp = await self.ask(
                        seat_by_name[nm],
                        phase="carousel",
                        prompt=prompt,
                        schema_hint='{"action": "carousel", "pick": 0}',
                        validator=val_car,
                        fallback_action=fb,
                        legal_actions=legal,
                        round_no=rnd,
                    )
                    act, thought = resp.action, resp.thought
                    chosen = carousel_pool.pop(act["pick"])
                    c = chosen["champ"]
                    it = chosen["item"]
                    p["roster"].append({"id": c["id"], "name": c["name"], "cost": c["cost"], "star": 1, "items": [dict(it)]})
                    ups = star_up_roster(p["roster"])
                    msg = f"🎡 {nm}（{p['hp']}HP）在共享选秀抢下【{c['name']} + {it['name']}】" + (" " + " ".join(ups) if ups else "")
                    await self.emit("action", {"message": msg, "state": snap(rnd, "carousel", nm, msg)}, actor=nm, thought=thought)
                    self.broadcast(msg, exclude={seat_by_name[nm].info.player_id})
                carousel_pool = []

            # 3) Economy income & Planning / Shop phase
            for nm in alive_names:
                p = players[nm]
                augs = set(p["augments"])
                max_interest = 7 if "rich_get_richer" in augs else 5
                interest = min(max_interest, p["gold"] // 10)
                streak_gold = 2 if abs(p["streak"]) >= 3 else (1 if abs(p["streak"]) >= 2 else 0)
                trade_bonus = 2 if "trade_sector" in augs else 0
                if "metabolic" in augs:
                    p["hp"] = min(50, p["hp"] + 2)
                if rnd > 1:
                    p["gold"] += 5 + interest + streak_gold + trade_bonus
                    p["xp"] += 2
                    if p["xp"] >= 4 and p["level"] < 7:
                        p["xp"] -= 4
                        p["level"] += 1
                p["shop"] = roll_shop(p["level"])
                free_reroll = "trade_sector" in augs

                for _step in range(3):
                    legal: list[dict[str, Any]] = []
                    roster_ids = Counter(u["id"] for u in p["roster"])
                    for idx, sc in enumerate(p["shop"]):
                        if p["gold"] >= sc["cost"]:
                            pair_bonus = 14.0 if roster_ids[sc["id"]] >= 2 else (7.0 if roster_ids[sc["id"]] == 1 else 0.0)
                            legal.append(
                                {
                                    "action": "buy",
                                    "index": idx,
                                    "_score": 10.0 + sc["cost"] * 2.5 + pair_bonus,
                                    "_label": f"买 {sc['name']}({sc['cost']}金 {'/'.join(sc['traits'])})",
                                }
                            )
                    if p["level"] < 7 and p["gold"] >= 4:
                        legal.append({"action": "level", "_score": 11.0 if len(p["roster"]) >= p["level"] else 6.0, "_label": f"买经验升人口(4金 → Lv.{p['level']+1})"})
                    reroll_cost = 0 if free_reroll else 2
                    if p["gold"] >= reroll_cost:
                        legal.append({"action": "reroll", "_score": 8.0 if free_reroll else 4.5, "_label": f"刷新商店({reroll_cost}金)"})
                    legal.append({"action": "ready", "_score": 5.0 if p["gold"] >= 10 else 2.0, "_label": "存利息备战 (Ready)"})

                    best_fb = {k: v for k, v in max(legal, key=lambda a: a["_score"]).items() if not k.startswith("_")}
                    shop_txt = " | ".join(f"[{i}]{c['name']}({c['cost']}金)" for i, c in enumerate(p["shop"]))
                    prompt = (
                        f"迷你金铲铲第 {rnd}/{max_rounds} 回合备战，你是 {nm}（HP {p['hp']}，金币 {p['gold']}，Lv.{p['level']}，海克斯 {len(p['augments'])}）。\n"
                        f"商店：{shop_txt}\n"
                        f"阵容({len(p['roster'])}棋)：{', '.join(u['name'] + '★'*u['star'] for u in p['roster'])}\n"
                        f"可选动作：" + " / ".join(a["_label"] for a in legal)
                    )

                    def val_plan(act: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                        clean = {k: v for k, v in act.items() if not k.startswith("_")}
                        for item in leg:
                            if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                                return True, ""
                        return False, "请从当前备战合法动作中选择"

                    resp = await self.ask(
                        seat_by_name[nm],
                        phase="shop",
                        prompt=prompt,
                        schema_hint='{"action": "buy", "index": 0}',
                        validator=val_plan,
                        fallback_action=best_fb,
                        legal_actions=legal,
                        round_no=rnd,
                    )
                    act, thought = resp.action, resp.thought
                    kind = act["action"]
                    if kind == "ready":
                        break
                    if kind == "buy":
                        sc = p["shop"].pop(act["index"])
                        p["gold"] -= sc["cost"]
                        if "golden_ticket" in augs:
                            p["gold"] += 1
                        p["roster"].append({"id": sc["id"], "name": sc["name"], "cost": sc["cost"], "star": 1, "items": []})
                        ups = star_up_roster(p["roster"])
                        msg = f"🛒 {nm} 买入 {sc['name']}({sc['cost']}金)" + (" " + " ".join(ups) if ups else "")
                        await self.emit("action", {"message": msg, "state": snap(rnd, "shop", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "level":
                        p["gold"] -= 4
                        p["level"] = min(7, p["level"] + 1)
                        msg = f"⬆️ {nm} 升级人口至 Lv.{p['level']}！"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "shop", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "reroll":
                        if free_reroll:
                            free_reroll = False
                        else:
                            p["gold"] -= 2
                        p["shop"] = roll_shop(p["level"])
                        msg = f"🔄 {nm} 刷新商店"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "shop", nm, msg)}, actor=nm, thought=thought)

            # 4) Combat Phase (pairing alive players)
            shuffled = list(alive_names)
            self.rng.shuffle(shuffled)
            pairs: list[tuple[str, str, bool]] = []
            for i in range(0, len(shuffled) - 1, 2):
                pairs.append((shuffled[i], shuffled[i + 1], False))
            if len(shuffled) % 2 == 1:
                ghost_opp = max(shuffled[:-1], key=lambda x: players[x]["hp"])
                pairs.append((shuffled[-1], ghost_opp, True))

            round_logs: list[str] = []
            for a_nm, b_nm, is_ghost in pairs:
                pa, pb = players[a_nm], players[b_nm]
                ba = _deploy_best_units(pa["roster"], pa["level"])
                bb = _deploy_best_units(pb["roster"], pb["level"])
                winner, sa, sb = simulate_tft_combat(ba, set(pa["augments"]), bb, set(pb["augments"]), self.rng)
                if winner == "A":
                    dmg = 4 + rnd + sa * 2
                    pa["wins"] += 1
                    pa["streak"] = pa["streak"] + 1 if pa["streak"] > 0 else 1
                    if not is_ghost:
                        pb["hp"] -= dmg
                        pb["streak"] = pb["streak"] - 1 if pb["streak"] < 0 else -1
                        if pb["hp"] <= 0 and pb["eliminated_round"] == 0:
                            pb["eliminated_round"] = rnd
                        round_logs.append(f"⚔️ {a_nm} 击败 {b_nm}（余{sa}棋，扣{dmg}血）")
                    else:
                        round_logs.append(f"⚔️ {a_nm} 击败 {b_nm}(镜像)（余{sa}棋）")
                elif winner == "B":
                    dmg = 4 + rnd + sb * 2
                    pa["hp"] -= dmg
                    pa["streak"] = pa["streak"] - 1 if pa["streak"] < 0 else -1
                    if pa["hp"] <= 0 and pa["eliminated_round"] == 0:
                        pa["eliminated_round"] = rnd
                    if not is_ghost:
                        pb["wins"] += 1
                        pb["streak"] = pb["streak"] + 1 if pb["streak"] > 0 else 1
                        round_logs.append(f"⚔️ {b_nm} 击败 {a_nm}（余{sb}棋，扣{dmg}血）")
                    else:
                        round_logs.append(f"⚔️ {a_nm} 败于 {b_nm}(镜像)（扣{dmg}血）")
                else:
                    round_logs.append(f"🤝 {a_nm} 与 {b_nm} 战平")

            last_combats.extend(round_logs)
            summary_line = f"第 {rnd} 回合战报：" + " | ".join(round_logs)
            await self.emit("round_end", {"message": summary_line, "state": snap(rnd, "combat", None, summary_line)})
            self.broadcast(summary_line)

        ranked = sorted(
            self.seats,
            key=lambda s: (
                players[s.info.name]["hp"] > 0,
                players[s.info.name]["eliminated_round"],
                players[s.info.name]["hp"],
                players[s.info.name]["wins"],
            ),
            reverse=True,
        )
        champ = ranked[0].info.name
        scores = {
            s.info.name: float(max(0, players[s.info.name]["hp"]) + players[s.info.name]["wins"] * 10 + (20 if s.info.name == champ else 0))
            for s in self.seats
        }
        summary = f"迷你金铲铲结束！🍗 {champ} 成功吃鸡（HP {max(0, players[champ]['hp'])}，{players[champ]['wins']} 胜，海克斯：{'/'.join(AUGMENT_BY_ID[a]['name'] for a in players[champ]['augments'])}）。"
        await self.emit("game_end", {"summary": summary, "state": snap(max_rounds, "end", champ, summary)})
        return self.make_result(
            winners=[champ],
            scores=scores,
            summary=summary,
            stats={
                "players": {
                    nm: {
                        "hp": max(0, p["hp"]),
                        "wins": p["wins"],
                        "level": p["level"],
                        "augments": [AUGMENT_BY_ID[a]["name"] for a in p["augments"]],
                    }
                    for nm, p in players.items()
                }
            },
        )
