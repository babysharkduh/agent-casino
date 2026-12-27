"""Iterated Prisoner's Dilemma with trash-talk negotiation + asyncio.gather simultaneous moves."""

from __future__ import annotations

import asyncio
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

PAYOFFS = {
    ("cooperate", "cooperate"): (3, 3),
    ("cooperate", "defect"): (0, 5),
    ("defect", "cooperate"): (5, 0),
    ("defect", "defect"): (1, 1),
}


class PrisonersDilemmaGame(BaseGame):
    meta = GameMeta(
        key="pd",
        name="迭代囚徒困境",
        en_name="Prisoner's Dilemma",
        category="博弈",
        min_players=2,
        max_players=2,
        default_players=2,
        description="每轮先公开嘴炮谈判，再 asyncio.gather 并行背靠背出牌（合作/背叛）",
    )

    async def play(self) -> GameResult:
        rounds = int(self.options.get("rounds", 5))
        p1, p2 = self.seats[0], self.seats[1]
        scores = {p1.info.name: 0.0, p2.info.name: 0.0}
        history: list[dict[str, Any]] = []
        last_moves: dict[str, str | None] = {p1.info.name: None, p2.info.name: None}

        def snap(rnd: int, phase: str, status: str) -> dict[str, Any]:
            return {
                "round": rnd,
                "total_rounds": rounds,
                "phase": phase,
                "scores": dict(scores),
                "history": list(history),
                "status": status,
            }

        await self.emit(
            "game_start",
            {
                "title": f"带嘴炮迭代囚徒困境（共 {rounds} 轮）",
                "players": [p1.info.to_dict(), p2.info.to_dict()],
                "state": snap(0, "ready", "谈判桌就绪：双合作各+3，单背叛+5/0，双背叛各+1"),
            },
        )

        for rnd in range(1, rounds + 1):
            # Phase 1: Public negotiation / trash-talk
            talks: dict[str, str] = {}
            for seat, opp in ((p1, p2), (p2, p1)):
                prompt = (
                    f"迭代囚徒困境第 {rnd}/{rounds} 轮【公开嘴炮谈判阶段】，你是 {seat.info.name}，对手是 {opp.info.name}。\n"
                    f"当前比分：{p1.info.name} {scores[p1.info.name]:.0f} : {scores[p2.info.name]:.0f} {p2.info.name}\n"
                    f"历史回合：{history[-3:]}\n"
                    f"对手上一轮动作：{last_moves[opp.info.name] or '无'}\n"
                    f"请发表一句公开谈判话术（可诚恳结盟、威慑或心理博弈）。"
                )
                resp = await self.ask(
                    seat,
                    round_no=rnd,
                    phase="talk",
                    prompt=prompt,
                    schema_hint='{"message": "这轮我们一起合作拿3分吧！"}',
                    fallback_action={"message": "这轮我打算合作，希望你也讲信用。"},
                    validator=lambda a: (bool(str(a.get("message", "")).strip()), "message 不能为空"),
                    context={"opponent_last_move": last_moves[opp.info.name]},
                )
                msg_text = str(resp.action.get("message", "")).strip()
                talks[seat.info.name] = msg_text
                self.broadcast(f"第 {rnd} 轮谈判 - {seat.info.name}：「{msg_text}」", exclude={seat.info.player_id})
                await self.emit(
                    "chat",
                    {
                        "message": f"💬 {seat.info.name}：「{msg_text}」",
                        "talk": msg_text,
                        "state": snap(rnd, "talk", f"{seat.info.name} 发言完毕"),
                    },
                    actor=seat.info.name,
                    thought=resp.thought,
                )

            # Phase 2: Simultaneous secret choice via asyncio.gather!
            def make_decide_coro(seat_obj: Any, opp_obj: Any):
                prompt = (
                    f"迭代囚徒困境第 {rnd}/{rounds} 轮【背靠背秘密出牌阶段】，你是 {seat_obj.info.name}。\n"
                    f"本轮对手 {opp_obj.info.name} 刚刚放话：「{talks[opp_obj.info.name]}」\n"
                    f"收益矩阵：双合作(3,3) | 你背叛对方合作(5,0) | 你合作对方背叛(0,5) | 双背叛(1,1)。\n"
                    f"请选择 cooperate 或 defect。"
                )
                return self.ask(
                    seat_obj,
                    round_no=rnd,
                    phase="decide",
                    prompt=prompt,
                    schema_hint='{"move": "cooperate"} 或 {"move": "defect"}',
                    fallback_action={"move": "cooperate"},
                    validator=lambda a: (
                        str(a.get("move", "")).strip().lower() in ("cooperate", "defect"),
                        "move 必须是 cooperate 或 defect",
                    ),
                    legal_actions=[{"move": "cooperate"}, {"move": "defect"}],
                    context={"opponent_last_move": last_moves[opp_obj.info.name]},
                )

            r1, r2 = await asyncio.gather(make_decide_coro(p1, p2), make_decide_coro(p2, p1))
            m1 = str(r1.action["move"]).strip().lower()
            m2 = str(r2.action["move"]).strip().lower()
            pts1, pts2 = PAYOFFS[(m1, m2)]
            scores[p1.info.name] += pts1
            scores[p2.info.name] += pts2
            last_moves[p1.info.name] = m1
            last_moves[p2.info.name] = m2

            row = {
                "round": rnd,
                "talks": talks,
                "moves": {p1.info.name: m1, p2.info.name: m2},
                "delta": {p1.info.name: pts1, p2.info.name: pts2},
            }
            history.append(row)
            zh = {"cooperate": "合作🤝", "defect": "背叛🗡️"}
            reveal = f"第 {rnd} 轮开牌：{p1.info.name} {zh[m1]}(+{pts1}) vs {p2.info.name} {zh[m2]}(+{pts2})"
            self.broadcast(reveal)
            await self.emit(
                "round_end",
                {
                    "message": reveal,
                    "round_data": row,
                    "thoughts": {p1.info.name: r1.thought, p2.info.name: r2.thought},
                    "state": snap(rnd, "reveal", reveal),
                },
                thought=f"{p1.info.name}: {r1.thought} | {p2.info.name}: {r2.thought}",
            )

        best = max(scores.values())
        winners = [nm for nm, sc in scores.items() if sc == best]
        summary = f"迭代囚徒困境 {rounds} 轮结束：{p1.info.name} {scores[p1.info.name]:.0f} 分 vs {p2.info.name} {scores[p2.info.name]:.0f} 分，胜者：{'/'.join(winners)}！"
        await self.emit("game_end", {"winners": winners, "scores": scores, "summary": summary, "state": snap(rounds, "done", summary)})
        return self.make_result(winners=winners, scores=scores, summary=summary, stats={"rounds": rounds, "history": history})
