"""Werewolf (精简版狼人杀) engine: Day-1 Sheriff Election (1.5x vote + ⭐ badge) & rolling daily summary."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

ROLE_ZH = {
    "wolf": "狼人",
    "seer": "预言家",
    "witch": "女巫",
    "villager": "平民",
}


def assign_roles(n: int) -> list[str]:
    if n == 5:
        return ["wolf", "seer", "witch", "villager", "villager"]
    if n == 6:
        return ["wolf", "wolf", "seer", "witch", "villager", "villager"]
    if n == 7:
        return ["wolf", "wolf", "seer", "witch", "villager", "villager", "villager"]
    return ["wolf", "wolf", "wolf", "seer", "witch", "villager", "villager", "villager"][:n]


class WerewolfGame(BaseGame):
    meta = GameMeta(
        key="werewolf",
        name="狼人杀",
        en_name="Werewolf",
        category="社交推理",
        min_players=5,
        max_players=8,
        default_players=6,
        description="默认6人(2狼1预1巫2民)，含第1天警长竞选(1.5票+⭐徽章)、每日滚动摘要、密聊/查验/解毒药与遗言",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        role_pool = assign_roles(n)
        self.rng.shuffle(role_pool)
        roles = {self.seats[i].info.name: role_pool[i] for i in range(n)}
        seat_by_name = {s.info.name: s for s in self.seats}

        alive = [s.info.name for s in self.seats]
        dead: list[dict[str, Any]] = []
        witch_has_save = True
        witch_has_poison = True
        sheriff: str | None = None
        seer_notes: list[str] = []
        speech_log: list[dict[str, Any]] = []
        rolling_summary: list[str] = []

        def check_winner() -> str | None:
            w = [p for p in alive if roles[p] == "wolf"]
            g = [p for p in alive if roles[p] != "wolf"]
            if not w:
                return "好人阵营"
            if len(w) >= len(g):
                return "狼人阵营"
            return None

        def snap(day: int, phase: str, status: str, reveal_all: bool = False) -> dict[str, Any]:
            vis_roles = {}
            for s in self.seats:
                nm = s.info.name
                if reveal_all or not self.has_human or s.info.is_human:
                    vis_roles[nm] = ROLE_ZH[roles[nm]]
                else:
                    vis_roles[nm] = "未知"
            return {
                "day": day,
                "phase": phase,
                "alive": list(alive),
                "dead": list(dead),
                "sheriff": sheriff,
                "roles": vis_roles,
                "witch_potions": {"save": witch_has_save, "poison": witch_has_poison} if (reveal_all or not self.has_human) else {},
                "speeches": speech_log[-14:],
                "rolling_summary": list(rolling_summary[-6:]),
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"精简版狼人杀（{n}人局 · 含首日警长竞选）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(0, "init", "天黑请闭眼，身份已秘密发放"),
            },
        )

        wolves_all = [nm for nm, r in roles.items() if r == "wolf"]
        for s in self.seats:
            nm = s.info.name
            extra = f"，你的狼队友是：{', '.join(w for w in wolves_all if w != nm) or '无'}" if roles[nm] == "wolf" else ""
            s.notify(f"你的秘密身份是：【{ROLE_ZH[roles[nm]]}】{extra}")

        winner_side: str | None = None
        day = 0

        while day < 8 and winner_side is None:
            day += 1
            summary_ctx = "；".join(rolling_summary[-4:]) if rolling_summary else "首夜尚无历史摘要"
            await self.emit("phase", {"message": f"🌙 第 {day} 夜降临，天黑请闭眼", "state": snap(day, "night", f"第 {day} 夜")})

            alive_wolves = [p for p in alive if roles[p] == "wolf"]
            non_wolves = [p for p in alive if roles[p] != "wolf"]

            # 1. Wolves secret chat & kill
            wolf_chat_lines: list[str] = []
            for w_name in alive_wolves:
                w_seat = seat_by_name[w_name]
                resp = await self.ask(
                    w_seat,
                    round_no=day,
                    phase="wolf_chat",
                    prompt=(
                        f"第 {day} 夜【狼人密聊】，你是狼人 {w_name}。历史摘要：{summary_ctx}\n"
                        f"存活狼人：{alive_wolves}，可刀目标：{non_wolves}。\n"
                        f"队友密聊：\n" + ("\n".join(wolf_chat_lines) or "（你先发言）")
                    ),
                    schema_hint='{"message": "今晚刀谁比较合适？"}',
                    fallback_action={"message": f"建议今晚刀 {non_wolves[0]}。"},
                    validator=lambda a: (bool(str(a.get("message", "")).strip()), "message 不能为空"),
                    context={"role": "狼人", "alive_names": non_wolves},
                )
                msg = str(resp.action["message"]).strip()
                wolf_chat_lines.append(f"{w_name}: {msg}")
                speech_log.append({"day": day, "phase": "wolf_chat", "player": w_name, "text": f"[狼人密聊] {msg}"})
                for other_w in alive_wolves:
                    if other_w != w_name:
                        seat_by_name[other_w].notify(f"[第{day}夜狼人密聊] {w_name}: {msg}")

            wolf_votes: list[str] = []
            for w_name in alive_wolves:
                w_seat = seat_by_name[w_name]
                resp = await self.ask(
                    w_seat,
                    round_no=day,
                    phase="wolf_kill",
                    prompt=f"第 {day} 夜【狼人落刀】，请从 {non_wolves} 中选择击杀目标。",
                    schema_hint=f'{{"target": "{non_wolves[0]}"}}',
                    fallback_action={"target": non_wolves[0]},
                    validator=lambda a, ts=non_wolves: (str(a.get("target", "")).strip() in ts, f"target 必须在 {ts} 中"),
                    legal_actions=[{"target": t} for t in non_wolves],
                )
                wolf_votes.append(str(resp.action["target"]).strip())
            killed_target = Counter(wolf_votes).most_common(1)[0][0] if wolf_votes else None

            # 2. Seer check
            seer_alive = [p for p in alive if roles[p] == "seer"]
            if seer_alive:
                s_name = seer_alive[0]
                s_seat = seat_by_name[s_name]
                cands = [p for p in alive if p != s_name]
                resp = await self.ask(
                    s_seat,
                    round_no=day,
                    phase="seer_check",
                    prompt=f"第 {day} 夜【预言家查验】，历史查验：{seer_notes}。请选择目标：{cands}",
                    schema_hint=f'{{"target": "{cands[0]}"}}',
                    fallback_action={"target": cands[0]},
                    validator=lambda a, ts=cands: (str(a.get("target", "")).strip() in ts, f"target 必须在 {ts} 中"),
                    legal_actions=[{"target": t} for t in cands],
                )
                chk = str(resp.action["target"]).strip()
                res_zh = "狼人" if roles[chk] == "wolf" else "好人"
                note = f"第{day}夜查验 {chk} = {res_zh}"
                seer_notes.append(note)
                s_seat.notify(f"[预言家查验结果] {note}")

            # 3. Witch save / poison
            saved = False
            poisoned_target: str | None = None
            witch_alive = [p for p in alive if roles[p] == "witch"]
            if witch_alive and (witch_has_save or witch_has_poison):
                wt_name = witch_alive[0]
                wt_seat = seat_by_name[wt_name]
                w_legal: list[dict[str, Any]] = [{"action": "none"}]
                if witch_has_save and killed_target:
                    w_legal.append({"action": "save"})
                if witch_has_poison:
                    for t in alive:
                        if t != wt_name:
                            w_legal.append({"action": "poison", "target": t})
                info_kill = f"今晚被刀的是 {killed_target}" if (witch_has_save and killed_target) else "你已无解药"
                resp = await self.ask(
                    wt_seat,
                    round_no=day,
                    phase="witch_action",
                    prompt=f"第 {day} 夜【女巫行动】，{info_kill}。解药:{'有' if witch_has_save else '无'} 毒药:{'有' if witch_has_poison else '无'}。",
                    schema_hint='{"action": "save"} 或 {"action": "poison", "target": "Bot-2"} 或 {"action": "none"}',
                    fallback_action={"action": "save" if (witch_has_save and killed_target and day == 1) else "none"},
                    validator=lambda a: (str(a.get("action", "none")).lower() in ("none", "save", "poison"), "action 必须是 none/save/poison"),
                    legal_actions=w_legal,
                )
                w_act = str(resp.action.get("action", "none")).lower()
                if w_act == "save" and witch_has_save and killed_target:
                    saved = True
                    witch_has_save = False
                elif w_act == "poison" and witch_has_poison:
                    pt = str(resp.action.get("target", "")).strip()
                    if pt in alive and pt != wt_name:
                        poisoned_target = pt
                        witch_has_poison = False

            night_deaths: list[str] = []
            if killed_target and not saved and killed_target in alive:
                night_deaths.append(killed_target)
            if poisoned_target and poisoned_target in alive and poisoned_target not in night_deaths:
                night_deaths.append(poisoned_target)

            for d_name in night_deaths:
                alive.remove(d_name)
                if d_name == sheriff:
                    sheriff = None
                dead.append({"day": day, "player": d_name, "cause": "夜亡", "role": ROLE_ZH[roles[d_name]]})

            dawn_msg = (
                f"☀️ 第 {day} 天天亮：昨晚是平安夜！"
                if not night_deaths
                else f"☀️ 第 {day} 天天亮：昨晚出局的玩家是 {', '.join(night_deaths)}。"
            )
            self.broadcast(dawn_msg)
            await self.emit("phase", {"message": dawn_msg, "state": snap(day, "day", dawn_msg)})

            # Day 1 Sheriff Election (警长竞选 -> 1.5x vote weight & ⭐ badge)
            if day == 1 and len(alive) >= 3:
                candidates: list[str] = []
                for p_name in list(alive):
                    p_seat = seat_by_name[p_name]
                    resp_run = await self.ask(
                        p_seat,
                        round_no=1,
                        phase="sheriff_run",
                        prompt=f"第 1 天【警长竞选报名】，你是 {p_name}（{ROLE_ZH[roles[p_name]]}）。警长拥有 1.5 票放逐权重！是否上警？",
                        schema_hint='{"run": true} 或 {"run": false}',
                        fallback_action={"run": roles[p_name] in ("seer", "wolf")},
                        validator=lambda a: (isinstance(a.get("run"), bool), "run 必须为布尔值 true/false"),
                        legal_actions=[{"run": True, "_label": "⭐ 上警竞选"}, {"run": False, "_label": "不上警"}],
                    )
                    if resp_run.action.get("run"):
                        candidates.append(p_name)
                if not candidates:
                    candidates = alive[:2]

                for c_name in candidates:
                    c_seat = seat_by_name[c_name]
                    resp_sp = await self.ask(
                        c_seat,
                        round_no=1,
                        phase="sheriff_speech",
                        prompt=f"第 1 天【警上发言】，你是竞选人 {c_name}，请简短拉票发言。",
                        schema_hint='{"message": "我带队找狼，请把警徽投给我！"}',
                        fallback_action={"message": "请把警徽投给我，我来带队分析局势！"},
                        validator=lambda a: (bool(str(a.get("message", "")).strip()), "message 不能为空"),
                        context={"role": ROLE_ZH[roles[c_name]], "alive_names": [x for x in alive if x != c_name]},
                    )
                    txt = str(resp_sp.action["message"]).strip()
                    speech_log.append({"day": 1, "phase": "sheriff_speech", "player": c_name, "text": f"[警上发言] {txt}"})
                    await self.emit("chat", {"message": f"⭐ {c_name} 警上发言：「{txt}」", "state": snap(1, "sheriff_speech", f"{c_name} 警上拉票")}, actor=c_name, thought=resp_sp.thought)

                if len(candidates) == 1:
                    sheriff = candidates[0]
                else:
                    voters = [p for p in alive if p not in candidates] or list(alive)
                    sh_votes: dict[str, str] = {}
                    for v_name in voters:
                        v_seat = seat_by_name[v_name]
                        c_opts = [c for c in candidates if c != v_name] or list(candidates)
                        resp_sv = await self.ask(
                            v_seat,
                            round_no=1,
                            phase="sheriff_vote",
                            prompt=f"第 1 天【警长投票】，请从警上候选人 {c_opts} 中选出警长。",
                            schema_hint=f'{{"target": "{c_opts[0]}"}}',
                            fallback_action={"target": c_opts[0]},
                            validator=lambda a, cs=c_opts: (str(a.get("target", "")).strip() in cs, f"target 必须在 {cs} 中"),
                            legal_actions=[{"target": c} for c in c_opts],
                        )
                        sh_votes[v_name] = str(resp_sv.action["target"]).strip()
                    tally_sh = Counter(sh_votes.values())
                    top_sh = max(tally_sh.values())
                    sheriff = self.rng.choice([c for c, cnt in tally_sh.items() if cnt == top_sh])

                sh_msg = f"⭐ 警长竞选结果：{sheriff} 当选警长（放逐投票享 1.5 票权重）！"
                self.broadcast(sh_msg)
                rolling_summary.append(f"第1天警长：{sheriff}⭐")
                await self.emit("phase", {"message": sh_msg, "state": snap(1, "sheriff_elected", sh_msg)})

            if day == 1 and night_deaths:
                for d_name in night_deaths:
                    d_seat = seat_by_name[d_name]
                    resp_lw = await self.ask(
                        d_seat,
                        round_no=day,
                        phase="last_words",
                        prompt=f"你是首夜出局玩家 {d_name}（{ROLE_ZH[roles[d_name]]}），请发表遗言。",
                        schema_hint='{"message": "我是好人，大家加油！"}',
                        fallback_action={"message": "大家注意观察发言，找出狼人！"},
                        context={"role": ROLE_ZH[roles[d_name]], "alive_names": alive},
                    )
                    lw = str(resp_lw.action.get("message", "")).strip()
                    speech_log.append({"day": day, "phase": "last_words", "player": d_name, "text": f"[遗言] {lw}"})
                    self.broadcast(f"[遗言] {d_name}：「{lw}」")
                    await self.emit("chat", {"message": f"🕯️ {d_name} 遗言：「{lw}」", "state": snap(day, "last_words", f"{d_name} 遗言")}, actor=d_name, thought=resp_lw.thought)

            winner_side = check_winner()
            if winner_side:
                break

            # Day speeches (using rolling summary to keep context compact)
            day_speeches: list[str] = []
            for p_name in list(alive):
                p_seat = seat_by_name[p_name]
                sh_tag = " ⭐警长" if p_name == sheriff else ""
                resp = await self.ask(
                    p_seat,
                    round_no=day,
                    phase="day_speech",
                    prompt=(
                        f"第 {day} 天【白天发言】，你是 {p_name}{sh_tag}（秘密身份：{ROLE_ZH[roles[p_name]]}）。\n"
                        f"前情摘要：{summary_ctx} | 警长：{sheriff or '无'} | 存活：{alive}\n"
                        f"今日已有发言：\n" + ("\n".join(day_speeches) or "（你第一个发言）")
                    ),
                    schema_hint='{"message": "我分析昨晚的局势..."}',
                    fallback_action={"message": "我先听听大家的发言再决定投票。"},
                    validator=lambda a: (bool(str(a.get("message", "")).strip()), "message 不能为空"),
                    context={"role": ROLE_ZH[roles[p_name]], "alive_names": [x for x in alive if x != p_name]},
                )
                txt = str(resp.action["message"]).strip()
                day_speeches.append(f"{p_name}: {txt}")
                speech_log.append({"day": day, "phase": "day_speech", "player": p_name, "text": txt})
                self.broadcast(f"第 {day} 天发言 - {p_name}：「{txt}」", exclude={p_seat.info.player_id})
                await self.emit("chat", {"message": f"🗣️ {p_name}{sh_tag}：「{txt}」", "state": snap(day, "day_speech", f"{p_name} 发言")}, actor=p_name, thought=resp.thought)

            # Day voting (Sheriff has 1.5x vote weight!)
            votes: dict[str, str] = {}
            weighted_tally: dict[str, float] = {}
            for p_name in list(alive):
                p_seat = seat_by_name[p_name]
                cands = [x for x in alive if x != p_name]
                resp = await self.ask(
                    p_seat,
                    round_no=day,
                    phase="vote",
                    prompt=f"第 {day} 天【放逐投票】，你是 {p_name}。请从 {cands} 中投出放逐对象。",
                    schema_hint=f'{{"target": "{cands[0]}"}}',
                    fallback_action={"target": cands[0]},
                    validator=lambda a, ts=cands: (str(a.get("target", "")).strip() in ts, f"target 必须在 {ts} 中"),
                    legal_actions=[{"target": t} for t in cands],
                )
                tgt = str(resp.action["target"]).strip()
                weight = 1.5 if p_name == sheriff else 1.0
                votes[p_name] = tgt
                weighted_tally[tgt] = weighted_tally.get(tgt, 0.0) + weight
                w_tag = "(1.5票⭐)" if weight > 1.0 else ""
                await self.emit("action", {"message": f"🗳️ {p_name}{w_tag} 投给了 {tgt}", "state": snap(day, "vote", f"{p_name} -> {tgt}")}, actor=p_name, thought=resp.thought)

            max_v = max(weighted_tally.values())
            exiled = self.rng.choice([p for p, c in weighted_tally.items() if c == max_v])
            alive.remove(exiled)
            if exiled == sheriff:
                sheriff = None
            dead.append({"day": day, "player": exiled, "cause": "放逐", "role": ROLE_ZH[roles[exiled]]})
            exile_msg = f"⚖️ 第 {day} 天公投放逐：{exiled}（{max_v:.1f}票）出局！"
            self.broadcast(exile_msg)
            rolling_summary.append(
                f"第{day}天：夜亡={'/'.join(night_deaths) or '平安夜'}，公投放逐={exiled}({max_v:.1f}票)"
            )
            await self.emit("round_end", {"message": exile_msg, "votes": votes, "weighted_tally": weighted_tally, "state": snap(day, "exile", exile_msg)})

            ex_seat = seat_by_name[exiled]
            resp_lw = await self.ask(
                ex_seat,
                round_no=day,
                phase="last_words",
                prompt=f"你被公投放逐了（{exiled}，{ROLE_ZH[roles[exiled]]}），请发表遗言。",
                schema_hint='{"message": "好人们别被带偏了！"}',
                fallback_action={"message": "我的遗言已毕，祝大家好运。"},
                context={"role": ROLE_ZH[roles[exiled]], "alive_names": alive},
            )
            lw = str(resp_lw.action.get("message", "")).strip()
            speech_log.append({"day": day, "phase": "last_words", "player": exiled, "text": f"[遗言] {lw}"})
            self.broadcast(f"[遗言] {exiled}：「{lw}」")
            await self.emit("chat", {"message": f"🕯️ {exiled} 遗言：「{lw}」", "state": snap(day, "last_words", f"{exiled} 发表遗言")}, actor=exiled, thought=resp_lw.thought)

            winner_side = check_winner()

        winner_side = winner_side or "好人阵营"
        is_wolf_win = winner_side == "狼人阵营"
        winners = [s.info.name for s in self.seats if (roles[s.info.name] == "wolf") == is_wolf_win]
        scores = {s.info.name: (1.0 if s.info.name in winners else 0.0) for s in self.seats}
        role_summary = "，".join(f"{nm}({ROLE_ZH[r]})" for nm, r in roles.items())
        summary = f"狼人杀结束！【{winner_side}】获胜（{', '.join(winners)}）！全员身份：{role_summary}。"
        await self.emit(
            "game_end",
            {"winners": winners, "scores": scores, "summary": summary, "state": snap(day, "done", summary, reveal_all=True)},
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={
                "days": day,
                "winner_side": winner_side,
                "rolling_summary": rolling_summary,
                "roles": {k: ROLE_ZH[v] for k, v in roles.items()},
            },
        )
