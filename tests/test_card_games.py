"""Unit tests for Hold'em evaluator/side pots, Dou Dizhu combos, Mahjong 136/fan/tingpai, UNO, Blackjack."""

from __future__ import annotations

from agent_casino.games.blackjack import hand_total, is_blackjack
from agent_casino.games.doudizhu import can_beat, classify_hand, enumerate_legal_plays, make_deck
from agent_casino.games.holdem import compute_side_pots, evaluate_7cards
from agent_casino.games.mahjong import (
    build_136_wall,
    evaluate_fan,
    find_waiting_tiles,
    is_seven_pairs,
    is_winning_hand,
)
from agent_casino.games.uno import build_108_uno_deck


def test_holdem_7card_evaluator_and_side_pots() -> None:
    rf = evaluate_7cards(["A♠", "K♠", "Q♠", "J♠", "T♠", "2♥", "3♦"])
    sf = evaluate_7cards(["9♥", "8♥", "7♥", "6♥", "5♥", "K♣", "2♦"])
    quads = evaluate_7cards(["A♠", "A♥", "A♣", "A♦", "K♠", "2♣", "3♣"])
    fh = evaluate_7cards(["K♠", "K♥", "K♦", "9♠", "9♣", "2♦", "4♣"])
    wheel = evaluate_7cards(["A♠", "2♥", "3♦", "4♣", "5♠", "K♦", "9♣"])
    assert rf[0] == 9 and rf[2] == "皇家同花顺"
    assert sf[0] == 8
    assert quads[0] == 7
    assert fh[0] == 6
    assert wheel[0] == 4 and wheel[1] == (5,)
    assert rf[:2] > sf[:2] > quads[:2] > fh[:2] > wheel[:2]

    # Exact side pots: A all-in 100, B all-in 300, C calls 500, D puts 200 and folds
    pots = compute_side_pots({"A": 100, "B": 300, "C": 500, "D": 200}, folded={"D"})
    assert sum(p["amount"] for p in pots) == 1100
    assert pots[0] == {"amount": 400, "eligible": ["A", "B", "C"]}
    assert pots[1] == {"amount": 500, "eligible": ["B", "C"]}
    assert pots[2] == {"amount": 200, "eligible": ["C"]}


def test_doudizhu_54_cards_hand_types_and_beats() -> None:
    assert len(make_deck()) == 54
    s5 = classify_hand(["♠3", "♥4", "♣5", "♦6", "♠7"])
    s5_hi = classify_hand(["♠4", "♥5", "♣6", "♦7", "♠8"])
    pc = classify_hand(["♠3", "♥3", "♠4", "♥4", "♠5", "♥5"])
    plane = classify_hand(["♠3", "♥3", "♣3", "♠4", "♥4", "♣4", "♠7", "♥8"])
    bomb = classify_hand(["♠9", "♥9", "♣9", "♦9"])
    rocket = classify_hand(["SJ", "BJ"])

    assert s5 and s5[0] == "straight"
    assert pc and pc[0] == "pair_chain"
    assert plane and plane[0] == "airplane_single"
    assert bomb and bomb[0] == "bomb"
    assert rocket and rocket[0] == "rocket"

    assert can_beat(s5_hi, s5)  # type: ignore[arg-type]
    assert not can_beat(s5, s5_hi)  # type: ignore[arg-type]
    assert can_beat(bomb, plane)  # type: ignore[arg-type]
    assert can_beat(rocket, bomb)  # type: ignore[arg-type]

    # Candidate enumeration beats single 5
    hand = ["♠3", "♥6", "♣6", "♦9", "SJ", "BJ"]
    cands = enumerate_legal_plays(hand, ("single", 2, 1))  # beats 5
    assert any(cls[0] == "single" and cards[0].endswith("6") for cards, cls in cands)
    assert any(cls[0] == "rocket" for _, cls in cands)


def test_mahjong_136_wall_hu_fan_and_tingpai() -> None:
    wall = build_136_wall()
    assert len(wall) == 136

    # Standard Pure Flush (清一色 + 门前清 + 自摸)
    pure_hand = ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "2m", "2m", "2m", "5m", "5m"]
    assert is_winning_hand(pure_hand, [])
    fan, patterns = evaluate_fan(pure_hand, [], is_zimo=True)
    assert fan >= 8
    assert any("清一色" in p for p in patterns)
    assert any("自摸" in p for p in patterns)

    # Dragon Seven Pairs (龙七对)
    dragon7 = ["1p", "1p", "1p", "1p", "3p", "3p", "5p", "5p", "7p", "7p", "9p", "9p", "E", "E"]
    sp, dsp = is_seven_pairs(dragon7, [])
    assert sp and dsp
    fan_d, pat_d = evaluate_fan(dragon7, [], is_gang_flower=True)
    assert any("龙七对" in p for p in pat_d)
    assert any("混一色" in p for p in pat_d)
    assert any("杠上开花" in p for p in pat_d)
    assert fan_d >= 13

    # Tingpai (waiting tiles): 13 tiles waiting on 1m or 4m
    ready_13 = ["2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "E", "E", "E", "C", "C"]
    waits = find_waiting_tiles(ready_13, [])
    assert waits == ["1m", "4m"]


def test_uno_108_and_blackjack_totals() -> None:
    assert len(build_108_uno_deck()) == 108
    assert is_blackjack(["A♠", "K♥"])
    assert hand_total(["A♠", "9♥", "A♦"])[0] == 21
