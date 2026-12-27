"""Chess deterministic game engine backed by python-chess."""

from __future__ import annotations

from typing import Any

import chess

from ..models import GameMeta, GameResult
from .base import BaseGame

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


def material_score(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for pt, val in PIECE_VALUES.items():
        total += len(board.pieces(pt, color)) * val
    return total


class ChessGame(BaseGame):
    meta = GameMeta(
        key="chess",
        name="国际象棋",
        en_name="Chess",
        category="棋类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="基于 python-chess，每步提供全部合法 SAN 着法杜绝非法步",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.board = chess.Board()
        self.max_plies = int(self.options.get("max_moves", 120))
        self.san_history: list[str] = []
        self.last_uci: str | None = None

    def _scored_sans(self) -> list[str]:
        moves = list(self.board.legal_moves)
        scored: list[tuple[float, str]] = []
        for mv in moves:
            san = self.board.san(mv)
            val = 0.0
            if self.board.is_capture(mv):
                captured = self.board.piece_at(mv.to_square)
                val += 10.0 + (PIECE_VALUES.get(captured.piece_type, 1) * 3 if captured else 2)
            if mv.promotion:
                val += PIECE_VALUES.get(mv.promotion, 5) * 4
            self.board.push(mv)
            if self.board.is_checkmate():
                val += 10000.0
            elif self.board.is_check():
                val += 6.0
            # Center control bonus
            f = chess.square_file(mv.to_square)
            r = chess.square_rank(mv.to_square)
            if f in (3, 4) and r in (3, 4):
                val += 1.5
            self.board.pop()
            scored.append((val + self.rng.uniform(-0.4, 0.4), san))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored]

    def _snapshot(self, status: str) -> dict[str, Any]:
        turn_idx = 0 if self.board.turn == chess.WHITE else 1
        return {
            "fen": self.board.fen(),
            "last_uci": self.last_uci,
            "last_san": self.san_history[-1] if self.san_history else None,
            "in_check": self.board.is_check(),
            "ply": len(self.san_history),
            "history": self.san_history[-16:],
            "white": self.seats[0].info.name,
            "black": self.seats[1].info.name,
            "current_player": self.seats[turn_idx].info.name,
            "material": {
                self.seats[0].info.name: material_score(self.board, chess.WHITE),
                self.seats[1].info.name: material_score(self.board, chess.BLACK),
            },
            "status": status,
        }

    async def play(self) -> GameResult:
        w_seat, b_seat = self.seats[0], self.seats[1]
        await self.emit(
            "game_start",
            {
                "title": f"国际象棋：{w_seat.info.name}(白) vs {b_seat.info.name}(黑)",
                "players": [s.info.to_dict() for s in self.seats],
                "state": self._snapshot("对局开始：白方先行"),
            },
        )

        for ply in range(1, self.max_plies + 1):
            if self.board.is_game_over(claim_draw=True):
                break
            idx = 0 if self.board.turn == chess.WHITE else 1
            seat = self.seats[idx]
            side_zh = "白方" if idx == 0 else "黑方"
            legal_sans = [self.board.san(m) for m in self.board.legal_moves]
            scored = self._scored_sans()
            fallback_san = scored[0]

            prompt = (
                f"国际象棋，你执 {side_zh}，第 {(ply + 1) // 2} 回合（第 {ply} 半步）。\n"
                f"FEN: {self.board.fen()}\n"
                f"{self.board}\n"
                f"全部合法 SAN 着法（{len(legal_sans)} 种）：{', '.join(legal_sans)}"
            )

            def validate(action: dict[str, Any]) -> tuple[bool, str]:
                san = str(action.get("san", "")).strip()
                if san in legal_sans:
                    return True, ""
                # Allow UCI fallback if valid
                try:
                    mv = chess.Move.from_uci(san)
                    if mv in self.board.legal_moves:
                        return True, ""
                except ValueError:
                    pass
                return False, f"'{san}' 不在合法 SAN 列表中"

            resp = await self.ask(
                seat,
                round_no=(ply + 1) // 2,
                phase="move",
                prompt=prompt,
                schema_hint='{"san": "Nf3"}',
                fallback_action={"san": fallback_san},
                validator=validate,
                legal_actions=[{"san": s} for s in legal_sans],
                context={"scored_moves": scored},
            )
            chosen = str(resp.action["san"]).strip()
            if chosen in legal_sans:
                move = self.board.parse_san(chosen)
                san_str = chosen
            else:
                move = chess.Move.from_uci(chosen)
                san_str = self.board.san(move)

            self.board.push(move)
            self.san_history.append(san_str)
            self.last_uci = move.uci()
            chk = "（将军!）" if self.board.is_check() else ""
            self.broadcast(f"第 {ply} 步：{seat.info.name}({side_zh}) 走 {san_str}{chk}", exclude={seat.info.player_id})
            await self.emit(
                "action",
                {
                    "message": f"{seat.info.name}({side_zh}) 走 {san_str}{chk}",
                    "san": san_str,
                    "uci": self.last_uci,
                    "state": self._snapshot(f"{seat.info.name} 走 {san_str}{chk}"),
                },
                actor=seat.info.name,
                thought=resp.thought,
            )

        outcome = self.board.outcome(claim_draw=True)
        if outcome is not None and outcome.winner is not None:
            w_idx = 0 if outcome.winner == chess.WHITE else 1
            winner = self.seats[w_idx].info.name
            winners = [winner]
            scores = {w_seat.info.name: 1.0 if w_idx == 0 else 0.0, b_seat.info.name: 1.0 if w_idx == 1 else 0.0}
            summary = f"{winner} 通过 {outcome.termination.name} 获胜（共 {len(self.san_history)} 半步）！"
        elif outcome is not None:
            winners = []
            scores = {w_seat.info.name: 0.5, b_seat.info.name: 0.5}
            summary = f"和棋（{outcome.termination.name}，共 {len(self.san_history)} 半步）。"
        else:
            wm = material_score(self.board, chess.WHITE)
            bm = material_score(self.board, chess.BLACK)
            if wm > bm:
                winners = [w_seat.info.name]
                scores = {w_seat.info.name: 1.0, b_seat.info.name: 0.0}
                summary = f"达到最大步数（{self.max_plies}），按子力裁定白方 {w_seat.info.name} 胜（{wm}:{bm}）。"
            elif bm > wm:
                winners = [b_seat.info.name]
                scores = {w_seat.info.name: 0.0, b_seat.info.name: 1.0}
                summary = f"达到最大步数（{self.max_plies}），按子力裁定黑方 {b_seat.info.name} 胜（{bm}:{wm}）。"
            else:
                winners = []
                scores = {w_seat.info.name: 0.5, b_seat.info.name: 0.5}
                summary = f"达到最大步数（{self.max_plies}），子力相等（{wm}:{bm}）判和。"

        await self.emit(
            "game_end",
            {"winners": winners, "scores": scores, "summary": summary, "state": self._snapshot(summary)},
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"plies": len(self.san_history), "fen": self.board.fen()},
        )
