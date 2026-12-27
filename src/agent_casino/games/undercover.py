"""Who is the Undercover (谁是卧底) deterministic engine with 20 Chinese word pairs."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

WORD_PAIRS: list[tuple[str, str]] = [
    ("咖啡", "奶茶"),
    ("微信", "QQ"),
    ("苹果", "梨子"),
    ("火锅", "麻辣烫"),
    ("公交车", "地铁"),
    ("吉他", "尤克里里"),
    ("可乐", "雪碧"),
    ("包饺子", "煮汤圆"),
    ("羽绒服", "棉袄"),
    ("篮球", "排球"),
    ("台灯", "手电筒"),
    ("豆浆", "牛奶"),
    ("西瓜", "哈密瓜"),
    ("牙刷", "牙膏"),
    ("电影院", "剧院"),
    ("键盘", "鼠标"),
    ("狮子", "老虎"),
    ("笔记本", "平板电脑"),
    ("粽子", "月饼"),
    ("自行车", "电动车"),
]


class UndercoverGame(BaseGame):
    meta = GameMeta(
        key="undercover",
        name="谁是卧底",
        en_name="Who is Undercover",
        category="社交推理",
        min_players=3,
        max_players=8,
        default_players=5,
        description="内置 20 组中文词对，私密发词、线索发言与公投淘汰",
    )

    async def play(self) -> GameResult:
        n = len(self.seats)
        pair = self.rng.choice(WORD_PAIRS)
        if self.rng.random() < 0.5:
            civilian_word, undercover_word = pair
        else:
            undercover_word, civilian_word = pair

        num_undercover = 2 if n >= 7 else 1
        uc_indices = set(self.rng.sample(range(n), num_undercover))
        words = {
            self.seats[i].info.name: (undercover_word if i in uc_indices else civilian_word)
            for i in range(n)
        }
        roles = {
            self.seats[i].info.name: ("卧底" if i in uc_indices else "平民")
            for i in range(n)
        }
        alive = [s.info.name for s in self.seats]
        eliminated: list[dict[str, Any]] = []
        clues_log: list[dict[str, Any]] = []

        def snap(rnd: int, phase: str, status: str, reveal_all: bool = False) -> dict[str, Any]:
            vis_words = {}
            for s in self.seats:
                nm = s.info.name
                if reveal_all or not self.has_human or s.info.is_human:
                    vis_words[nm] = words[nm]
                else:
                    vis_words[nm] = "???"
            return {
                "round": rnd,
                "phase": phase,
                "alive": list(alive),
                "eliminated": list(eliminated),
                "words": vis_words,
                "roles": dict(roles) if (reveal_all or not self.has_human) else {},
                "clues": clues_log[-n * 2 :],
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"谁是卧底（{n}人局 / {num_undercover}卧底）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(0, "deal", "私密发词完成，准备第一轮描述"),
            },
        )

        winners_side = "平民"
        rnd = 0
        while rnd < n + 2:
            rnd += 1
            round_clues: list[str] = []
            for seat in self.seats:
                nm = seat.info.name
                if nm not in alive:
                    continue
                my_word = words[nm]
                prompt = (
                    f"谁是卧底第 {rnd} 轮【线索描述】，你是 {nm}。\n"
                    f"你的秘密词语是：【{my_word}】\n"
                    f"存活玩家：{', '.join(alive)}\n"
                    f"本轮已有发言：\n" + ("\n".join(round_clues) if round_clues else "（你是本轮第一位发言）") + "\n"
                    f"请用一句话描述你的词语，不能直接说出词语本身。"
                )
                resp = await self.ask(
                    seat,
                    round_no=rnd,
                    phase="clue",
                    prompt=prompt,
                    schema_hint='{"clue": "平时很多人早上都会来一杯"}',
                    fallback_action={"clue": "这是日常生活中非常常见的一样事物。"},
                    validator=lambda a, w=my_word: (
                        bool(str(a.get("clue", "")).strip()) and w not in str(a.get("clue", "")),
                        f"线索不能为空且不能直接包含词语「{w}」",
                    ),
                    context={
                        "word": my_word,
                        "clue_templates": [
                            "它很常见，大家平时经常会接触到。",
                            "这东西和它的近亲经常被拿来做对比。",
                            "很多人对它都有自己偏好的款式或口味。",
                            "出门或者在家都挺容易见到它。",
                        ],
                    },
                )
                clue = str(resp.action["clue"]).strip()
                round_clues.append(f"{nm}: {clue}")
                clues_log.append({"round": rnd, "player": nm, "clue": clue})
                self.broadcast(f"第 {rnd} 轮描述 - {nm}：「{clue}」", exclude={seat.info.player_id})
                await self.emit(
                    "chat",
                    {"message": f"🗣️ {nm}：「{clue}」", "state": snap(rnd, "clue", f"{nm} 发表线索")},
                    actor=nm,
                    thought=resp.thought,
                )

            # Voting phase
            votes: dict[str, str] = {}
            for seat in self.seats:
                nm = seat.info.name
                if nm not in alive:
                    continue
                targets = [x for x in alive if x != nm]
                prompt = (
                    f"谁是卧底第 {rnd} 轮【投票阶段】，你是 {nm}（你的词：{words[nm]}）。\n"
                    f"本轮所有线索：\n" + "\n".join(round_clues) + "\n"
                    f"请从 {targets} 中投出你最怀疑的卧底。"
                )
                resp = await self.ask(
                    seat,
                    round_no=rnd,
                    phase="vote",
                    prompt=prompt,
                    schema_hint=f'{{"target": "{targets[0]}"}}',
                    fallback_action={"target": targets[0]},
                    validator=lambda a, ts=targets: (str(a.get("target", "")).strip() in ts, f"target 必须在 {ts} 中"),
                    legal_actions=[{"target": t} for t in targets],
                )
                tgt = str(resp.action["target"]).strip()
                votes[nm] = tgt
                await self.emit(
                    "action",
                    {"message": f"🗳️ {nm} 投票给 {tgt}", "state": snap(rnd, "vote", f"{nm} -> {tgt}")},
                    actor=nm,
                    thought=resp.thought,
                )

            tally = Counter(votes.values())
            max_v = max(tally.values())
            top_cands = [p for p, c in tally.items() if c == max_v]
            exiled = self.rng.choice(top_cands)
            alive.remove(exiled)
            eliminated.append({"round": rnd, "player": exiled, "role": roles[exiled], "votes": max_v})
            elim_msg = f"第 {rnd} 轮公投结果：{exiled} 得 {max_v} 票出局！身份揭晓：【{roles[exiled]}】"
            self.broadcast(elim_msg)
            await self.emit("round_end", {"message": elim_msg, "votes": votes, "state": snap(rnd, "eliminate", elim_msg)})

            alive_uc = [p for p in alive if roles[p] == "卧底"]
            alive_civ = [p for p in alive if roles[p] == "平民"]
            if not alive_uc:
                winners_side = "平民"
                break
            if len(alive_uc) >= len(alive_civ) or len(alive) <= 2:
                winners_side = "卧底"
                break

        winners = [s.info.name for s in self.seats if roles[s.info.name] == winners_side]
        scores = {s.info.name: (1.0 if roles[s.info.name] == winners_side else 0.0) for s in self.seats}
        summary = (
            f"谁是卧底结束！【{winners_side}阵营】获胜（{', '.join(winners)}）。"
            f"本局词对：平民词「{civilian_word}」 vs 卧底词「{undercover_word}」。"
        )
        await self.emit(
            "game_end",
            {"winners": winners, "scores": scores, "summary": summary, "state": snap(rnd, "done", summary, reveal_all=True)},
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"civilian_word": civilian_word, "undercover_word": undercover_word, "roles": roles, "rounds": rnd},
        )
