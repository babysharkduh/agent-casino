"""Go (Weiqi) deterministic engine: 9x9 default, liberties, captures, suicide ban, ko, Chinese scoring."""

from __future__ import annotations

import string
from collections import deque
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

COLS = string.ascii_uppercase


def coord_to_rc(coord: str, size: int) -> tuple[int, int] | None:
    s = coord.strip().upper()
    if len(s) < 2 or s[0] not in COLS[:size] or not s[1:].isdigit():
        return None
    col = COLS.index(s[0])
    row = int(s[1:]) - 1
    if 0 <= row < size and 0 <= col < size:
        return row, col
    return None


def rc_to_coord(r: int, c: int) -> str:
    return f"{COLS[c]}{r + 1}"


class GoBoard:
    """Pure deterministic Go ruleset with liberties, captures, suicide ban, ko & Chinese scoring."""

    def __init__(self, size: int = 9, komi: float = 6.5) -> None:
        self.size = size
        self.komi = komi
        self.grid: list[list[int]] = [[0] * size for _ in range(size)]
        self.captures: dict[int, int] = {1: 0, 2: 0}
        self.prev_board_hash: tuple[tuple[int, ...], ...] | None = None
        self.ko_point: tuple[int, int] | None = None

    def snapshot_hash(self, grid: list[list[int]] | None = None) -> tuple[tuple[int, ...], ...]:
        g = grid if grid is not None else self.grid
        return tuple(tuple(row) for row in g)

    def neighbors(self, r: int, c: int) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.size and 0 <= nc < self.size:
                out.append((nr, nc))
        return out

    def group_and_liberties(
        self, r: int, c: int, grid: list[list[int]] | None = None
    ) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
        g = grid if grid is not None else self.grid
        color = g[r][c]
        if color == 0:
            return set(), set()
        group: set[tuple[int, int]] = {(r, c)}
        liberties: set[tuple[int, int]] = set()
        q = deque([(r, c)])
        while q:
            cr, cc = q.popleft()
            for nr, nc in self.neighbors(cr, cc):
                val = g[nr][nc]
                if val == 0:
                    liberties.add((nr, nc))
                elif val == color and (nr, nc) not in group:
                    group.add((nr, nc))
                    q.append((nr, nc))
        return group, liberties

    def try_play(self, r: int, c: int, color: int) -> tuple[bool, str, list[tuple[int, int]], list[list[int]]]:
        if not (0 <= r < self.size and 0 <= c < self.size):
            return False, "坐标越界", [], self.grid
        if self.grid[r][c] != 0:
            return False, "该交叉点已有棋子", [], self.grid

        opp = 3 - color
        new_grid = [row[:] for row in self.grid]
        new_grid[r][c] = color

        captured: list[tuple[int, int]] = []
        visited_opp: set[tuple[int, int]] = set()
        for nr, nc in self.neighbors(r, c):
            if new_grid[nr][nc] == opp and (nr, nc) not in visited_opp:
                grp, libs = self.group_and_liberties(nr, nc, new_grid)
                visited_opp |= grp
                if not libs:
                    for gr, gc in grp:
                        new_grid[gr][gc] = 0
                        captured.append((gr, gc))

        # Check suicide (after opponent captures)
        _, my_libs = self.group_and_liberties(r, c, new_grid)
        if not my_libs:
            return False, "自杀禁入点（落子后无气且未提子）", [], self.grid

        # Check simple Ko (forbids repeating immediate previous board state)
        new_hash = self.snapshot_hash(new_grid)
        if self.prev_board_hash is not None and new_hash == self.prev_board_hash:
            return False, "打劫禁着点（不能立即回提还原上一手局面）", [], self.grid

        return True, "", captured, new_grid

    def play_move(self, r: int, c: int, color: int) -> tuple[bool, str, list[tuple[int, int]]]:
        ok, reason, captured, new_grid = self.try_play(r, c, color)
        if not ok:
            return False, reason, []
        self.prev_board_hash = self.snapshot_hash(self.grid)
        self.grid = new_grid
        self.captures[color] += len(captured)
        self.ko_point = captured[0] if len(captured) == 1 else None
        return True, "", captured

    def pass_turn(self) -> None:
        self.prev_board_hash = self.snapshot_hash(self.grid)
        self.ko_point = None

    def legal_moves(self, color: int) -> list[tuple[int, int]]:
        moves: list[tuple[int, int]] = []
        for r in range(self.size):
            for c in range(self.size):
                if self.grid[r][c] == 0:
                    ok, _, _, _ = self.try_play(r, c, color)
                    if ok:
                        moves.append((r, c))
        return moves

    def chinese_score(self) -> dict[str, float]:
        """Chinese area scoring: stones on board + enclosed empty territory + komi for white."""
        black = sum(1 for row in self.grid for v in row if v == 1)
        white = sum(1 for row in self.grid for v in row if v == 2)
        visited: set[tuple[int, int]] = set()

        for r in range(self.size):
            for c in range(self.size):
                if self.grid[r][c] == 0 and (r, c) not in visited:
                    region: set[tuple[int, int]] = {(r, c)}
                    borders: set[int] = set()
                    q = deque([(r, c)])
                    while q:
                        cr, cc = q.popleft()
                        for nr, nc in self.neighbors(cr, cc):
                            v = self.grid[nr][nc]
                            if v == 0 and (nr, nc) not in region:
                                region.add((nr, nc))
                                q.append((nr, nc))
                            elif v in (1, 2):
                                borders.add(v)
                    visited |= region
                    if borders == {1}:
                        black += len(region)
                    elif borders == {2}:
                        white += len(region)

        return {
            "black": float(black),
            "white": float(white) + self.komi,
            "komi": self.komi,
        }


class GoGame(BaseGame):
    meta = GameMeta(
        key="go",
        name="围棋",
        en_name="Go",
        category="棋类",
        min_players=2,
        max_players=2,
        default_players=2,
        description="默认 9×9，完整气/提子、自杀禁入点、打劫、双虚手与中国规则贴目数子",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.size = int(self.options.get("board_size", 9))
        self.komi = float(self.options.get("komi", 6.5))
        self.max_moves = int(self.options.get("max_moves", self.size * self.size + 12))
        self.go = GoBoard(size=self.size, komi=self.komi)
        self.history: list[dict[str, Any]] = []

    def _render_ascii(self) -> str:
        header = "   " + " ".join(COLS[: self.size])
        sym = {0: ".", 1: "B", 2: "W"}
        lines = [header]
        for r in range(self.size):
            lines.append(f"{r + 1:2d} " + " ".join(sym[self.go.grid[r][c]] for c in range(self.size)))
        return "\n".join(lines)

    def _scored_moves(self, color: int, move_no: int) -> list[dict[str, Any]]:
        legal = self.go.legal_moves(color)
        if not legal:
            return [{"action": "pass"}]
        # Encourage passing in late endgame when board is mostly filled
        occupied = sum(1 for row in self.go.grid for v in row if v != 0)
        if occupied >= int(self.size * self.size * 0.72) and move_no > self.size * 4:
            return [{"action": "pass"}]

        scored: list[tuple[float, dict[str, Any]]] = []
        center = (self.size - 1) / 2.0
        for r, c in legal:
            ok, _, captured, new_grid = self.go.try_play(r, c, color)
            if not ok:
                continue
            _, libs = self.go.group_and_liberties(r, c, new_grid)
            # Avoid filling own eyes
            own_nbrs = sum(1 for nr, nc in self.go.neighbors(r, c) if self.go.grid[nr][nc] == color)
            if own_nbrs == len(self.go.neighbors(r, c)) and not captured:
                continue
            val = len(captured) * 25.0 + len(libs) * 2.5 - (abs(r - center) + abs(c - center)) * 0.4
            # Star points bonus
            if r in (2, self.size - 3) and c in (2, self.size - 3):
                val += 2.0
            scored.append((val + self.rng.uniform(-0.3, 0.3), {"action": "play", "coord": rc_to_coord(r, c)}))
        if not scored:
            return [{"action": "pass"}]
        scored.sort(key=lambda x: x[0], reverse=True)
        return [m for _, m in scored[:8]]

    def _snapshot(self, current_idx: int, status: str) -> dict[str, Any]:
        return {
            "board_size": self.size,
            "board": [row[:] for row in self.go.grid],
            "captures": {
                self.seats[0].info.name: self.go.captures[1],
                self.seats[1].info.name: self.go.captures[2],
            },
            "last_move": self.history[-1]["coord"] if self.history and self.history[-1]["coord"] != "PASS" else None,
            "move_count": len(self.history),
            "komi": self.komi,
            "current_player": self.seats[current_idx].info.name,
            "colors": {
                self.seats[0].info.name: "black",
                self.seats[1].info.name: "white",
            },
            "status": status,
        }

    async def play(self) -> GameResult:
        await self.emit(
            "game_start",
            {
                "title": f"围棋 ({self.size}×{self.size}, 贴目 {self.komi})",
                "players": [s.info.to_dict() for s in self.seats],
                "state": self._snapshot(0, "对局开始：黑棋先行"),
            },
        )

        consecutive_passes = 0
        for move_no in range(1, self.max_moves + 1):
            idx = (move_no - 1) % 2
            color = idx + 1
            seat = self.seats[idx]
            color_zh = "黑棋(B)" if color == 1 else "白棋(W)"
            candidates = self._scored_moves(color, move_no)
            fallback = candidates[0]

            prompt = (
                f"围棋（{self.size}×{self.size}，中国规则贴目 {self.komi}），你执 {color_zh}，第 {move_no} 手。\n"
                f"提子数：黑提 {self.go.captures[1]} / 白提 {self.go.captures[2]}\n"
                f"当前棋盘：\n{self._render_ascii()}\n"
                f"坐标范围 A1..{COLS[self.size - 1]}{self.size}，也可虚手 pass。"
            )

            def validate(action: dict[str, Any]) -> tuple[bool, str]:
                act = str(action.get("action", "play")).strip().lower()
                if act == "pass" or str(action.get("coord", "")).strip().upper() == "PASS":
                    return True, ""
                coord = str(action.get("coord", "")).strip().upper()
                rc = coord_to_rc(coord, self.size)
                if rc is None:
                    return False, f"非法坐标 '{coord}'"
                ok, reason, _, _ = self.go.try_play(rc[0], rc[1], color)
                return ok, reason

            resp = await self.ask(
                seat,
                round_no=move_no,
                phase="move",
                prompt=prompt,
                schema_hint='{"action": "play", "coord": "C3"} 或 {"action": "pass"}',
                fallback_action=fallback,
                validator=validate,
                legal_actions=candidates,
                context={"scored_moves": candidates},
            )
            act = str(resp.action.get("action", "play")).strip().lower()
            raw_coord = str(resp.action.get("coord", "")).strip().upper()
            if act == "pass" or raw_coord == "PASS":
                self.go.pass_turn()
                consecutive_passes += 1
                self.history.append({"move": move_no, "player": seat.info.name, "coord": "PASS", "captured": 0})
                self.broadcast(f"第 {move_no} 手：{seat.info.name} 虚手(PASS)", exclude={seat.info.player_id})
                await self.emit(
                    "action",
                    {
                        "message": f"第 {move_no} 手：{seat.info.name}({color_zh}) 虚手 PASS",
                        "move": "PASS",
                        "state": self._snapshot(1 - idx, "虚手 PASS"),
                    },
                    actor=seat.info.name,
                    thought=resp.thought,
                )
                if consecutive_passes >= 2:
                    break
            else:
                consecutive_passes = 0
                r, c = coord_to_rc(raw_coord, self.size)  # type: ignore[misc]
                _, _, captured = self.go.play_move(r, c, color)
                cap_txt = f"，提子 {len(captured)} 颗" if captured else ""
                self.history.append(
                    {"move": move_no, "player": seat.info.name, "coord": raw_coord, "captured": len(captured)}
                )
                self.broadcast(f"第 {move_no} 手：{seat.info.name} 落子 {raw_coord}{cap_txt}", exclude={seat.info.player_id})
                await self.emit(
                    "action",
                    {
                        "message": f"第 {move_no} 手：{seat.info.name}({color_zh}) 落子 {raw_coord}{cap_txt}",
                        "move": raw_coord,
                        "captured": [rc_to_coord(cr, cc) for cr, cc in captured],
                        "state": self._snapshot(1 - idx, f"落子 {raw_coord}{cap_txt}"),
                    },
                    actor=seat.info.name,
                    thought=resp.thought,
                )

        res = self.go.chinese_score()
        b_name, w_name = self.seats[0].info.name, self.seats[1].info.name
        scores = {b_name: res["black"], w_name: res["white"]}
        if res["black"] > res["white"]:
            winners = [b_name]
            summary = f"数子结算（中国规则，白贴 {self.komi} 目）：黑方 {b_name} {res['black']:.1f} 目 vs 白方 {w_name} {res['white']:.1f} 目，黑胜！"
        else:
            winners = [w_name]
            summary = f"数子结算（中国规则，白贴 {self.komi} 目）：黑方 {b_name} {res['black']:.1f} 目 vs 白方 {w_name} {res['white']:.1f} 目，白胜！"

        await self.emit(
            "game_end",
            {
                "winners": winners,
                "scores": scores,
                "summary": summary,
                "state": self._snapshot(0, summary),
            },
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"moves": len(self.history), "captures": dict(self.go.captures), "chinese_score": res},
        )
