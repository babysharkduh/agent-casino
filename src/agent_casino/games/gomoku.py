"""Gomoku (Five-in-a-Row) deterministic game engine."""

from __future__ import annotations

import string
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

COLS = string.ascii_uppercase  # A..O (up to 19)


def coord_to_rc(coord: str, size: int) -> tuple[int, int] | None:
    s = coord.strip().upper()
    if len(s) < 2 or s[0] not in COLS[:size]:
        return None
    if not s[1:].isdigit():
        return None
    col = COLS.index(s[0])
    row = int(s[1:]) - 1
    if 0 <= row < size and 0 <= col < size:
        return row, col
    return None


def rc_to_coord(r: int, c: int) -> str:
    return f"{COLS[c]}{r + 1}"


def find_five_in_a_row(board: list[list[int]], r: int, c: int) -> list[str]:
    """Return list of coordinates forming 5+ in a row through (r, c), or empty list."""
    stone = board[r][c]
    if stone == 0:
        return []
    size = len(board)
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        cells = [(r, c)]
        for sign in (-1, 1):
            nr, nc = r + dr * sign, c + dc * sign
            while 0 <= nr < size and 0 <= nc < size and board[nr][nc] == stone:
                cells.append((nr, nc))
                nr += dr * sign
                nc += dc * sign
        if len(cells) >= 5:
            cells.sort()
            return [rc_to_coord(rr, cc) for rr, cc in cells]
    return []


class GomokuGame(BaseGame):
    meta = GameMeta(
        key="gomoku",
        name="五子棋",
        en_name="Gomoku",
        category="棋类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="15×15 / 9×9 标准五子棋，坐标 A1..O15，五连检测与高亮",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.size = int(self.options.get("board_size", 15))
        if self.size not in (9, 13, 15):
            self.size = max(5, min(19, self.size))
        self.board: list[list[int]] = [[0] * self.size for _ in range(self.size)]
        self.history: list[dict[str, Any]] = []
        self.winning_line: list[str] = []

    def _render_ascii(self) -> str:
        header = "   " + " ".join(COLS[: self.size])
        rows = [header]
        sym = {0: ".", 1: "X", 2: "O"}
        for r in range(self.size):
            rows.append(f"{r + 1:2d} " + " ".join(sym[self.board[r][c]] for c in range(self.size)))
        return "\n".join(rows)

    def _scored_candidates(self, my_stone: int) -> list[str]:
        opp_stone = 3 - my_stone
        size = self.size
        center = size // 2
        if not self.history:
            return [rc_to_coord(center, center)]

        # Collect empty cells near existing stones
        near: set[tuple[int, int]] = set()
        for r in range(size):
            for c in range(size):
                if self.board[r][c] != 0:
                    for dr in range(-2, 3):
                        for dc in range(-2, 3):
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < size and 0 <= nc < size and self.board[nr][nc] == 0:
                                near.add((nr, nc))
        if not near:
            near = {(r, c) for r in range(size) for c in range(size) if self.board[r][c] == 0}

        def eval_cell(r: int, c: int, stone: int) -> int:
            total = 0
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                cnt = 1
                open_ends = 0
                for sign in (-1, 1):
                    nr, nc = r + dr * sign, c + dc * sign
                    while 0 <= nr < size and 0 <= nc < size and self.board[nr][nc] == stone:
                        cnt += 1
                        nr += dr * sign
                        nc += dc * sign
                    if 0 <= nr < size and 0 <= nc < size and self.board[nr][nc] == 0:
                        open_ends += 1
                if cnt >= 5:
                    total += 100000
                elif cnt == 4:
                    total += 12000 if open_ends == 2 else (2500 if open_ends == 1 else 0)
                elif cnt == 3:
                    total += 1200 if open_ends == 2 else (200 if open_ends == 1 else 0)
                elif cnt == 2:
                    total += 80 if open_ends == 2 else 15
            return total

        scored: list[tuple[int, str]] = []
        for r, c in near:
            offense = eval_cell(r, c, my_stone)
            defense = eval_cell(r, c, opp_stone)
            dist_pen = abs(r - center) + abs(c - center)
            scored.append((offense * 11 + defense * 10 - dist_pen, rc_to_coord(r, c)))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [coord for _, coord in scored[:12]]

    def _snapshot(self, current_idx: int, status: str) -> dict[str, Any]:
        return {
            "board_size": self.size,
            "board": [row[:] for row in self.board],
            "last_move": self.history[-1]["coord"] if self.history else None,
            "winning_line": list(self.winning_line),
            "move_count": len(self.history),
            "current_player": self.seats[current_idx].info.name,
            "colors": {
                self.seats[0].info.name: "black",
                self.seats[1].info.name: "white",
            },
            "status": status,
        }

    async def play(self) -> GameResult:
        p1, p2 = self.seats[0], self.seats[1]
        await self.emit(
            "game_start",
            {
                "title": f"五子棋 ({self.size}×{self.size})",
                "players": [s.info.to_dict() for s in self.seats],
                "state": self._snapshot(0, "对局开始：黑棋先行"),
            },
        )

        max_moves = self.size * self.size
        winner_idx: int | None = None

        for move_no in range(1, max_moves + 1):
            idx = (move_no - 1) % 2
            stone = idx + 1
            seat = self.seats[idx]
            color_zh = "黑棋(X)" if stone == 1 else "白棋(O)"
            scored = self._scored_candidates(stone)
            fallback_coord = scored[0]

            prompt = (
                f"五子棋（{self.size}×{self.size}），你执 {color_zh}，第 {move_no} 手。\n"
                f"当前棋盘：\n{self._render_ascii()}\n"
                f"最近一步：{self.history[-1]['coord'] if self.history else '无'}\n"
                f"坐标范围：A1..{COLS[self.size - 1]}{self.size}。"
            )

            def validate(action: dict[str, Any]) -> tuple[bool, str]:
                coord = str(action.get("coord", "")).strip().upper()
                rc = coord_to_rc(coord, self.size)
                if rc is None:
                    return False, f"坐标 '{coord}' 超出范围 A1..{COLS[self.size - 1]}{self.size}"
                r, c = rc
                if self.board[r][c] != 0:
                    return False, f"坐标 {coord} 已有棋子"
                return True, ""

            resp = await self.ask(
                seat,
                round_no=move_no,
                phase="move",
                prompt=prompt,
                schema_hint='{"coord": "H8"}',
                fallback_action={"coord": fallback_coord},
                validator=validate,
                context={"scored_moves": scored},
            )
            coord = str(resp.action["coord"]).strip().upper()
            r, c = coord_to_rc(coord, self.size)  # type: ignore[misc]
            self.board[r][c] = stone
            self.history.append({"move": move_no, "player": seat.info.name, "stone": stone, "coord": coord})
            self.broadcast(f"第 {move_no} 手：{seat.info.name}({color_zh}) 落子 {coord}", exclude={seat.info.player_id})

            line = find_five_in_a_row(self.board, r, c)
            if line:
                self.winning_line = line
                winner_idx = idx
                await self.emit(
                    "action",
                    {
                        "message": f"{seat.info.name} 落子 {coord}，五子连珠获胜！({'-'.join(line[:5])})",
                        "move": coord,
                        "fallback": resp.fallback_used,
                        "state": self._snapshot(idx, f"{seat.info.name} 五连获胜！"),
                    },
                    actor=seat.info.name,
                    thought=resp.thought,
                )
                break

            await self.emit(
                "action",
                {
                    "message": f"第 {move_no} 手：{seat.info.name}({color_zh}) 落子 {coord}",
                    "move": coord,
                    "fallback": resp.fallback_used,
                    "state": self._snapshot(1 - idx, f"第 {move_no} 手完成"),
                },
                actor=seat.info.name,
                thought=resp.thought,
            )

        if winner_idx is not None:
            w = self.seats[winner_idx]
            scores = {s.info.name: (1.0 if i == winner_idx else 0.0) for i, s in enumerate(self.seats)}
            winners = [w.info.name]
            summary = f"{w.info.name} 执{'黑' if winner_idx == 0 else '白'}棋，在第 {len(self.history)} 手完成五连（{', '.join(self.winning_line[:5])}）获胜！"
        else:
            scores = {p1.info.name: 0.5, p2.info.name: 0.5}
            winners = []
            summary = f"双方下满 {max_moves} 手，握手言和。"

        await self.emit(
            "game_end",
            {
                "winners": winners,
                "scores": scores,
                "summary": summary,
                "state": self._snapshot(winner_idx or 0, summary),
            },
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"moves": len(self.history), "board_size": self.size, "winning_line": self.winning_line},
        )
