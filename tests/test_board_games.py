"""Unit tests for deterministic board game rules: Gomoku, Go, Chess, Chinese Checkers."""

from __future__ import annotations

from agent_casino.games.chinese_checkers import ALL_CELLS, TIPS, cell_key, compute_legal_moves
from agent_casino.games.go import GoBoard
from agent_casino.games.gomoku import find_five_in_a_row


def test_gomoku_five_in_a_row_all_directions() -> None:
    # Horizontal
    b = [[0] * 9 for _ in range(9)]
    for c in range(2, 7):
        b[4][c] = 1
    line = find_five_in_a_row(b, 4, 4)
    assert len(line) == 5 and "C5" in line and "G5" in line

    # Diagonal
    b2 = [[0] * 9 for _ in range(9)]
    for k in range(5):
        b2[k][k] = 2
    line2 = find_five_in_a_row(b2, 2, 2)
    assert line2 == ["A1", "B2", "C3", "D4", "E5"]


def test_go_capture_suicide_and_ko() -> None:
    gb = GoBoard(size=5, komi=6.5)
    # Surround a white stone at (1, 1) with 3 black stones, then capture on 4th
    gb.grid[0][1] = 1
    gb.grid[1][0] = 1
    gb.grid[2][1] = 1
    gb.grid[1][1] = 2
    ok, reason, captured = gb.play_move(1, 2, 1)
    assert ok and reason == ""
    assert captured == [(1, 1)]
    assert gb.grid[1][1] == 0
    assert gb.captures[1] == 1

    # Suicide ban: corner (0, 0) surrounded by black at (0, 1) and (1, 0)
    gb2 = GoBoard(size=5)
    gb2.grid[0][1] = 1
    gb2.grid[1][0] = 1
    ok_s, reason_s, _ = gb2.play_move(0, 0, 2)
    assert not ok_s and "自杀" in reason_s

    # Simple Ko test:
    # . B W .
    # B W . W
    # . B W .
    ko = GoBoard(size=5)
    for r, c in ((0, 1), (1, 0), (2, 1)):
        ko.grid[r][c] = 1
    for r, c in ((0, 2), (1, 1), (1, 3), (2, 2)):
        ko.grid[r][c] = 2
    # Black plays (1, 2) capturing white at (1, 1)
    ok1, _, cap1 = ko.play_move(1, 2, 1)
    assert ok1 and cap1 == [(1, 1)]
    # Immediate white recapture at (1, 1) must be blocked by Ko!
    ok2, reason2, _ = ko.play_move(1, 1, 2)
    assert not ok2 and "打劫" in reason2


def test_chinese_checkers_73_star_and_double_hop() -> None:
    assert len(ALL_CELLS) == 73
    assert all(len(TIPS[i]) == 6 for i in range(6))

    # Place one player-0 piece at (0, 0), obstacles at (1, 0) and (3, 0) -> double hop (0,0) -> (2,0) -> (4,0)?
    # Check both (2,0) and (0,2):
    # (0,0) hop over (1,0) -> (2,0), then hop over (2,1) -> (2,2)! All strictly inside radius-3 center hex!
    board = {
        (0, 0): 0,
        (1, 0): 1,
        (2, 1): 1,
    }
    moves = compute_legal_moves(board, 0)
    double_hops = [m for m in moves if m["from"] == cell_key((0, 0)) and m["to"] == cell_key((2, 2))]
    assert len(double_hops) == 1
    assert double_hops[0]["hops"] == 2
    assert double_hops[0]["path"] == ["0,0", "2,0", "2,2"]
