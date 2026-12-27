"""Unit & integration tests for the 3 Auto-Battlers: tft, battlegrounds, and backpack."""

from __future__ import annotations

import random
from pathlib import Path

from agent_casino.games.backpack import (
    BP_ITEMS,
    apply_adjacent_crafts,
    evaluate_bag_synergies,
    simulate_backpack_duel,
    valid_placements,
)
from agent_casino.games.battlegrounds import (
    BG_MINIONS,
    make_bg_minion,
    merge_bg_triple,
    simulate_bg_combat,
)
from agent_casino.games.tft import (
    CHAMPIONS,
    HEXTECH_AUGMENTS,
    compute_tft_synergies,
    star_up_roster,
)
from agent_casino.runner import run_match


def test_tft_star_up_and_synergies() -> None:
    assert len(CHAMPIONS) == 12
    assert len(HEXTECH_AUGMENTS) == 12
    roster = [
        {"id": "garen", "name": "盖伦", "cost": 1, "star": 1, "items": [{"name": "狂徒铠甲"}]},
        {"id": "garen", "name": "盖伦", "cost": 1, "star": 1, "items": []},
        {"id": "garen", "name": "盖伦", "cost": 1, "star": 1, "items": []},
        {"id": "leona", "name": "蕾欧娜", "cost": 2, "star": 1, "items": []},
    ]
    notices = star_up_roster(roster)
    assert any("★★" in n for n in notices)
    assert len(roster) == 2
    garen_2 = [u for u in roster if u["id"] == "garen"][0]
    assert garen_2["star"] == 2 and len(garen_2["items"]) == 1
    syn = compute_tft_synergies(roster)
    assert syn["护卫"] == 2


async def test_tft_augments_and_low_hp_first_carousel(tmp_path: Path) -> None:
    res = await run_match(
        "tft",
        options={"rounds": 6},
        seed=17,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert res.fallback_count == 0
    aug_events = [e for e in res.events if "海克斯强化 3 选 1" in str(e.payload.get("message", ""))]
    car_events = [e for e in res.events if "低血量优先共享选秀" in str(e.payload.get("message", ""))]
    assert len(aug_events) >= 2  # Round 1 & Round 4
    assert len(car_events) >= 1  # Round 3 (& Round 6 if >=2 alive)

    # Verify strict low-HP-first order in the first carousel pick sequence
    first_car_seq = car_events[0].seq
    pick_evs = [
        e for e in res.events
        if e.seq > first_car_seq and e.kind == "action" and "共享选秀抢下" in str(e.payload.get("message", ""))
    ]
    # Extract HPs of the first carousel wave
    assert len(pick_evs) >= 2
    # Read HP values directly from "(XXHP)" in pick message of the first carousel wave
    wave_hps = []
    for ev in pick_evs:
        if ev.payload.get("state", {}).get("round") != car_events[0].payload.get("state", {}).get("round"):
            break
        msg = ev.payload["message"]
        # e.g., "🎡 Bot-2（28HP）在共享选秀抢下..."
        hp_part = msg.split("（", 1)[1].split("HP）", 1)[0]
        wave_hps.append(int(hp_part))
    assert wave_hps == sorted(wave_hps), f"Carousel must pick lowest HP first, got {wave_hps}"


def test_battlegrounds_triple_merge_and_combat_keywords() -> None:
    assert len(BG_MINIONS) == 18
    board = [make_bg_minion("pupbot"), make_bg_minion("pupbot"), make_bg_minion("pupbot")]
    gold = merge_bg_triple(board, "pupbot")
    assert gold is not None and gold["golden"] is True
    assert len(board) == 1
    assert gold["atk"] >= 4 and "shield" in gold["kw"]

    # Poison + Shield vs big vanilla stats
    a = [make_bg_minion("toxfin"), make_bg_minion("risen_rider")]
    b = [make_bg_minion("alleycat")]
    w, dmg_a, dmg_b = simulate_bg_combat(a, b, random.Random(5))
    assert w == "A" and dmg_a > 0 and dmg_b == 0


async def test_battlegrounds_full_e2e(tmp_path: Path) -> None:
    res = await run_match(
        "battlegrounds",
        options={"rounds": 6},
        seed=23,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert res.fallback_count == 0
    assert len(res.winners) == 1
    assert "炉石酒馆战棋结束" in res.summary


def test_backpack_grid_stars_craft_and_combat() -> None:
    # Start with wood_sword (1x2) at (1,1) and place whetstone (1x1) adjacent at (2,1)
    bag = [
        {"id": "wood_sword", "name": "木剑", "icon": "🗡️", "x": 1, "y": 1, "w": 1, "h": 2},
        {"id": "whetstone", "name": "磨刀石", "icon": "🪨", "x": 2, "y": 1, "w": 1, "h": 1},
    ]
    # Check non-overlapping valid placements for a 2x1 shield
    slots = valid_placements(bag, "wood_shield")
    assert (1, 1) not in slots and (0, 0) in slots

    # Before craft, star adjacency gives wood_sword +3 dmg
    rt = evaluate_bag_synergies(bag)
    assert rt[0]["dmg"] == BP_ITEMS["wood_sword"]["dmg"] + 3
    assert rt[0]["stars_hit"] >= 1

    # Adjacent craft merges wood_sword + whetstone -> hero_sword
    logs = apply_adjacent_crafts(bag)
    assert len(logs) == 1 and "英雄长剑" in logs[0]
    assert len(bag) == 1 and bag[0]["id"] == "hero_sword"

    # Timeline duel: hero_sword + sapphire should beat single dagger
    strong = [
        {"id": "hero_sword", "name": "英雄长剑", "icon": "⚔️", "x": 1, "y": 1, "w": 1, "h": 2},
        {"id": "sapphire", "name": "蓝宝石", "icon": "💠", "x": 2, "y": 1, "w": 1, "h": 1},
    ]
    weak = [{"id": "dagger", "name": "迅捷匕首", "icon": "🔪", "x": 0, "y": 0, "w": 1, "h": 1}]
    duel = simulate_backpack_duel(strong, weak, random.Random(1))
    assert duel["winner"] == "A" and duel["stars_a"] >= 1


async def test_backpack_full_e2e(tmp_path: Path) -> None:
    res = await run_match(
        "backpack",
        options={"rounds": 5},
        seed=31,
        enable_web=False,
        replay_dir=tmp_path,
        quiet=True,
    )
    assert res.fallback_count == 0
    assert len(res.winners) == 1
    assert "背包乱斗结束" in res.summary
