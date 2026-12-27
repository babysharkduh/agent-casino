"""Sanguosha (三国杀) deterministic engine (2-6 players): Identity mode, 12 Standard Generals, 95-card deck, circular distance & spoiler masking."""

from __future__ import annotations

from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

ROLE_LAYOUTS: dict[int, list[str]] = {
    2: ["主公", "反贼"],
    3: ["主公", "反贼", "内奸"],
    4: ["主公", "忠臣", "反贼", "内奸"],
    5: ["主公", "忠臣", "反贼", "反贼", "内奸"],
    6: ["主公", "忠臣", "反贼", "反贼", "反贼", "内奸"],
}

# 12 Classic Standard Generals with real active/triggered skills
GENERALS: list[dict[str, Any]] = [
    {"id": "guanyu", "name": "关羽", "kingdom": "蜀", "hp": 4, "skill": "武圣(红牌当杀)"},
    {"id": "zhangfei", "name": "张飞", "kingdom": "蜀", "hp": 4, "skill": "咆哮(无限出杀)"},
    {"id": "zhaoyun", "name": "赵云", "kingdom": "蜀", "hp": 4, "skill": "龙胆(杀闪互换)"},
    {"id": "zhugeliang", "name": "诸葛亮", "kingdom": "蜀", "hp": 3, "skill": "空城(0牌免杀决斗)+观星(3选2)"},
    {"id": "liubei", "name": "刘备", "kingdom": "蜀", "hp": 4, "skill": "仁德(赠牌每回合第2张回1血)"},
    {"id": "caocao", "name": "曹操", "kingdom": "魏", "hp": 4, "skill": "奸雄(收伤害牌)"},
    {"id": "simayi", "name": "司马懿", "kingdom": "魏", "hp": 3, "skill": "反馈(抽伤害来源1牌)"},
    {"id": "xiahoudun", "name": "夏侯惇", "kingdom": "魏", "hp": 4, "skill": "刚烈(判非♥弃2或掉1血)"},
    {"id": "guojia", "name": "郭嘉", "kingdom": "魏", "hp": 3, "skill": "遗计(每伤摸2牌)"},
    {"id": "sunquan", "name": "孙权", "kingdom": "吴", "hp": 4, "skill": "制衡(每回合换1-2牌)"},
    {"id": "zhouyu", "name": "周瑜", "kingdom": "吴", "hp": 3, "skill": "英姿(摸牌阶段摸3张)"},
    {"id": "lvbu", "name": "吕布", "kingdom": "群", "hp": 4, "skill": "无双(双闪/双杀)"},
]
assert len(GENERALS) == 12


def build_95_sgs_deck() -> list[dict[str, Any]]:
    """Build exact 95-card classic Sanguosha deck (basic + scrolls + equipment)."""
    suits = ("♠", "♥", "♣", "♦")
    deck: list[dict[str, Any]] = []
    cid = 0

    def add(name: str, kind: str, count: int, suit_cycle: tuple[str, ...] = suits, **extra: Any) -> None:
        nonlocal cid
        for i in range(count):
            cid += 1
            s = suit_cycle[i % len(suit_cycle)]
            deck.append(
                {
                    "cid": cid,
                    "name": name,
                    "kind": kind,
                    "suit": s,
                    "red": s in ("♥", "♦"),
                    **extra,
                }
            )

    # Basic (58)
    add("杀", "basic", 30)
    add("闪", "basic", 15, ("♥", "♦"))
    add("桃", "basic", 8, ("♥", "♦"))
    add("酒", "basic", 5, ("♠", "♣", "♦"))
    # Scrolls (28)
    add("无中生有", "scroll", 4, ("♥", "♦"))
    add("过河拆桥", "scroll", 6)
    add("顺手牵羊", "scroll", 5)
    add("决斗", "scroll", 3, ("♠", "♣", "♦"))
    add("南蛮入侵", "scroll", 3, ("♠", "♣"))
    add("万箭齐发", "scroll", 2, ("♥",))
    add("桃园结义", "scroll", 2, ("♥",))
    add("乐不思蜀", "delay", 3, ("♠", "♥", "♣"))
    # Equipment (9)
    add("诸葛连弩", "weapon", 2, ("♣", "♦"), range=1, slot="weapon")
    add("青龙偃月刀", "weapon", 1, ("♠",), range=3, slot="weapon")
    add("方天画戟", "weapon", 1, ("♦",), range=4, slot="weapon")
    add("八卦阵", "armor", 2, ("♠", "♣"), slot="armor")
    add("仁王盾", "armor", 1, ("♣",), slot="armor")
    add("赤兔", "horse_minus", 1, ("♥",), slot="horse_minus")
    add("的卢", "horse_plus", 1, ("♣",), slot="horse_plus")

    assert len(deck) == 95
    return deck


def circular_distance(alive_order: list[str], src: str, dst: str, players: dict[str, dict[str, Any]]) -> int:
    if src == dst:
        return 0
    n = len(alive_order)
    i = alive_order.index(src)
    j = alive_order.index(dst)
    base = min((j - i) % n, (i - j) % n)
    if players[src]["equip"].get("horse_minus"):
        base -= 1
    if players[dst]["equip"].get("horse_plus"):
        base += 1
    return max(1, base)


def attack_range(p: dict[str, Any]) -> int:
    w = p["equip"].get("weapon")
    return int(w.get("range", 1)) if w else 1


def can_play_as_sha(card: dict[str, Any], general_id: str) -> bool:
    if card["name"] == "杀":
        return True
    if general_id == "guanyu" and card["red"]:
        return True  # 武圣：红牌当杀
    if general_id == "zhaoyun" and card["name"] == "闪":
        return True  # 龙胆：闪当杀
    return False


def can_play_as_shan(card: dict[str, Any], general_id: str) -> bool:
    if card["name"] == "闪":
        return True
    if general_id == "zhaoyun" and card["name"] == "杀":
        return True  # 龙胆：杀当闪
    return False


class SanguoshaGame(BaseGame):
    meta = GameMeta(
        key="sanguosha",
        name="三国杀",
        en_name="Sanguosha",
        category="牌类",
        min_players=2,
        max_players=6,
        default_players=4,
        description="2-6人身份局(主/忠/反/内)+12经典标风武将真实技能+95张完整牌堆+环形距离+濒死求桃与防剧透脱敏",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        roles_pool = list(ROLE_LAYOUTS[n])
        # Seat 0 is Monarch (or randomized)
        self.rng.shuffle(roles_pool)
        picked_gens = self.rng.sample(GENERALS, n)
        deck = build_95_sgs_deck()
        self.rng.shuffle(deck)
        discard_pile: list[dict[str, Any]] = []

        def draw_one() -> dict[str, Any]:
            if not deck:
                deck.extend(discard_pile)
                discard_pile.clear()
                self.rng.shuffle(deck)
            return deck.pop(0)

        players: dict[str, dict[str, Any]] = {}
        seat_by_name = {s.info.name: s for s in self.seats}
        for i, s in enumerate(self.seats):
            role = roles_pool[i]
            g = picked_gens[i]
            max_hp = g["hp"] + (1 if (role == "主公" and n >= 3) else 0)
            players[s.info.name] = {
                "name": s.info.name,
                "role": role,
                "general": g,
                "hp": max_hp,
                "max_hp": max_hp,
                "hand": [draw_one() for _ in range(4)],
                "equip": {"weapon": None, "armor": None, "horse_minus": None, "horse_plus": None},
                "delayed": [],  # 乐不思蜀
                "alive": True,
                "drunk": False,
            }

        order = [s.info.name for s in self.seats]
        # Start with Monarch
        monarch = next(nm for nm in order if players[nm]["role"] == "主公")
        m_idx = order.index(monarch)
        order = order[m_idx:] + order[:m_idx]

        def alive_names() -> list[str]:
            return [nm for nm in order if players[nm]["alive"]]

        def check_victory() -> tuple[str, list[str]] | None:
            al = alive_names()
            if not players[monarch]["alive"]:
                if len(al) == 1 and players[al[0]]["role"] == "内奸":
                    return ("内奸独活胜利", [al[0]])
                rebels = [nm for nm in order if players[nm]["role"] == "反贼"]
                return ("反贼阵营胜利", rebels)
            hostiles = [nm for nm in al if players[nm]["role"] in ("反贼", "内奸")]
            if not hostiles:
                good = [nm for nm in order if players[nm]["role"] in ("主公", "忠臣")]
                return ("主忠阵营胜利", good)
            return None

        def snap(rnd: int, curr_name: str, status: str, reveal_all: bool = False) -> dict[str, Any]:
            p_views = []
            for nm in order:
                p = players[nm]
                is_hum = seat_by_name[nm].info.is_human
                show_role = reveal_all or p["role"] == "主公" or not p["alive"] or not self.has_human or is_hum
                show_hand = reveal_all or not self.has_human or is_hum
                p_views.append(
                    {
                        "name": nm,
                        "role": p["role"] if show_role else "暗置",
                        "general": p["general"]["name"],
                        "kingdom": p["general"]["kingdom"],
                        "skill": p["general"]["skill"],
                        "hp": p["hp"],
                        "max_hp": p["max_hp"],
                        "alive": p["alive"],
                        "hand_count": len(p["hand"]),
                        "hand": [f"{c['suit']}{c['name']}" for c in p["hand"]] if show_hand else ["🂠"] * len(p["hand"]),
                        "equip": {k: (v["name"] if v else None) for k, v in p["equip"].items()},
                        "delayed": [c["name"] for c in p["delayed"]],
                    }
                )
            return {
                "round": rnd,
                "deck_remaining": len(deck),
                "current_player": curr_name,
                "players": p_views,
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"三国杀身份局（{n}人 / 95张牌 / 12标风武将）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(1, monarch, f"主公 {monarch}({players[monarch]['general']['name']}) 亮明身份，先手出牌！"),
            },
        )

        async def handle_dying(victim_nm: str, killer_nm: str | None, rnd: int) -> None:
            vp = players[victim_nm]
            # Ask victim for 桃/酒, then other alive players for 桃 (only if holding!)
            while vp["hp"] <= 0:
                saved = False
                # Self save with 桃 or 酒
                self_saves = [i for i, c in enumerate(vp["hand"]) if c["name"] in ("桃", "酒")]
                if self_saves:
                    s_card = vp["hand"].pop(self_saves[0])
                    discard_pile.append(s_card)
                    vp["hp"] += 1
                    saved = True
                    msg = f"🍑 {victim_nm} 濒死自救，使用【{s_card['name']}】回复至 {vp['hp']} 血！"
                    await self.emit("action", {"message": msg, "state": snap(rnd, victim_nm, msg)}, actor=victim_nm)
                    continue
                # Ask allies holding 桃
                for helper_nm in alive_names():
                    if helper_nm == victim_nm:
                        continue
                    hp_cards = [i for i, c in enumerate(players[helper_nm]["hand"]) if c["name"] == "桃"]
                    if not hp_cards:
                        continue
                    same_side = (
                        (players[helper_nm]["role"] in ("主公", "忠臣") and vp["role"] in ("主公", "忠臣"))
                        or (players[helper_nm]["role"] == "反贼" and vp["role"] == "反贼")
                    )
                    resp_s = await self.ask(
                        seat_by_name[helper_nm],
                        round_no=rnd,
                        phase="save",
                        prompt=f"{victim_nm}({vp['general']['name']}) 濒死！你手握【桃】，是否出桃救援？",
                        schema_hint='{"action": "save"} 或 {"action": "pass"}',
                        fallback_action={"action": "save" if same_side else "pass"},
                        validator=lambda a: (a.get("action") in ("save", "pass"), "请选择 save 或 pass"),
                        legal_actions=[
                            {"action": "save", "_score": 40.0 if same_side else 1.0, "_label": f"🍑 出桃救 {victim_nm}"},
                            {"action": "pass", "_score": 2.0 if same_side else 30.0, "_label": "不出桃"},
                        ],
                    )
                    if resp_s.action["action"] == "save":
                        c = players[helper_nm]["hand"].pop(hp_cards[0])
                        discard_pile.append(c)
                        vp["hp"] += 1
                        saved = True
                        msg = f"🍑 {helper_nm} 出【桃】救回濒死的 {victim_nm}！"
                        await self.emit("action", {"message": msg, "state": snap(rnd, victim_nm, msg)}, actor=helper_nm, thought=resp_s.thought)
                        break
                if not saved:
                    break

            if vp["hp"] <= 0:
                vp["alive"] = False
                discard_pile.extend(vp["hand"])
                vp["hand"].clear()
                death_msg = f"💀 {victim_nm}({vp['general']['name']}) 阵亡！身份揭晓：【{vp['role']}】"
                if killer_nm and players[killer_nm]["alive"]:
                    if vp["role"] == "反贼":
                        for _ in range(3):
                            players[killer_nm]["hand"].append(draw_one())
                        death_msg += f" → 击杀反贼，{killer_nm} 奖摸 3 张牌！"
                    elif vp["role"] == "忠臣" and players[killer_nm]["role"] == "主公":
                        kp = players[killer_nm]
                        discard_pile.extend(kp["hand"])
                        kp["hand"].clear()
                        for sl in list(kp["equip"].keys()):
                            if kp["equip"][sl]:
                                discard_pile.append(kp["equip"][sl])
                                kp["equip"][sl] = None
                        death_msg += f" → 主公 {killer_nm} 误杀忠臣，弃置全部手牌与装备！"
                self.broadcast(death_msg)
                await self.emit("round_end", {"message": death_msg, "state": snap(rnd, victim_nm, death_msg)})

        async def deal_damage(src_nm: str | None, dst_nm: str, amount: int, card_used: dict[str, Any] | None, rnd: int) -> None:
            dp = players[dst_nm]
            if not dp["alive"]:
                return
            dp["hp"] -= amount
            if dp["hp"] <= 0:
                await handle_dying(dst_nm, src_nm, rnd)
            if not dp["alive"]:
                return

            gid = dp["general"]["id"]
            # 曹操【奸雄】
            if gid == "caocao" and card_used is not None:
                if card_used in discard_pile:
                    discard_pile.remove(card_used)
                dp["hand"].append(card_used)
                await self.emit("action", {"message": f"👑 曹操({dst_nm})发动【奸雄】，收入伤害牌【{card_used['name']}】！", "state": snap(rnd, dst_nm, "奸雄触发")}, actor=dst_nm)
            # 郭嘉【遗计】
            if gid == "guojia":
                for _ in range(2 * amount):
                    dp["hand"].append(draw_one())
                await self.emit("action", {"message": f"📜 郭嘉({dst_nm})发动【遗计】，摸 {2 * amount} 张牌！", "state": snap(rnd, dst_nm, "遗计触发")}, actor=dst_nm)
            # 司马懿【反馈】
            if gid == "simayi" and src_nm and players[src_nm]["alive"] and players[src_nm]["hand"]:
                stolen = players[src_nm]["hand"].pop(0)
                dp["hand"].append(stolen)
                await self.emit("action", {"message": f"⚡ 司马懿({dst_nm})发动【反馈】，从 {src_nm} 抽取 1 张手牌！", "state": snap(rnd, dst_nm, "反馈触发")}, actor=dst_nm)
            # 夏侯惇【刚烈】
            if gid == "xiahoudun" and src_nm and players[src_nm]["alive"]:
                judge = draw_one()
                discard_pile.append(judge)
                if judge["suit"] != "♥":
                    sp = players[src_nm]
                    if len(sp["hand"]) >= 2:
                        discard_pile.append(sp["hand"].pop(0))
                        discard_pile.append(sp["hand"].pop(0))
                        gmsg = f"🔥 夏侯惇({dst_nm})发动【刚烈】判定 {judge['suit']}{judge['name']}(非♥)，{src_nm} 弃置 2 张手牌！"
                        await self.emit("action", {"message": gmsg, "state": snap(rnd, dst_nm, gmsg)}, actor=dst_nm)
                    else:
                        gmsg = f"🔥 夏侯惇({dst_nm})发动【刚烈】判定 {judge['suit']}{judge['name']}(非♥)，{src_nm} 掉 1 点体力！"
                        await self.emit("action", {"message": gmsg, "state": snap(rnd, dst_nm, gmsg)}, actor=dst_nm)
                        await deal_damage(dst_nm, src_nm, 1, None, rnd)

        async def ask_shan(target_nm: str, need: int, rnd: int) -> bool:
            """Ask target to respond with `need` 闪 (auto-judging 八卦阵 first, and only prompting if target has enough 闪/龙胆)."""
            tp = players[target_nm]
            gid = tp["general"]["id"]
            remaining = need
            if tp["equip"].get("armor") and tp["equip"]["armor"]["name"] == "八卦阵":
                for _ in range(remaining):
                    j = draw_one()
                    discard_pile.append(j)
                    if j["red"]:
                        remaining -= 1
                        await self.emit("action", {"message": f"☯️ {target_nm}【八卦阵】判红({j['suit']})视为出闪！", "state": snap(rnd, target_nm, "八卦阵判红")}, actor=target_nm)
                        if remaining == 0:
                            return True
            shan_idxs = [i for i, c in enumerate(tp["hand"]) if can_play_as_shan(c, gid)]
            if len(shan_idxs) < remaining:
                return False
            resp = await self.ask(
                seat_by_name[target_nm],
                round_no=rnd,
                phase="react_shan",
                prompt=f"你受到【杀】攻击，需打出 {remaining} 张【闪】抵消（当前可用 {len(shan_idxs)} 张）。是否出闪？",
                schema_hint='{"action": "shan"} 或 {"action": "pass"}',
                fallback_action={"action": "shan"},
                validator=lambda a: (a.get("action") in ("shan", "pass"), "请选择 shan 或 pass"),
                legal_actions=[{"action": "shan", "_score": 50.0, "_label": f"🛡️ 打出 {remaining} 张闪"}, {"action": "pass", "_score": 1.0, "_label": "硬抗伤害"}],
            )
            if resp.action["action"] == "shan":
                for idx_r in reversed(shan_idxs[:remaining]):
                    discard_pile.append(tp["hand"].pop(idx_r))
                return True
            return False

        async def ask_sha(target_nm: str, need: int, reason: str, rnd: int) -> bool:
            tp = players[target_nm]
            gid = tp["general"]["id"]
            sha_idxs = [i for i, c in enumerate(tp["hand"]) if can_play_as_sha(c, gid)]
            if len(sha_idxs) < need:
                return False
            resp = await self.ask(
                seat_by_name[target_nm],
                round_no=rnd,
                phase="react_sha",
                prompt=f"{reason}，需打出 {need} 张【杀】响应（当前可用 {len(sha_idxs)} 张）。是否出杀？",
                schema_hint='{"action": "sha"} 或 {"action": "pass"}',
                fallback_action={"action": "sha"},
                validator=lambda a: (a.get("action") in ("sha", "pass"), "请选择 sha 或 pass"),
                legal_actions=[{"action": "sha", "_score": 45.0, "_label": f"⚔️ 打出 {need} 张杀"}, {"action": "pass", "_score": 1.0, "_label": "不出杀"}],
            )
            if resp.action["action"] == "sha":
                for idx_r in reversed(sha_idxs[:need]):
                    discard_pile.append(tp["hand"].pop(idx_r))
                return True
            return False

        max_rounds = int(self.options.get("rounds", 12))
        vic: tuple[str, list[str]] | None = None

        for rnd in range(1, max_rounds + 1):
            if vic:
                break
            for nm in list(order):
                p = players[nm]
                if not p["alive"]:
                    continue
                vic = check_victory()
                if vic:
                    break

                gid = p["general"]["id"]
                seat = seat_by_name[nm]
                p["drunk"] = False

                # 1. 诸葛亮【观星】3选2
                if gid == "zhugeliang":
                    peek = [draw_one() for _ in range(3)]
                    peek.sort(key=lambda c: 0 if c["name"] in ("桃", "无中生有", "杀", "闪") else 1)
                    # Put best 2 on top of deck, 3rd to bottom
                    deck.insert(0, peek[1])
                    deck.insert(0, peek[0])
                    deck.append(peek[2])
                    await self.emit("action", {"message": f"🌟 诸葛亮({nm})发动【观星】，观星3牌留优置顶！", "state": snap(rnd, nm, "观星触发")}, actor=nm)

                # 2. 判定阶段（乐不思蜀）
                skip_play = False
                if p["delayed"]:
                    d_card = p["delayed"].pop(0)
                    judge = draw_one()
                    discard_pile.extend([d_card, judge])
                    if judge["suit"] != "♥":
                        skip_play = True
                        jmsg = f"🎵 {nm}【乐不思蜀】判定 {judge['suit']}{judge['name']}(非♥)，跳过出牌阶段！"
                    else:
                        jmsg = f"🎵 {nm}【乐不思蜀】判定 {judge['suit']}{judge['name']}(♥)，天过生效无效！"
                    await self.emit("action", {"message": jmsg, "state": snap(rnd, nm, jmsg)}, actor=nm)

                # 3. 摸牌阶段（周瑜【英姿】摸3张）
                draw_cnt = 3 if gid == "zhouyu" else 2
                for _ in range(draw_cnt):
                    p["hand"].append(draw_one())
                if gid == "zhouyu":
                    await self.emit("action", {"message": f"🪭 周瑜({nm})发动【英姿】，摸 3 张牌！", "state": snap(rnd, nm, "英姿摸3")}, actor=nm)

                # 4. 出牌阶段
                if not skip_play:
                    sha_used = 0
                    zhiheng_used = False
                    rende_given = 0

                    for _ in range(6):
                        vic = check_victory()
                        if vic or not p["alive"]:
                            break
                        al = alive_names()
                        others = [x for x in al if x != nm]
                        if not others:
                            break

                        def is_enemy(t_nm: str) -> bool:
                            mr, tr = p["role"], players[t_nm]["role"]
                            if mr in ("主公", "忠臣"):
                                return tr in ("反贼", "内奸")
                            if mr == "反贼":
                                return tr in ("主公", "忠臣")
                            return True  # 内奸

                        unlimited_sha = gid == "zhangfei" or (p["equip"].get("weapon") and p["equip"]["weapon"]["name"] == "诸葛连弩")
                        legal: list[dict[str, Any]] = []

                        # 孙权【制衡】
                        if gid == "sunquan" and not zhiheng_used and p["hand"]:
                            legal.append({"action": "zhiheng", "_score": 34.0, "_label": "⚖️ 发动【制衡】(重抽1-2张)"})
                        # 刘备【仁德】
                        if gid == "liubei" and len(p["hand"]) >= 2 and rende_given < 2 and others:
                            ally = next((x for x in others if not is_enemy(x)), others[0])
                            legal.append({"action": "rende", "target": ally, "_score": 32.0 if p["hp"] < p["max_hp"] else 12.0, "_label": f"💚 发动【仁德】赠牌给 {ally}"})

                        for idx_c, c in enumerate(p["hand"]):
                            cn = c["name"]
                            if cn == "桃" and p["hp"] < p["max_hp"]:
                                legal.append({"action": "play", "index": idx_c, "_score": 60.0, "_label": "🍑 使用【桃】回1血"})
                            elif cn == "酒" and not p["drunk"]:
                                legal.append({"action": "play", "index": idx_c, "_score": 28.0, "_label": "🍶 饮【酒】(下张杀+1伤)"})
                            elif cn == "无中生有":
                                legal.append({"action": "play", "index": idx_c, "_score": 55.0, "_label": "🎴 使用【无中生有】摸2牌"})
                            elif cn == "桃园结义":
                                legal.append({"action": "play", "index": idx_c, "_score": 30.0 if p["hp"] < p["max_hp"] else 8.0, "_label": "🌸 使用【桃园结义】全场回1血"})
                            elif cn in ("南蛮入侵", "万箭齐发"):
                                legal.append({"action": "play", "index": idx_c, "_score": 44.0, "_label": f"🏹 使用【{cn}】全场AOE"})
                            elif c["kind"] in ("weapon", "armor", "horse_minus", "horse_plus"):
                                legal.append({"action": "play", "index": idx_c, "_score": 38.0, "_label": f"🛡️ 装备【{cn}】"})
                            elif cn in ("过河拆桥", "顺手牵羊", "决斗", "乐不思蜀"):
                                for tgt in others:
                                    dist = circular_distance(al, nm, tgt, players)
                                    if cn == "顺手牵羊" and dist > 1:
                                        continue
                                    if cn in ("过河拆桥", "顺手牵羊") and not players[tgt]["hand"]:
                                        continue
                                    if cn == "决斗" and players[tgt]["general"]["id"] == "zhugeliang" and not players[tgt]["hand"]:
                                        continue  # 空城免疫决斗
                                    if cn == "乐不思蜀" and players[tgt]["delayed"]:
                                        continue
                                    sc = 40.0 if is_enemy(tgt) else 4.0
                                    legal.append({"action": "play", "index": idx_c, "target": tgt, "_score": sc, "_label": f"📜 对 {tgt} 使用【{cn}】"})
                            elif can_play_as_sha(c, gid) and (unlimited_sha or sha_used == 0):
                                rng = attack_range(p)
                                for tgt in others:
                                    dist = circular_distance(al, nm, tgt, players)
                                    if dist > rng:
                                        continue
                                    if players[tgt]["general"]["id"] == "zhugeliang" and not players[tgt]["hand"]:
                                        continue  # 空城免疫杀
                                    if players[tgt]["equip"].get("armor") and players[tgt]["equip"]["armor"]["name"] == "仁王盾" and not c["red"]:
                                        continue  # 仁王盾免黑杀
                                    sc = (46.0 if is_enemy(tgt) else 3.0) + (8.0 if p["drunk"] else 0.0)
                                    lbl = f"⚔️ 对 {tgt} 出【杀】" + ("(武圣)" if cn != "杀" and gid == "guanyu" else ("(龙胆)" if cn != "杀" and gid == "zhaoyun" else ""))
                                    legal.append({"action": "play", "index": idx_c, "target": tgt, "_score": sc, "_label": lbl})

                        legal.append({"action": "end", "_score": 5.0, "_label": "结束出牌阶段"})
                        if len(legal) == 1:
                            break
                        # Keep menu concise for LLM/Web
                        legal.sort(key=lambda x: x["_score"], reverse=True)
                        legal_show = legal[:12]
                        if not any(a["action"] == "end" for a in legal_show):
                            legal_show.append({"action": "end", "_score": 5.0, "_label": "结束出牌阶段"})
                        fb = {k: v for k, v in legal_show[0].items() if not k.startswith("_")}
                        hand_desc = [f"{i}:{c['suit']}{c['name']}" for i, c in enumerate(p["hand"])]
                        prompt = (
                            f"三国杀第 {rnd} 轮，你是 {nm}（{p['general']['name']} · {p['role']} · {p['hp']}/{p['max_hp']}血 · {p['general']['skill']}）。\n"
                            f"手牌：{hand_desc}\n"
                            f"可选动作：\n" + "\n".join(f"- {a['_label']}" for a in legal_show[:10])
                        )

                        def validate_sgs(a: dict[str, Any], leg: list[dict[str, Any]] = legal_show) -> tuple[bool, str]:
                            clean = {k: v for k, v in a.items() if not k.startswith("_")}
                            for item in leg:
                                if clean == {k: v for k, v in item.items() if not k.startswith("_")}:
                                    return True, ""
                            return False, "请选择合法出牌动作"

                        resp = await self.ask(
                            seat,
                            round_no=rnd,
                            phase="play",
                            prompt=prompt,
                            schema_hint='{"action": "play", "index": 0, "target": "Bot-2"} 或 {"action": "end"}',
                            fallback_action=fb,
                            validator=validate_sgs,
                            legal_actions=legal_show,
                        )
                        act = resp.action["action"]
                        if act == "end":
                            break
                        if act == "zhiheng":
                            zhiheng_used = True
                            cnt_z = min(2, len(p["hand"]))
                            for _ in range(cnt_z):
                                discard_pile.append(p["hand"].pop(0))
                            for _ in range(cnt_z):
                                p["hand"].append(draw_one())
                            msg = f"⚖️ 孙权({nm})发动【制衡】，置换 {cnt_z} 张手牌！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            continue
                        if act == "rende":
                            tgt = resp.action["target"]
                            given = p["hand"].pop(0)
                            players[tgt]["hand"].append(given)
                            rende_given += 1
                            heal_note = ""
                            if rende_given == 2 and p["hp"] < p["max_hp"]:
                                p["hp"] += 1
                                heal_note = "（第2张仁德回1血！）"
                            msg = f"💚 刘备({nm})发动【仁德】赠牌给 {tgt}{heal_note}"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            continue

                        card = p["hand"].pop(int(resp.action["index"]))
                        cn = card["name"]
                        if card["kind"] in ("weapon", "armor", "horse_minus", "horse_plus"):
                            slot = card["slot"]
                            if p["equip"][slot]:
                                discard_pile.append(p["equip"][slot])
                            p["equip"][slot] = card
                            msg = f"🛡️ {nm} 装备【{cn}】"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            continue

                        if cn == "桃":
                            discard_pile.append(card)
                            p["hp"] = min(p["max_hp"], p["hp"] + 1)
                            msg = f"🍑 {nm} 使用【桃】，体力恢复至 {p['hp']}/{p['max_hp']}"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "酒":
                            discard_pile.append(card)
                            p["drunk"] = True
                            msg = f"🍶 {nm} 饮【酒】，下一张【杀】伤害 +1！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "无中生有":
                            discard_pile.append(card)
                            p["hand"].extend([draw_one(), draw_one()])
                            msg = f"🎴 {nm} 使用【无中生有】，摸 2 张牌！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "桃园结义":
                            discard_pile.append(card)
                            for x in alive_names():
                                if players[x]["hp"] < players[x]["max_hp"]:
                                    players[x]["hp"] += 1
                            msg = f"🌸 {nm} 使用【桃园结义】，全场受伤角色各回 1 血！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "过河拆桥":
                            discard_pile.append(card)
                            tgt = resp.action["target"]
                            if players[tgt]["hand"]:
                                lost = players[tgt]["hand"].pop(0)
                                discard_pile.append(lost)
                            msg = f"💥 {nm} 对 {tgt} 使用【过河拆桥】，弃置其 1 张牌！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "顺手牵羊":
                            discard_pile.append(card)
                            tgt = resp.action["target"]
                            if players[tgt]["hand"]:
                                p["hand"].append(players[tgt]["hand"].pop(0))
                            msg = f"🤏 {nm} 对 {tgt} 使用【顺手牵羊】，顺走 1 张牌！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn == "乐不思蜀":
                            tgt = resp.action["target"]
                            players[tgt]["delayed"].append(card)
                            msg = f"🎵 {nm} 对 {tgt} 贴上【乐不思蜀】！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                        elif cn in ("南蛮入侵", "万箭齐发"):
                            discard_pile.append(card)
                            msg = f"🏹 {nm} 发动全场锦囊【{cn}】！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            for tgt in [x for x in alive_names() if x != nm]:
                                ok_def = await (ask_sha(tgt, 1, f"{nm} 的南蛮入侵", rnd) if cn == "南蛮入侵" else ask_shan(tgt, 1, rnd))
                                if not ok_def:
                                    await deal_damage(nm, tgt, 1, card, rnd)
                        elif cn == "决斗":
                            discard_pile.append(card)
                            tgt = resp.action["target"]
                            msg = f"⚔️ {nm} 向 {tgt} 发起【决斗】！"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            turn_d = tgt
                            other_d = nm
                            while True:
                                need_s = 2 if (other_d == nm and gid == "lvbu") else 1
                                if await ask_sha(turn_d, need_s, f"决斗中({other_d}出招)", rnd):
                                    turn_d, other_d = other_d, turn_d
                                else:
                                    await deal_damage(other_d, turn_d, 1, card, rnd)
                                    break
                        else:
                            # 杀 (including 武圣 / 龙胆)
                            discard_pile.append(card)
                            sha_used += 1
                            tgt = resp.action["target"]
                            dmg = 2 if p["drunk"] else 1
                            p["drunk"] = False
                            need_shan = 2 if gid == "lvbu" else 1
                            ws_tag = "（无双需双闪!）" if need_shan == 2 else ""
                            msg = f"⚔️ {nm}({p['general']['name']}) 对 {tgt} 出【杀】({dmg}伤){ws_tag}"
                            await self.emit("action", {"message": msg, "state": snap(rnd, nm, msg)}, actor=nm, thought=resp.thought)
                            dodged = await ask_shan(tgt, need_shan, rnd)
                            if not dodged:
                                await deal_damage(nm, tgt, dmg, card, rnd)

                # 5. 弃牌阶段（手牌上限 = 当前体力）
                if p["alive"]:
                    while len(p["hand"]) > max(0, p["hp"]):
                        discard_pile.append(p["hand"].pop())

                vic = check_victory()
                if vic:
                    break

        if vic is None:
            # Score tiebreak by surviving HP + faction advantage
            al = alive_names()
            if players[monarch]["alive"]:
                vic = ("主忠阵营判定胜", [nm for nm in order if players[nm]["role"] in ("主公", "忠臣")])
            else:
                vic = ("反贼阵营判定胜", [nm for nm in order if players[nm]["role"] == "反贼"])

        win_title, winners = vic
        scores = {nm: (10.0 if nm in winners else 0.0) + (players[nm]["hp"] if players[nm]["alive"] else 0.0) for nm in order}
        role_desc = "，".join(f"{nm}[{players[nm]['general']['name']}/{players[nm]['role']}]" for nm in order)
        summary = f"三国杀结束！【{win_title}】（{', '.join(winners)}）。全员身份：{role_desc}。"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(max_rounds, "", summary, reveal_all=True)})
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={
                "victory": win_title,
                "deck_size": 95,
                "generals": {nm: players[nm]["general"]["name"] for nm in order},
                "roles": {nm: players[nm]["role"] for nm in order},
            },
        )
