"""Hearthstone Battlegrounds (炉石酒馆战棋) deterministic auto-battler (2-6 players).

Features:
- 6 iconic BG Heroes with Hero Powers
- Bob's Tavern Tiers 1-6 (upgrade cost reduces by 1 each turn), buy/sell/reroll/freeze
- Automatic 3-of-a-kind Golden Triple (2x stats) + Triple Discover 3-choose-1 from Tier+1
- 18 Minions across 5 Tribes (野兽/鱼人/机械/龙/亡灵) with Battlecry, Taunt, Divine Shield, Poison, Deathrattle, Reborn, Windfury
- Deterministic left-to-right auto-combat with Tavern Tier + surviving star damage
"""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

BG_HEROES: list[dict[str, Any]] = [
    {"id": "lich_king", "name": "巫妖王", "hp": 35, "power_cost": 1, "power_desc": "1金：为最左随从贴【复生】"},
    {"id": "patchwerk", "name": "帕奇维克", "hp": 45, "power_cost": 0, "power_desc": "被动：初始额外 +10 生命（45血）"},
    {"id": "deathwing", "name": "死亡之翼", "hp": 35, "power_cost": 1, "power_desc": "1金：全体己方随从永久 +2 攻"},
    {"id": "curator", "name": "馆长", "hp": 35, "power_cost": 1, "power_desc": "1金：全体己方随从 +1/+1"},
    {"id": "gallywix", "name": "加里维克斯", "hp": 35, "power_cost": 1, "power_desc": "1金：理财获利 +2 金币（净赚+1金）"},
    {"id": "shudderwock", "name": "沙德沃克", "hp": 35, "power_cost": 1, "power_desc": "1金：随机两随从触发战吼 +2/+2"},
]

BG_MINIONS: list[dict[str, Any]] = [
    # Tier 1
    {"id": "alleycat", "name": "雄斑虎", "tier": 1, "tribe": "野兽", "atk": 2, "hp": 2, "kw": ["battlecry_token"], "desc": "战吼：召1/1幼虎"},
    {"id": "rockpool", "name": "石塘猎人", "tier": 1, "tribe": "鱼人", "atk": 2, "hp": 3, "kw": ["battlecry_buff_murloc"], "desc": "战吼：友方鱼人+1/+1"},
    {"id": "pupbot", "name": "微缩机器人", "tier": 1, "tribe": "机械", "atk": 2, "hp": 1, "kw": ["shield"], "desc": "圣盾"},
    {"id": "red_whelp", "name": "红色雏龙", "tier": 1, "tribe": "龙", "atk": 2, "hp": 3, "kw": ["battlecry_buff_dragon"], "desc": "战吼：友方龙+1/+1"},
    {"id": "risen_rider", "name": "复活骑士", "tier": 1, "tribe": "亡灵", "atk": 2, "hp": 1, "kw": ["taunt", "reborn"], "desc": "嘲讽、复生"},
    # Tier 2
    {"id": "rat_pack", "name": "瘟疫鼠群", "tier": 2, "tribe": "野兽", "atk": 2, "hp": 3, "kw": ["dr_summon_2"], "desc": "亡语：召两只2/2老鼠"},
    {"id": "coldlight", "name": "寒光先知", "tier": 2, "tribe": "鱼人", "atk": 3, "hp": 3, "kw": ["battlecry_all_hp"], "desc": "战吼：全队+0/+2"},
    {"id": "harvest_golem", "name": "麦田傀儡", "tier": 2, "tribe": "机械", "atk": 3, "hp": 3, "kw": ["dr_summon_1"], "desc": "亡语：召3/2损坏傀儡"},
    {"id": "glyph_guardian", "name": "雕文护卫者", "tier": 2, "tribe": "龙", "atk": 4, "hp": 4, "kw": ["windfury"], "desc": "风怒"},
    # Tier 3
    {"id": "deflecto", "name": "偏折机器人", "tier": 3, "tribe": "机械", "atk": 4, "hp": 3, "kw": ["shield"], "desc": "圣盾"},
    {"id": "bronze_warden", "name": "青铜守卫", "tier": 3, "tribe": "龙", "atk": 3, "hp": 3, "kw": ["shield", "reborn"], "desc": "圣盾、复生"},
    {"id": "handless", "name": "无手亡灵", "tier": 3, "tribe": "亡灵", "atk": 4, "hp": 3, "kw": ["reborn", "dr_buff_all"], "desc": "复生、亡语全队+2/+1"},
    # Tier 4
    {"id": "toxfin", "name": "剧毒鱼人", "tier": 4, "tribe": "鱼人", "atk": 4, "hp": 5, "kw": ["poison"], "desc": "剧毒（碰谁谁死）"},
    {"id": "cave_hydra", "name": "洞穴多头蛇", "tier": 4, "tribe": "野兽", "atk": 5, "hp": 6, "kw": ["windfury"], "desc": "风怒"},
    {"id": "annoy_o_module", "name": "吵吵模组", "tier": 4, "tribe": "机械", "atk": 4, "hp": 6, "kw": ["taunt", "shield"], "desc": "嘲讽、圣盾"},
    # Tier 5
    {"id": "goldrinn", "name": "戈德林巨狼", "tier": 5, "tribe": "野兽", "atk": 6, "hp": 6, "kw": ["dr_buff_all"], "desc": "亡语：全队+4/+4"},
    {"id": "razorgore", "name": "狂野拉佐格尔", "tier": 5, "tribe": "龙", "atk": 7, "hp": 7, "kw": ["battlecry_all_atk"], "desc": "战吼：全队+3/+2"},
    # Tier 6
    {"id": "foe_reaper", "name": "死神4000型", "tier": 6, "tribe": "机械", "atk": 9, "hp": 9, "kw": ["shield", "windfury"], "desc": "圣盾、风怒"},
]
BG_BY_ID: dict[str, dict[str, Any]] = {m["id"]: m for m in BG_MINIONS}
TIER_BASE_UPGRADE_COST: dict[int, int] = {1: 5, 2: 7, 3: 8, 4: 9, 5: 10}


def make_bg_minion(mid: str, golden: bool = False) -> dict[str, Any]:
    base = BG_BY_ID[mid]
    mult = 2 if golden else 1
    return {
        "id": base["id"],
        "name": ("✨" if golden else "") + base["name"],
        "tier": base["tier"],
        "tribe": base["tribe"],
        "atk": base["atk"] * mult,
        "hp": base["hp"] * mult,
        "golden": golden,
        "kw": list(base["kw"]),
    }


def merge_bg_triple(board: list[dict[str, Any]], mid: str) -> dict[str, Any] | None:
    """If board has >=3 non-golden copies of `mid`, merge into 1 Golden minion."""
    idxs = [i for i, m in enumerate(board) if m["id"] == mid and not m.get("golden")]
    if len(idxs) < 3:
        return None
    pick = idxs[:3]
    sum_atk = sum(board[i]["atk"] for i in pick)
    sum_hp = sum(board[i]["hp"] for i in pick)
    kw_set: list[str] = []
    for i in pick:
        for k in board[i]["kw"]:
            if k not in kw_set:
                kw_set.append(k)
    for i in reversed(pick):
        board.pop(i)
    base = BG_BY_ID[mid]
    gold_m = {
        "id": mid,
        "name": f"✨{base['name']}",
        "tier": base["tier"],
        "tribe": base["tribe"],
        "atk": max(base["atk"] * 2, sum_atk),
        "hp": max(base["hp"] * 2, sum_hp),
        "golden": True,
        "kw": kw_set,
    }
    board.append(gold_m)
    return gold_m


def _apply_battlecry(board: list[dict[str, Any]], minion: dict[str, Any]) -> str:
    kws = set(minion["kw"])
    mult = 2 if minion.get("golden") else 1
    if "battlecry_token" in kws and len(board) < 7:
        board.append({"id": "tabbycat", "name": "幼虎", "tier": 1, "tribe": "野兽", "atk": 1 * mult, "hp": 1 * mult, "golden": False, "kw": []})
        return "召出幼虎"
    if "battlecry_buff_murloc" in kws:
        for m in board:
            if m is not minion and m["tribe"] == "鱼人":
                m["atk"] += 1 * mult
                m["hp"] += 1 * mult
        return "强化友方鱼人"
    if "battlecry_buff_dragon" in kws:
        for m in board:
            if m is not minion and m["tribe"] == "龙":
                m["atk"] += 1 * mult
                m["hp"] += 1 * mult
        return "强化友方龙"
    if "battlecry_all_hp" in kws:
        for m in board:
            if m is not minion:
                m["hp"] += 2 * mult
        return f"全队+{2 * mult}血"
    if "battlecry_all_atk" in kws:
        for m in board:
            if m is not minion:
                m["atk"] += 3 * mult
                m["hp"] += 2 * mult
        return f"全队+{3 * mult}/+{2 * mult}"
    return ""


def simulate_bg_combat(
    board_a: list[dict[str, Any]],
    board_b: list[dict[str, Any]],
    rng: Any,
) -> tuple[str, int, int]:
    """Deterministic BG combat returning (winner: 'A'|'B'|'draw', star_dmg_a, star_dmg_b)."""

    def clone_side(src: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for m in src:
            kws = set(m.get("kw", []))
            out.append(
                {
                    "id": m["id"],
                    "name": m["name"],
                    "tier": m["tier"],
                    "atk": m["atk"],
                    "hp": m["hp"],
                    "golden": bool(m.get("golden")),
                    "shield": "shield" in kws,
                    "taunt": "taunt" in kws,
                    "poison": "poison" in kws,
                    "reborn": "reborn" in kws,
                    "windfury": "windfury" in kws,
                    "dr": [k for k in kws if k.startswith("dr_")],
                }
            )
        return out

    sa = clone_side(board_a)
    sb = clone_side(board_b)
    idx_a, idx_b = 0, 0
    turn_side = "A" if len(sa) >= len(sb) else "B"

    def handle_deaths(team: list[dict[str, Any]]) -> list[dict[str, Any]]:
        nxt: list[dict[str, Any]] = []
        buff_pending: list[tuple[int, int]] = []
        for u in team:
            if u["hp"] > 0:
                nxt.append(u)
                continue
            mult = 2 if u["golden"] else 1
            for dr in u["dr"]:
                if dr == "dr_summon_2":
                    for _ in range(2):
                        if len(nxt) < 7:
                            nxt.append({"id": "rat", "name": "小老鼠", "tier": 1, "atk": 2 * mult, "hp": 2 * mult, "golden": False, "shield": False, "taunt": False, "poison": False, "reborn": False, "windfury": False, "dr": []})
                elif dr == "dr_summon_1" and len(nxt) < 7:
                    nxt.append({"id": "dmg_golem", "name": "损坏傀儡", "tier": 1, "atk": 3 * mult, "hp": 2 * mult, "golden": False, "shield": False, "taunt": False, "poison": False, "reborn": False, "windfury": False, "dr": []})
                elif dr == "dr_buff_all":
                    inc = (4 * mult, 4 * mult) if u["id"] == "goldrinn" else (2 * mult, 1 * mult)
                    buff_pending.append(inc)
            if u["reborn"] and len(nxt) < 7:
                rev = dict(u)
                rev["hp"] = 1
                rev["reborn"] = False
                rev["shield"] = "shield" in BG_BY_ID.get(u["id"], {}).get("kw", [])
                nxt.append(rev)
        for ba, bh in buff_pending:
            for m in nxt:
                m["atk"] += ba
                m["hp"] += bh
        return nxt

    for _step in range(60):
        if not sa or not sb:
            break
        attackers, defenders = (sa, sb) if turn_side == "A" else (sb, sa)
        a_idx = idx_a % len(attackers) if turn_side == "A" else idx_b % len(attackers)
        att = attackers[a_idx]
        strikes = 2 if att["windfury"] else 1

        for _ in range(strikes):
            if att["hp"] <= 0 or not defenders:
                break
            taunts = [d for d in defenders if d["taunt"] and d["hp"] > 0]
            pool = taunts if taunts else [d for d in defenders if d["hp"] > 0]
            if not pool:
                break
            target = rng.choice(pool)
            # Attacker hits target
            if target["shield"]:
                target["shield"] = False
            elif att["poison"] and att["atk"] > 0:
                target["hp"] = 0
            else:
                target["hp"] -= att["atk"]
            # Target counter-hits attacker
            if att["shield"]:
                att["shield"] = False
            elif target["poison"] and target["atk"] > 0:
                att["hp"] = 0
            else:
                att["hp"] -= target["atk"]

            sa = handle_deaths(sa)
            sb = handle_deaths(sb)
            attackers, defenders = (sa, sb) if turn_side == "A" else (sb, sa)

        if turn_side == "A":
            idx_a += 1
            turn_side = "B"
        else:
            idx_b += 1
            turn_side = "A"

    if sa and not sb:
        return "A", sum(u["tier"] for u in sa), 0
    if sb and not sa:
        return "B", 0, sum(u["tier"] for u in sb)
    return "draw", 0, 0


class BattlegroundsGame(BaseGame):
    meta = GameMeta(
        key="battlegrounds",
        name="炉石酒馆战棋",
        en_name="Hearthstone Battlegrounds",
        category="自走棋",
        min_players=2,
        max_players=6,
        default_players=4,
        description="1-6星鲍勃酒馆升本/冻结/刷牌 + 金色三连发现高星 + 种族圣盾剧毒亡语复生",
    )

    async def play(self) -> GameResult:
        max_rounds = int(self.options.get("rounds") or 8)
        heroes = self.rng.sample(BG_HEROES, k=min(len(self.seats), len(BG_HEROES)))
        players: dict[str, dict[str, Any]] = {}
        for i, s in enumerate(self.seats):
            hero = heroes[i % len(heroes)]
            players[s.info.name] = {
                "name": s.info.name,
                "hero": hero,
                "hp": hero["hp"],
                "gold": 3,
                "tier": 1,
                "upgrade_cost": TIER_BASE_UPGRADE_COST[1],
                "frozen": False,
                "board": [],
                "shop": [],
                "wins": 0,
                "triples": 0,
                "eliminated_round": 0,
            }
        seat_by_name = {s.info.name: s for s in self.seats}
        last_combats: list[str] = []

        def roll_tavern(tier: int) -> list[dict[str, Any]]:
            pool = [m for m in BG_MINIONS if m["tier"] <= tier]
            count = min(6, 3 + tier // 2)
            return [dict(self.rng.choice(pool)) for _ in range(count)]

        def snap(rnd: int, phase: str, cur: str | None, status: str) -> dict[str, Any]:
            return {
                "round": rnd,
                "max_rounds": max_rounds,
                "phase": phase,
                "current_player": cur,
                "players": [
                    {
                        "name": players[s.info.name]["name"],
                        "hero": players[s.info.name]["hero"]["name"],
                        "power_desc": players[s.info.name]["hero"]["power_desc"],
                        "hp": max(0, players[s.info.name]["hp"]),
                        "alive": players[s.info.name]["hp"] > 0,
                        "gold": players[s.info.name]["gold"],
                        "tier": players[s.info.name]["tier"],
                        "upgrade_cost": players[s.info.name]["upgrade_cost"],
                        "frozen": players[s.info.name]["frozen"],
                        "wins": players[s.info.name]["wins"],
                        "triples": players[s.info.name]["triples"],
                        "board": [
                            {
                                "name": m["name"],
                                "tier": m["tier"],
                                "tribe": m["tribe"],
                                "atk": m["atk"],
                                "hp": m["hp"],
                                "golden": m["golden"],
                                "kw": list(m["kw"]),
                            }
                            for m in players[s.info.name]["board"]
                        ],
                    }
                    for s in self.seats
                ],
                "combats": last_combats[-6:],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"炉石酒馆战棋 Battlegrounds（{len(self.seats)}人 / 1-6星鲍勃酒馆 / 三连发现）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, "init", None, "欢迎来到鲍勃酒馆！招募随从冲击第 1 名！"),
            },
        )

        for rnd in range(1, max_rounds + 1):
            alive_names = [s.info.name for s in self.seats if players[s.info.name]["hp"] > 0]
            if len(alive_names) <= 1:
                break

            # Recruit Phase
            for nm in alive_names:
                p = players[nm]
                p["gold"] = min(10, 2 + rnd)
                if rnd > 1 and p["tier"] < 6:
                    p["upgrade_cost"] = max(0, p["upgrade_cost"] - 1)
                if not p["frozen"] or not p["shop"]:
                    p["shop"] = roll_tavern(p["tier"])
                p["frozen"] = False
                used_hp = False

                for _act_step in range(4):
                    legal: list[dict[str, Any]] = []
                    # Buy minions (3g)
                    if p["gold"] >= 3 and len(p["board"]) < 7:
                        for i, sm in enumerate(p["shop"]):
                            same_cnt = sum(1 for m in p["board"] if m["id"] == sm["id"] and not m["golden"])
                            triple_bonus = 24.0 if same_cnt >= 2 else (8.0 if same_cnt == 1 else 0.0)
                            legal.append(
                                {
                                    "action": "buy",
                                    "index": i,
                                    "_score": 12.0 + sm["tier"] * 4.0 + sm["atk"] + triple_bonus,
                                    "_label": f"招募 {sm['name']}(★{sm['tier']} {sm['tribe']} {sm['atk']}/{sm['hp']} 3金)",
                                }
                            )
                    # Upgrade tavern
                    if p["tier"] < 6 and p["gold"] >= p["upgrade_cost"]:
                        want_up = 16.0 if (len(p["board"]) >= min(5, p["tier"] + 1) or p["upgrade_cost"] <= 4) else 7.0
                        legal.append(
                            {
                                "action": "upgrade",
                                "_score": want_up,
                                "_label": f"升本至 {p['tier']+1} 星酒馆({p['upgrade_cost']}金)",
                            }
                        )
                    # Hero power
                    h = p["hero"]
                    if not used_hp and h["power_cost"] > 0 and p["gold"] >= h["power_cost"] and (h["id"] == "gallywix" or p["board"]):
                        legal.append(
                            {
                                "action": "hero_power",
                                "_score": 14.0 if h["id"] == "gallywix" or len(p["board"]) >= 2 else 8.0,
                                "_label": f"英雄技能：{h['power_desc']}",
                            }
                        )
                    # Reroll (1g)
                    if p["gold"] >= 1:
                        legal.append({"action": "reroll", "_score": 5.0, "_label": "刷新酒馆(1金)"})
                    # Sell weakest minion if board full or need gold
                    if p["board"] and (len(p["board"]) >= 6 or p["gold"] == 2):
                        w_i = min(range(len(p["board"])), key=lambda idx: p["board"][idx]["atk"] + p["board"][idx]["hp"])
                        legal.append(
                            {
                                "action": "sell",
                                "index": w_i,
                                "_score": 6.0 if len(p["board"]) >= 7 else 2.5,
                                "_label": f"出售 {p['board'][w_i]['name']}(+1金)",
                            }
                        )
                    # Freeze
                    if p["shop"] and not p["frozen"]:
                        legal.append({"action": "freeze", "_score": 1.5, "_label": "冻结当前酒馆(0金)"})
                    legal.append({"action": "ready", "_score": 3.0 if p["gold"] < 3 else 0.5, "_label": "结束招募进入战斗"})

                    if len(legal) == 1:
                        break
                    fb = {k: v for k, v in max(legal, key=lambda x: x["_score"]).items() if not k.startswith("_")}
                    shop_s = " | ".join(f"[{i}]{m['name']}(★{m['tier']} {m['atk']}/{m['hp']} {m['desc']})" for i, m in enumerate(p["shop"]))
                    board_s = ", ".join(f"{m['name']}({m['atk']}/{m['hp']})" for m in p["board"]) or "空"
                    prompt = (
                        f"炉石酒馆战棋第 {rnd}/{max_rounds} 回合招募，你是 {nm}（{h['name']}，HP {p['hp']}，金币 {p['gold']}，酒馆 ★{p['tier']}）。\n"
                        f"鲍勃酒馆：{shop_s}\n"
                        f"己方阵容({len(p['board'])}/7)：{board_s}\n"
                        f"可选动作：" + " / ".join(a["_label"] for a in legal[:10])
                    )

                    def val_bg(act: dict[str, Any], leg: list[dict[str, Any]] = legal) -> tuple[bool, str]:
                        clean = {k: v for k, v in act.items() if not k.startswith("_")}
                        for item in leg:
                            if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                                return True, ""
                        return False, "请从当前合法酒馆操作中选择"

                    resp = await self.ask(
                        seat_by_name[nm],
                        phase="recruit",
                        prompt=prompt,
                        schema_hint='{"action": "buy", "index": 0}',
                        validator=val_bg,
                        fallback_action=fb,
                        legal_actions=legal,
                        round_no=rnd,
                    )
                    act, thought = resp.action, resp.thought
                    kind = act["action"]
                    if kind == "ready":
                        break
                    if kind == "buy":
                        sm = p["shop"].pop(act["index"])
                        p["gold"] -= 3
                        new_m = make_bg_minion(sm["id"], golden=False)
                        p["board"].append(new_m)
                        bc_note = _apply_battlecry(p["board"], new_m)
                        gold_m = merge_bg_triple(p["board"], sm["id"])
                        msg = f"🍺 {nm} 招募 {new_m['name']}({new_m['atk']}/{new_m['hp']})" + (f" [{bc_note}]" if bc_note else "")
                        if gold_m:
                            p["triples"] += 1
                            msg += f" → 🌟 金色三连 {gold_m['name']}({gold_m['atk']}/{gold_m['hp']})！"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)
                        # Triple Discover reward from min(6, tier + 1)
                        if gold_m and len(p["board"]) < 7:
                            disc_tier = min(6, p["tier"] + 1)
                            disc_pool = [m for m in BG_MINIONS if m["tier"] == disc_tier]
                            if len(disc_pool) < 3:
                                disc_pool = [m for m in BG_MINIONS if m["tier"] >= max(1, disc_tier - 1)]
                            offers = self.rng.sample(disc_pool, k=min(3, len(disc_pool)))
                            d_legal = [
                                {
                                    "action": "discover",
                                    "id": o["id"],
                                    "_score": float(o["tier"] * 5 + o["atk"] + o["hp"]),
                                    "_label": f"发现 {o['name']}(★{o['tier']} {o['tribe']} {o['atk']}/{o['hp']} {o['desc']})",
                                }
                                for o in offers
                            ]
                            d_fb = {"action": "discover", "id": offers[0]["id"]}
                            d_prompt = f"🌟 {nm} 触发三连发现（★{disc_tier} 奖励，3选1）：\n" + "\n".join(a["_label"] for a in d_legal)

                            def val_disc(a: dict[str, Any], vids: set[str] = {o["id"] for o in offers}) -> tuple[bool, str]:
                                if a.get("action") == "discover" and a.get("id") in vids:
                                    return True, ""
                                return False, "请从三连发现候选中选择"

                            d_resp = await self.ask(
                                seat_by_name[nm],
                                phase="discover",
                                prompt=d_prompt,
                                schema_hint='{"action": "discover", "id": "goldrinn"}',
                                validator=val_disc,
                                fallback_action=d_fb,
                                legal_actions=d_legal,
                                round_no=rnd,
                            )
                            d_act, d_th = d_resp.action, d_resp.thought
                            rew = make_bg_minion(d_act["id"], golden=False)
                            p["board"].append(rew)
                            _apply_battlecry(p["board"], rew)
                            dmsg = f"🎁 {nm} 三连发现获得 ★{rew['tier']} {rew['name']}({rew['atk']}/{rew['hp']})！"
                            await self.emit("action", {"message": dmsg, "state": snap(rnd, "discover", nm, dmsg)}, actor=nm, thought=d_th)
                    elif kind == "upgrade":
                        p["gold"] -= p["upgrade_cost"]
                        p["tier"] += 1
                        p["upgrade_cost"] = TIER_BASE_UPGRADE_COST.get(p["tier"], 99)
                        msg = f"⬆️ {nm} 升本至 ★{p['tier']} 酒馆！"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "reroll":
                        p["gold"] -= 1
                        p["shop"] = roll_tavern(p["tier"])
                        msg = f"🔄 {nm} 刷新鲍勃酒馆"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "sell":
                        sold = p["board"].pop(act["index"])
                        p["gold"] = min(10, p["gold"] + 1)
                        msg = f"💰 {nm} 出售 {sold['name']} (+1金)"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "freeze":
                        p["frozen"] = True
                        msg = f"❄️ {nm} 冻结了酒馆"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)
                    elif kind == "hero_power":
                        used_hp = True
                        p["gold"] -= h["power_cost"]
                        if h["id"] == "lich_king" and p["board"]:
                            if "reborn" not in p["board"][0]["kw"]:
                                p["board"][0]["kw"].append("reborn")
                            eff = f"为 {p['board'][0]['name']} 贴上【复生】"
                        elif h["id"] == "deathwing":
                            for m in p["board"]:
                                m["atk"] += 2
                            eff = "全体随从 +2 攻"
                        elif h["id"] == "curator":
                            for m in p["board"]:
                                m["atk"] += 1
                                m["hp"] += 1
                            eff = "全体随从 +1/+1"
                        elif h["id"] == "gallywix":
                            p["gold"] = min(10, p["gold"] + 2)
                            eff = "获得 +2 金币"
                        else:
                            targets = self.rng.sample(p["board"], k=min(2, len(p["board"])))
                            for m in targets:
                                m["atk"] += 2
                                m["hp"] += 2
                            eff = "随机随从 +2/+2"
                        msg = f"⚡ {nm}({h['name']})发动英雄技能：{eff}"
                        await self.emit("action", {"message": msg, "state": snap(rnd, "recruit", nm, msg)}, actor=nm, thought=thought)

            # Combat Phase
            shuffled = list(alive_names)
            self.rng.shuffle(shuffled)
            pairs: list[tuple[str, str, bool]] = []
            for i in range(0, len(shuffled) - 1, 2):
                pairs.append((shuffled[i], shuffled[i + 1], False))
            if len(shuffled) % 2 == 1:
                ghost = max(shuffled[:-1], key=lambda x: players[x]["hp"])
                pairs.append((shuffled[-1], ghost, True))

            logs: list[str] = []
            for a_nm, b_nm, is_ghost in pairs:
                pa, pb = players[a_nm], players[b_nm]
                w, star_a, star_b = simulate_bg_combat(pa["board"], pb["board"], self.rng)
                if w == "A":
                    dmg = pa["tier"] + star_a
                    pa["wins"] += 1
                    if not is_ghost:
                        pb["hp"] -= dmg
                        if pb["hp"] <= 0 and pb["eliminated_round"] == 0:
                            pb["eliminated_round"] = rnd
                        logs.append(f"⚔️ {a_nm} 血入 {b_nm} -{dmg}HP")
                    else:
                        logs.append(f"⚔️ {a_nm} 击败 {b_nm}(克总镜像)")
                elif w == "B":
                    dmg = pb["tier"] + star_b
                    pa["hp"] -= dmg
                    if pa["hp"] <= 0 and pa["eliminated_round"] == 0:
                        pa["eliminated_round"] = rnd
                    if not is_ghost:
                        pb["wins"] += 1
                        logs.append(f"⚔️ {b_nm} 血入 {a_nm} -{dmg}HP")
                    else:
                        logs.append(f"⚔️ {a_nm} 败于 {b_nm}(镜像) -{dmg}HP")
                else:
                    logs.append(f"🤝 {a_nm} 与 {b_nm} 团战打平")

            last_combats.extend(logs)
            summary_line = f"第 {rnd} 回合酒馆团战：" + " | ".join(logs)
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
            s.info.name: float(max(0, players[s.info.name]["hp"]) + players[s.info.name]["wins"] * 10 + players[s.info.name]["triples"] * 6 + (20 if s.info.name == champ else 0))
            for s in self.seats
        }
        summary = f"炉石酒馆战棋结束！🏆 {champ}（{players[champ]['hero']['name']}）成功吃鸡（HP {max(0, players[champ]['hp'])}，★{players[champ]['tier']}酒馆，{players[champ]['triples']}次三连）。"
        await self.emit("game_end", {"summary": summary, "state": snap(max_rounds, "end", champ, summary)})
        return self.make_result(
            winners=[champ],
            scores=scores,
            summary=summary,
            stats={
                "players": {
                    nm: {
                        "hero": p["hero"]["name"],
                        "hp": max(0, p["hp"]),
                        "tier": p["tier"],
                        "wins": p["wins"],
                        "triples": p["triples"],
                    }
                    for nm, p in players.items()
                }
            },
        )
