"""Chinese Checkers deterministic engine: 73-cell hex star mini 6-piece board with BFS multi-hop chains."""

from __future__ import annotations

from collections import deque
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

HEX_DIRS: tuple[tuple[int, int], ...] = (
    (1, 0),
    (-1, 0),
    (0, 1),
    (0, -1),
    (1, -1),
    (-1, 1),
)

TIP_COLORS = ["#f38ba8", "#89b4fa", "#a6e3a1", "#fab387", "#cba6f7", "#f9e2af"]


def build_73_star_board() -> tuple[list[tuple[int, int]], dict[int, list[tuple[int, int]]]]:
    """Build the 73-cell mini 6-piece Chinese Checkers hex star board.

    Radius R=3 center hexagon (37 cells) + 6 triangular tips of 6 cells each = 73 cells.
    Opposite tip pairs: (0, 3), (1, 4), (2, 5).
    """
    R = 3
    center: list[tuple[int, int]] = []
    tips: dict[int, list[tuple[int, int]]] = {i: [] for i in range(6)}

    for q in range(-2 * R, 2 * R + 1):
        for r in range(-2 * R, 2 * R + 1):
            s = -q - r
            if abs(q) <= R and abs(r) <= R and abs(s) <= R:
                center.append((q, r))
            elif r <= -(R + 1) and q <= R and s <= R:
                tips[0].append((q, r))
            elif q >= (R + 1) and r >= -R and s >= -R:
                tips[1].append((q, r))
            elif s <= -(R + 1) and q <= R and r <= R:
                tips[2].append((q, r))
            elif r >= (R + 1) and q >= -R and s >= -R:
                tips[3].append((q, r))
            elif q <= -(R + 1) and r <= R and s <= R:
                tips[4].append((q, r))
            elif s >= (R + 1) and q >= -R and r >= -R:
                tips[5].append((q, r))

    all_cells = sorted(center + [c for lst in tips.values() for c in lst])
    for i in range(6):
        tips[i].sort()
    assert len(all_cells) == 73, f"Expected 73 cells, got {len(all_cells)}"
    assert all(len(tips[i]) == 6 for i in range(6))
    return all_cells, tips


ALL_CELLS, TIPS = build_73_star_board()
CELL_SET: set[tuple[int, int]] = set(ALL_CELLS)


def cell_key(coord: tuple[int, int]) -> str:
    return f"{coord[0]},{coord[1]}"


def parse_cell_key(s: str) -> tuple[int, int] | None:
    parts = s.strip().split(",")
    if len(parts) != 2:
        return None
    try:
        c = (int(parts[0]), int(parts[1]))
    except ValueError:
        return None
    return c if c in CELL_SET else None


def hex_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    dq = a[0] - b[0]
    dr = a[1] - b[1]
    ds = (-a[0] - a[1]) - (-b[0] - b[1])
    return max(abs(dq), abs(dr), abs(ds))


def compute_legal_moves(
    board: dict[tuple[int, int], int],
    player_slot: int,
) -> list[dict[str, Any]]:
    """Compute all single-step and BFS multi-hop jump moves for player_slot."""
    moves: list[dict[str, Any]] = []
    my_pieces = [pos for pos, owner in board.items() if owner == player_slot]

    for start in sorted(my_pieces):
        q, r = start
        # 1. Adjacent single-step moves
        for dq, dr in HEX_DIRS:
            nxt = (q + dq, r + dr)
            if nxt in CELL_SET and nxt not in board:
                moves.append(
                    {
                        "from": cell_key(start),
                        "to": cell_key(nxt),
                        "path": [cell_key(start), cell_key(nxt)],
                        "hops": 0,
                    }
                )

        # 2. BFS multi-hop jump chains
        visited: set[tuple[int, int]] = {start}
        queue: deque[tuple[tuple[int, int], list[tuple[int, int]]]] = deque([(start, [start])])
        while queue:
            cur, path = queue.popleft()
            cq, cr = cur
            for dq, dr in HEX_DIRS:
                mid = (cq + dq, cr + dr)
                land = (cq + 2 * dq, cr + 2 * dr)
                if mid in board and land in CELL_SET and land not in board and land not in visited:
                    visited.add(land)
                    new_path = path + [land]
                    moves.append(
                        {
                            "from": cell_key(start),
                            "to": cell_key(land),
                            "path": [cell_key(p) for p in new_path],
                            "hops": len(new_path) - 1,
                        }
                    )
                    queue.append((land, new_path))

    return moves


class ChineseCheckersGame(BaseGame):
    meta = GameMeta(
        key="chinese_checkers",
        name="跳棋",
        en_name="Chinese Checkers",
        category="棋类",
        min_players=2,
        max_players=6,
        default_players=2,
        allowed_counts=(2, 3, 6),
        description="73 格六角星盘迷你 6 子跳棋，BFS 自动计算单步与多连跳路线",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        n = len(self.seats)
        if n == 2:
            self.home_tips = [0, 3]
        elif n == 3:
            self.home_tips = [0, 2, 4]
        else:
            self.home_tips = [0, 1, 2, 3, 4, 5]
        self.target_tips = [(t + 3) % 6 for t in self.home_tips]
        self.target_anchors = [self._tip_apex(t) for t in self.target_tips]
        self.board: dict[tuple[int, int], int] = {}
        for slot, tip in enumerate(self.home_tips):
            for cell in TIPS[tip]:
                self.board[cell] = slot
        self.last_path: list[str] = []
        self.max_turns = int(self.options.get("max_turns", 180))

    @staticmethod
    def _tip_apex(tip_idx: int) -> tuple[int, int]:
        # Furthest cell from (0, 0) in that tip
        return max(TIPS[tip_idx], key=lambda c: hex_distance((0, 0), c))

    def _progress_score(self, slot: int) -> int:
        apex = self.target_anchors[slot]
        return sum(12 - hex_distance(pos, apex) for pos, owner in self.board.items() if owner == slot)

    def _has_won(self, slot: int) -> bool:
        target_cells = set(TIPS[self.target_tips[slot]])
        my_cells = {pos for pos, owner in self.board.items() if owner == slot}
        return my_cells == target_cells

    def _snapshot(self, current_slot: int, status: str) -> dict[str, Any]:
        return {
            "cells": [[q, r] for q, r in ALL_CELLS],
            "tips": {str(k): [[q, r] for q, r in v] for k, v in TIPS.items()},
            "pieces": {cell_key(pos): owner for pos, owner in self.board.items()},
            "player_colors": {i: TIP_COLORS[self.home_tips[i]] for i in range(len(self.seats))},
            "player_names": [s.info.name for s in self.seats],
            "home_tips": self.home_tips,
            "target_tips": self.target_tips,
            "last_path": list(self.last_path),
            "current_player": self.seats[current_slot].info.name,
            "progress": {self.seats[i].info.name: self._progress_score(i) for i in range(len(self.seats))},
            "status": status,
        }

    async def play(self) -> GameResult:
        await self.emit(
            "game_start",
            {
                "title": f"六角星跳棋（73格 / {len(self.seats)}人局）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": self._snapshot(0, "对局开始"),
            },
        )

        winner_slot: int | None = None
        turn_count = 0

        for turn in range(1, self.max_turns + 1):
            slot = (turn - 1) % len(self.seats)
            seat = self.seats[slot]
            moves = compute_legal_moves(self.board, slot)
            if not moves:
                continue
            turn_count = turn
            apex = self.target_anchors[slot]
            target_set = set(TIPS[self.target_tips[slot]])

            scored_moves: list[dict[str, Any]] = []
            for mv in moves:
                src = parse_cell_key(mv["from"])
                dst = parse_cell_key(mv["to"])
                assert src and dst
                gain = hex_distance(src, apex) - hex_distance(dst, apex)
                bonus = 2.0 if (dst in target_set and src not in target_set) else 0.0
                penalty = -3.0 if (src in target_set and dst not in target_set) else 0.0
                # Slight bonus for pushing trailing pieces forward
                trail_bonus = hex_distance(src, apex) * 0.12
                item = dict(mv)
                item["_score"] = round(gain * 2.0 + bonus + penalty + trail_bonus + mv["hops"] * 0.1, 3)
                scored_moves.append(item)

            scored_moves.sort(key=lambda m: m["_score"], reverse=True)
            top_display = scored_moves[:15]
            fallback = {k: v for k, v in top_display[0].items() if not k.startswith("_")}

            cand_lines = [
                f"{i + 1}. {m['from']} -> {m['to']}" + (f" ({m['hops']}连跳: {' -> '.join(m['path'])})" if m["hops"] else " (单步)")
                for i, m in enumerate(top_display)
            ]
            prompt = (
                f"73 格六角星跳棋，你是 {seat.info.name}（目标角顶点 {cell_key(apex)}），第 {turn} 手。\n"
                f"当前前进进度：{self._progress_score(slot)}。\n"
                f"推荐合法走法（共 {len(moves)} 种合法走法，以下展示前 {len(top_display)} 种）：\n"
                + "\n".join(cand_lines)
            )

            valid_pairs = {(m["from"], m["to"]): m for m in moves}

            def validate(action: dict[str, Any]) -> tuple[bool, str]:
                key = (str(action.get("from", "")).strip(), str(action.get("to", "")).strip())
                if key in valid_pairs:
                    return True, ""
                return False, f"非法走法 {key[0]} -> {key[1]}"

            resp = await self.ask(
                seat,
                round_no=(turn - 1) // len(self.seats) + 1,
                phase="move",
                prompt=prompt,
                schema_hint='{"from": "1,-4", "to": "1,-2"}',
                fallback_action=fallback,
                validator=validate,
                legal_actions=top_display,
            )
            chosen_key = (str(resp.action["from"]).strip(), str(resp.action["to"]).strip())
            mv = valid_pairs[chosen_key]
            src = parse_cell_key(mv["from"])
            dst = parse_cell_key(mv["to"])
            assert src and dst
            del self.board[src]
            self.board[dst] = slot
            self.last_path = mv["path"]
            hop_txt = f"（{mv['hops']}连跳）" if mv["hops"] >= 2 else ("（跳子）" if mv["hops"] == 1 else "")
            self.broadcast(f"{seat.info.name}: {mv['from']} -> {mv['to']}{hop_txt}", exclude={seat.info.player_id})

            if self._has_won(slot):
                winner_slot = slot
                await self.emit(
                    "action",
                    {
                        "message": f"{seat.info.name} 走 {mv['from']} -> {mv['to']}{hop_txt}，率先全部入营获胜！",
                        "move": mv,
                        "state": self._snapshot(slot, f"{seat.info.name} 获胜！"),
                    },
                    actor=seat.info.name,
                    thought=resp.thought,
                )
                break

            await self.emit(
                "action",
                {
                    "message": f"{seat.info.name} 走 {mv['from']} -> {mv['to']}{hop_txt}",
                    "move": mv,
                    "state": self._snapshot((slot + 1) % len(self.seats), f"第 {turn} 手"),
                },
                actor=seat.info.name,
                thought=resp.thought,
            )

        progress = {self.seats[i].info.name: float(self._progress_score(i)) for i in range(len(self.seats))}
        if winner_slot is not None:
            w = self.seats[winner_slot].info.name
            winners = [w]
            summary = f"{w} 在第 {turn_count} 手率先将全部 6 枚棋子送入对面星角获胜！"
        else:
            best_score = max(progress.values())
            winners = [name for name, sc in progress.items() if sc == best_score]
            summary = f"达到回合上限（{self.max_turns}），按推进进度裁定 {', '.join(winners)} 领先（{best_score:.0f}分）。"

        await self.emit(
            "game_end",
            {"winners": winners, "scores": progress, "summary": summary, "state": self._snapshot(winner_slot or 0, summary)},
        )
        return self.make_result(
            winners=winners,
            scores=progress,
            summary=summary,
            stats={"turns": turn_count, "board_cells": len(ALL_CELLS), "progress": progress},
        )
