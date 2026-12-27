"""Chinese Mahjong engine: 136 tiles, chi/pong/gang/hu, tingpai, classic fan, Sichuan Xuezhan & pass-water rule."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..models import GameMeta, GameResult
from .base import BaseGame

SUIT_TILES = [f"{n}{s}" for s in ("m", "p", "s") for n in range(1, 10)]
HONOR_TILES = ["E", "S", "W", "N", "C", "F", "B"]
ALL_34_TILES = SUIT_TILES + HONOR_TILES
TILE_ORDER = {t: i for i, t in enumerate(ALL_34_TILES)}

TILE_ZH = {
    **{f"{n}m": f"{'一二三四五六七八九'[n - 1]}万" for n in range(1, 10)},
    **{f"{n}p": f"{'一二三四五六七八九'[n - 1]}筒" for n in range(1, 10)},
    **{f"{n}s": f"{'一二三四五六七八九'[n - 1]}条" for n in range(1, 10)},
    "E": "东风",
    "S": "南风",
    "W": "西风",
    "N": "北风",
    "C": "红中",
    "F": "发财",
    "B": "白板",
}


def build_136_wall() -> list[str]:
    wall = [t for t in ALL_34_TILES for _ in range(4)]
    assert len(wall) == 136
    return wall


def sort_tiles(tiles: list[str]) -> list[str]:
    return sorted(tiles, key=lambda t: TILE_ORDER.get(t, 99))


def tile_suit(tile: str) -> str:
    return tile[1] if len(tile) == 2 and tile[1] in ("m", "p", "s") else "z"


def tile_num(tile: str) -> int | None:
    return int(tile[0]) if len(tile) == 2 and tile[0].isdigit() else None


def _can_decompose_melds(counts: Counter[str], require_all_pungs: bool = False) -> bool:
    rem = [t for t in ALL_34_TILES if counts[t] > 0]
    if not rem:
        return True
    first = rem[0]
    if counts[first] >= 3:
        counts[first] -= 3
        if _can_decompose_melds(counts, require_all_pungs):
            counts[first] += 3
            return True
        counts[first] += 3
    if not require_all_pungs and tile_suit(first) in ("m", "p", "s"):
        num = tile_num(first)
        s = tile_suit(first)
        if num is not None and num <= 7:
            t2, t3 = f"{num + 1}{s}", f"{num + 2}{s}"
            if counts[t2] > 0 and counts[t3] > 0:
                counts[first] -= 1
                counts[t2] -= 1
                counts[t3] -= 1
                if _can_decompose_melds(counts, require_all_pungs):
                    counts[first] += 1
                    counts[t2] += 1
                    counts[t3] += 1
                    return True
                counts[first] += 1
                counts[t2] += 1
                counts[t3] += 1
    return False


def is_standard_hu(concealed: list[str], require_all_pungs: bool = False) -> bool:
    if len(concealed) % 3 != 2:
        return False
    cnt = Counter(concealed)
    for t in ALL_34_TILES:
        if cnt[t] >= 2:
            cnt[t] -= 2
            if _can_decompose_melds(cnt, require_all_pungs=require_all_pungs):
                cnt[t] += 2
                return True
            cnt[t] += 2
    return False


def is_seven_pairs(concealed: list[str], melds: list[dict[str, Any]]) -> tuple[bool, bool]:
    if melds or len(concealed) != 14:
        return False, False
    cnt = Counter(concealed)
    if all(v in (2, 4) for v in cnt.values()) and sum(v // 2 for v in cnt.values()) == 7:
        return True, any(v == 4 for v in cnt.values())
    return False, False


def is_winning_hand(concealed: list[str], melds: list[dict[str, Any]]) -> bool:
    sp, _ = is_seven_pairs(concealed, melds)
    return True if sp else is_standard_hu(concealed)


def find_waiting_tiles(concealed: list[str], melds: list[dict[str, Any]]) -> list[str]:
    if len(concealed) % 3 != 1:
        return []
    return [t for t in ALL_34_TILES if is_winning_hand(concealed + [t], melds)]


def evaluate_fan(
    concealed: list[str],
    melds: list[dict[str, Any]],
    *,
    is_zimo: bool = False,
    is_gang_flower: bool = False,
) -> tuple[int, list[str]]:
    sp, dragon_sp = is_seven_pairs(concealed, melds)
    all_tiles = list(concealed) + [t for m in melds for t in m["tiles"]]
    suits = {tile_suit(t) for t in all_tiles}
    num_suits = suits - {"z"}
    has_honors = "z" in suits

    fans: list[tuple[str, int]] = []
    if dragon_sp:
        fans.append(("龙七对", 8))
    elif sp:
        fans.append(("七对", 4))
    else:
        open_all_pungs = all(m["type"] in ("pong", "ming_gang", "an_gang", "jia_gang") for m in melds)
        if open_all_pungs and is_standard_hu(concealed, require_all_pungs=True):
            fans.append(("碰碰胡", 2))
        else:
            fans.append(("平胡", 1))

    if not num_suits and has_honors:
        fans.append(("字一色", 8))
    elif len(num_suits) == 1 and not has_honors:
        fans.append(("清一色", 6))
    elif len(num_suits) == 1 and has_honors:
        fans.append(("混一色", 3))

    has_open_meld = any(m["type"] != "an_gang" for m in melds)
    if not has_open_meld and not sp:
        fans.append(("门前清", 1))
    if is_zimo:
        fans.append(("自摸", 1))
    if is_gang_flower:
        fans.append(("杠上开花", 2))

    total = sum(v for _, v in fans)
    return max(1, total), [f"{name}({v}番)" for name, v in fans]


def _suggest_discard(concealed: list[str], melds: list[dict[str, Any]]) -> str:
    uniq = sorted(set(concealed), key=lambda t: TILE_ORDER[t])
    best_tile = uniq[0]
    best_score = -10**9
    cnt = Counter(concealed)

    for cand in uniq:
        rem = list(concealed)
        rem.remove(cand)
        waits = find_waiting_tiles(rem, melds)
        if waits:
            sc = 1000 + len(waits) * 50
        else:
            sc = -(cnt[cand] - 1) * 30
            s = tile_suit(cand)
            if s == "z":
                sc += 18 if cnt[cand] == 1 else -10
            else:
                n = tile_num(cand) or 5
                adj = (1 if n > 1 and cnt[f"{n - 1}{s}"] > 0 else 0) + (1 if n < 9 and cnt[f"{n + 1}{s}"] > 0 else 0)
                sc -= int(adj * 20)
                if n in (1, 9) and adj == 0:
                    sc += 8
        if sc > best_score:
            best_score = sc
            best_tile = cand
    return best_tile


def _chi_options(hand: list[str], tile: str) -> list[list[str]]:
    s = tile_suit(tile)
    n = tile_num(tile)
    if s not in ("m", "p", "s") or n is None:
        return []
    cnt = Counter(hand)
    opts: list[list[str]] = []
    for a, b in ((n - 2, n - 1), (n - 1, n + 1), (n + 1, n + 2)):
        if 1 <= a <= 9 and 1 <= b <= 9:
            ta, tb = f"{a}{s}", f"{b}{s}"
            if cnt[ta] > 0 and cnt[tb] > 0:
                opts.append([ta, tb])
    return opts


class MahjongGame(BaseGame):
    meta = GameMeta(
        key="mahjong",
        name="中国麻将",
        en_name="Chinese Mahjong",
        category="牌类",
        min_players=2,
        max_players=4,
        default_players=4,
        description="136 张牌墙，吃/碰/明暗加杠/自摸/点炮胡、过水不胡、--mode xuezhan 四川血战到底与经典番型",
    )

    async def play(self) -> GameResult:
        n_players = len(self.seats)
        mode = str(self.options.get("mode", "standard")).strip().lower()
        if mode not in ("standard", "xuezhan"):
            mode = "standard"

        wall = build_136_wall()
        self.rng.shuffle(wall)

        hands: list[list[str]] = [sort_tiles([wall.pop(0) for _ in range(13)]) for _ in range(n_players)]
        melds: list[list[dict[str, Any]]] = [[] for _ in range(n_players)]
        discards: list[list[str]] = [[] for _ in range(n_players)]
        scores = {s.info.name: 0.0 for s in self.seats}
        hu_done: list[bool] = [False] * n_players
        hu_records: list[dict[str, Any]] = []
        passed_hu_lock: list[bool] = [False] * n_players  # 过水不胡锁

        wind_labels = ["东", "南", "西", "北"]
        last_discard: dict[str, Any] | None = None
        last_draw_tile: str | None = None

        def active_indices() -> list[int]:
            return [i for i in range(n_players) if not hu_done[i]]

        def next_active(from_idx: int) -> int | None:
            for offset in range(1, n_players + 1):
                cand = (from_idx + offset) % n_players
                if not hu_done[cand]:
                    return cand
            return None

        def snap(current_idx: int, status: str, reveal_all: bool = False, win_info: dict[str, Any] | None = None) -> dict[str, Any]:
            players_view: list[dict[str, Any]] = []
            for i, seat in enumerate(self.seats):
                show_hand = reveal_all or hu_done[i] or not self.has_human or seat.info.is_human
                waits = find_waiting_tiles(hands[i], melds[i]) if (not hu_done[i] and len(hands[i]) % 3 == 1 and show_hand) else []
                p_hu = next((h for h in hu_records if h["winner"] == seat.info.name), None)
                players_view.append(
                    {
                        "name": seat.info.name,
                        "wind": wind_labels[i % 4],
                        "hand": sort_tiles(hands[i]) if show_hand else ["BACK"] * len(hands[i]),
                        "hand_count": len(hands[i]),
                        "melds": list(melds[i]),
                        "discards": list(discards[i]),
                        "waiting": waits,
                        "hu_done": hu_done[i],
                        "hu_info": p_hu,
                        "score": scores[seat.info.name],
                        "is_human": seat.info.is_human,
                    }
                )
            return {
                "mode": mode,
                "wall_remaining": len(wall),
                "players": players_view,
                "current_player": self.seats[current_idx].info.name,
                "last_discard": last_discard,
                "last_draw": last_draw_tile if (reveal_all or not self.has_human) else None,
                "win_info": win_info or (hu_records[-1] if hu_records else None),
                "hu_records": list(hu_records),
                "status": status,
            }

        mode_label = "四川血战到底" if mode == "xuezhan" else "标准局"
        await self.emit(
            "game_start",
            {
                "title": f"中国麻将 · {mode_label}（136 张 / {n_players} 人局）",
                "players": [s.info.to_dict() for s in self.seats],
                "state": snap(0, f"牌墙就绪（余 {len(wall)} 张），东家先摸牌"),
            },
        )

        current = 0
        need_draw = True
        gang_flower = False
        turn_no = 0

        while turn_no < 340:
            if len(active_indices()) <= 1:
                break
            if hu_done[current]:
                nxt = next_active(current)
                if nxt is None:
                    break
                current = nxt
                need_draw = True
                gang_flower = False

            turn_no += 1
            seat = self.seats[current]
            # Own turn resets 过水不胡 lock
            passed_hu_lock[current] = False

            if need_draw:
                if not wall:
                    break
                drawn = wall.pop(-1) if gang_flower else wall.pop(0)
                hands[current].append(drawn)
                hands[current] = sort_tiles(hands[current])
                last_draw_tile = drawn
            else:
                drawn = ""

            player_won_zimo = False
            while True:
                legal_self: list[dict[str, Any]] = []
                if need_draw and is_winning_hand(hands[current], melds[current]):
                    legal_self.append({"action": "zimo", "tile": drawn})

                cnt = Counter(hands[current])
                if wall:
                    for t, c in cnt.items():
                        if c == 4:
                            legal_self.append({"action": "an_gang", "tile": t})
                    for m in melds[current]:
                        if m["type"] == "pong" and cnt[m["tiles"][0]] >= 1:
                            legal_self.append({"action": "jia_gang", "tile": m["tiles"][0]})

                uniq_hand = sorted(set(hands[current]), key=lambda t: TILE_ORDER[t])
                for t in uniq_hand:
                    legal_self.append({"action": "discard", "tile": t})

                suggested_tile = _suggest_discard(hands[current], melds[current])
                special_desc = [a for a in legal_self if a["action"] != "discard"]
                special_labels = [f"{a['action']}:{a['tile']}" for a in special_desc]
                prompt = (
                    f"中国麻将[{mode_label}]第 {turn_no} 巡，你是 {seat.info.name}（{wind_labels[current % 4]}家），牌墙余 {len(wall)} 张。\n"
                    f"摸牌：{drawn or '无（刚吃/碰）'} | 手牌：{' '.join(hands[current])}\n"
                    f"已副露：{melds[current]}\n"
                    f"可执行动作：打出一张手牌" + (f"，或特殊动作 {special_labels}" if special_labels else "")
                )

                valid_set = {(a["action"], a["tile"]) for a in legal_self}

                def validate_self(a: dict[str, Any], allowed: set[tuple[str, str]] = valid_set) -> tuple[bool, str]:
                    act = str(a.get("action", "discard")).strip().lower()
                    tile = str(a.get("tile", "")).strip()
                    if act == "zimo" and any(x[0] == "zimo" for x in allowed):
                        return True, ""
                    return ((act, tile) in allowed), f"非法动作 ({act}, {tile})"

                resp = await self.ask(
                    seat,
                    round_no=turn_no,
                    phase="turn",
                    prompt=prompt,
                    schema_hint='{"action": "discard", "tile": "1m"} 或 {"action": "zimo"}',
                    fallback_action={"action": "discard", "tile": suggested_tile},
                    validator=validate_self,
                    legal_actions=legal_self,
                    context={"suggested_action": {"action": "discard", "tile": suggested_tile}},
                )
                act = str(resp.action.get("action", "discard")).strip().lower()
                tile = str(resp.action.get("tile", drawn)).strip()

                if act == "zimo":
                    fan, pats = evaluate_fan(hands[current], melds[current], is_zimo=True, is_gang_flower=gang_flower)
                    pts = float(fan * 10)
                    payers = [i for i in active_indices() if i != current]
                    for p_i in payers:
                        scores[self.seats[p_i].info.name] -= pts
                    scores[seat.info.name] += pts * len(payers)
                    hu_done[current] = True
                    rec = {"winner": seat.info.name, "type": "自摸", "tile": drawn, "fan": fan, "patterns": pats, "order": len(hu_records) + 1}
                    hu_records.append(rec)
                    player_won_zimo = True
                    msg = f"🎉 {seat.info.name} 自摸 {TILE_ZH.get(drawn, drawn)}({drawn}) 胡牌！{fan} 番：{' + '.join(pats)}"
                    self.broadcast(msg)
                    await self.emit("action", {"message": msg, "state": snap(current, msg, reveal_all=(mode == "standard"), win_info=rec)}, actor=seat.info.name, thought=resp.thought)
                    break

                if act == "an_gang":
                    for _ in range(4):
                        hands[current].remove(tile)
                    melds[current].append({"type": "an_gang", "tiles": [tile] * 4})
                    msg = f"{seat.info.name} 暗杠 {TILE_ZH.get(tile, tile)}({tile})，补摸杠尾牌"
                    self.broadcast(msg, exclude={seat.info.player_id})
                    await self.emit("action", {"message": msg, "state": snap(current, msg)}, actor=seat.info.name, thought=resp.thought)
                    if not wall:
                        break
                    drawn = wall.pop(-1)
                    hands[current].append(drawn)
                    hands[current] = sort_tiles(hands[current])
                    need_draw = True
                    gang_flower = True
                    continue

                if act == "jia_gang":
                    hands[current].remove(tile)
                    for m in melds[current]:
                        if m["type"] == "pong" and m["tiles"][0] == tile:
                            m["type"] = "jia_gang"
                            m["tiles"].append(tile)
                            break
                    msg = f"{seat.info.name} 加杠 {TILE_ZH.get(tile, tile)}({tile})，补摸杠尾牌"
                    self.broadcast(msg, exclude={seat.info.player_id})
                    await self.emit("action", {"message": msg, "state": snap(current, msg)}, actor=seat.info.name, thought=resp.thought)
                    if not wall:
                        break
                    drawn = wall.pop(-1)
                    hands[current].append(drawn)
                    hands[current] = sort_tiles(hands[current])
                    need_draw = True
                    gang_flower = True
                    continue

                # Discard
                hands[current].remove(tile)
                discards[current].append(tile)
                last_discard = {"player": seat.info.name, "tile": tile}
                gang_flower = False
                msg = f"{seat.info.name} 打出 {TILE_ZH.get(tile, tile)}({tile})"
                self.broadcast(msg, exclude={seat.info.player_id})
                nxt_preview = next_active(current)
                await self.emit(
                    "action",
                    {"message": msg, "tile": tile, "state": snap(nxt_preview if nxt_preview is not None else current, msg)},
                    actor=seat.info.name,
                    thought=resp.thought,
                )
                break

            if player_won_zimo:
                if mode == "standard" or len(active_indices()) <= 1:
                    break
                nxt = next_active(current)
                if nxt is None:
                    break
                current = nxt
                need_draw = True
                gang_flower = False
                continue

            if not wall:
                break

            # Reaction window (only active non-Hu players; respects 过水不胡)
            discarded = last_discard["tile"]  # type: ignore[index]
            claimed = False
            any_hu_this_discard = False

            for offset in range(1, n_players):
                p_idx = (current + offset) % n_players
                if hu_done[p_idx] or passed_hu_lock[p_idx]:
                    continue
                if is_winning_hand(hands[p_idx] + [discarded], melds[p_idx]):
                    p_seat = self.seats[p_idx]
                    fan_est, pat_est = evaluate_fan(hands[p_idx] + [discarded], melds[p_idx], is_zimo=False)
                    resp_r = await self.ask(
                        p_seat,
                        round_no=turn_no,
                        phase="react_hu",
                        prompt=f"{seat.info.name} 打出 {discarded}，可点炮胡（{fan_est}番：{' + '.join(pat_est)}）！选 pass 将触发过水不胡锁。",
                        schema_hint='{"action": "hu"} 或 {"action": "pass"}',
                        fallback_action={"action": "hu"},
                        validator=lambda a: (str(a.get("action", "")).lower() in ("hu", "pass"), "需选择 hu 或 pass"),
                        legal_actions=[{"action": "hu"}, {"action": "pass"}],
                    )
                    if str(resp_r.action.get("action", "")).lower() == "hu":
                        hands[p_idx] = sort_tiles(hands[p_idx] + [discarded])
                        pts = float(fan_est * 10)
                        scores[p_seat.info.name] += pts
                        scores[seat.info.name] -= pts
                        hu_done[p_idx] = True
                        rec = {
                            "winner": p_seat.info.name,
                            "loser": seat.info.name,
                            "type": "点炮胡",
                            "tile": discarded,
                            "fan": fan_est,
                            "patterns": pat_est,
                            "order": len(hu_records) + 1,
                        }
                        hu_records.append(rec)
                        any_hu_this_discard = True
                        claimed = True
                        msg = f"🎉 {p_seat.info.name} 点炮胡 {seat.info.name} 的 {TILE_ZH.get(discarded, discarded)}({discarded})！{fan_est} 番：{' + '.join(pat_est)}"
                        self.broadcast(msg)
                        await self.emit("action", {"message": msg, "state": snap(p_idx, msg, reveal_all=(mode == "standard"), win_info=rec)}, actor=p_seat.info.name, thought=resp_r.thought)
                        if mode == "standard":
                            break
                    else:
                        passed_hu_lock[p_idx] = True

            if any_hu_this_discard:
                if mode == "standard" or len(active_indices()) <= 1:
                    break
                nxt = next_active(current)
                if nxt is None:
                    break
                current = nxt
                need_draw = True
                gang_flower = False
                continue

            # Ming-Gang / Pong
            for offset in range(1, n_players):
                p_idx = (current + offset) % n_players
                if hu_done[p_idx]:
                    continue
                c = hands[p_idx].count(discarded)
                if c < 2:
                    continue
                opts: list[dict[str, Any]] = []
                if c == 3 and wall:
                    opts.append({"action": "gang", "tile": discarded})
                opts.append({"action": "pong", "tile": discarded})
                opts.append({"action": "pass"})
                p_seat = self.seats[p_idx]
                valid_acts = {o["action"] for o in opts}
                resp_r = await self.ask(
                    p_seat,
                    round_no=turn_no,
                    phase="react_pong",
                    prompt=f"{seat.info.name} 打出 {discarded}，你可选择 {sorted(valid_acts)}。手牌：{' '.join(hands[p_idx])}",
                    schema_hint='{"action": "pong"} / {"action": "gang"} / {"action": "pass"}',
                    fallback_action={"action": "pass"},
                    validator=lambda a, vs=valid_acts: (str(a.get("action", "")).lower() in vs, f"需在 {vs} 中选择"),
                    legal_actions=opts,
                )
                r_act = str(resp_r.action.get("action", "pass")).lower()
                if r_act == "gang" and c == 3:
                    discards[current].pop()
                    for _ in range(3):
                        hands[p_idx].remove(discarded)
                    melds[p_idx].append({"type": "ming_gang", "tiles": [discarded] * 4, "from": seat.info.name})
                    msg = f"{p_seat.info.name} 明杠 {TILE_ZH.get(discarded, discarded)}({discarded})"
                    self.broadcast(msg, exclude={p_seat.info.player_id})
                    await self.emit("action", {"message": msg, "state": snap(p_idx, msg)}, actor=p_seat.info.name, thought=resp_r.thought)
                    current = p_idx
                    need_draw = True
                    gang_flower = True
                    claimed = True
                    break
                if r_act == "pong":
                    discards[current].pop()
                    for _ in range(2):
                        hands[p_idx].remove(discarded)
                    melds[p_idx].append({"type": "pong", "tiles": [discarded] * 3, "from": seat.info.name})
                    msg = f"{p_seat.info.name} 碰 {TILE_ZH.get(discarded, discarded)}({discarded})"
                    self.broadcast(msg, exclude={p_seat.info.player_id})
                    await self.emit("action", {"message": msg, "state": snap(p_idx, msg)}, actor=p_seat.info.name, thought=resp_r.thought)
                    current = p_idx
                    need_draw = False
                    gang_flower = False
                    claimed = True
                    break

            # Chi (standard mode only, next active player)
            if not claimed and mode == "standard":
                next_idx = next_active(current)
                if next_idx is not None:
                    chi_opts = _chi_options(hands[next_idx], discarded)
                    if chi_opts:
                        p_seat = self.seats[next_idx]
                        legal_chi = [{"action": "chi", "with": pair} for pair in chi_opts] + [{"action": "pass"}]
                        resp_c = await self.ask(
                            p_seat,
                            round_no=turn_no,
                            phase="react_chi",
                            prompt=f"上家 {seat.info.name} 打出 {discarded}，你可吃牌组合：{chi_opts} 或 pass。",
                            schema_hint='{"action": "chi", "with": ["2m", "3m"]} 或 {"action": "pass"}',
                            fallback_action={"action": "pass"},
                            validator=lambda a, co=chi_opts: (
                                str(a.get("action", "")).lower() == "pass"
                                or (str(a.get("action", "")).lower() == "chi" and sorted(a.get("with", [])) in [sorted(x) for x in co]),
                                "请选择合法的吃牌组合或 pass",
                            ),
                            legal_actions=legal_chi,
                        )
                        if str(resp_c.action.get("action", "pass")).lower() == "chi":
                            pair = resp_c.action.get("with") or chi_opts[0]
                            discards[current].pop()
                            for pt in pair:
                                hands[next_idx].remove(pt)
                            seq = sort_tiles([discarded, pair[0], pair[1]])
                            melds[next_idx].append({"type": "chi", "tiles": seq, "from": seat.info.name})
                            msg = f"{p_seat.info.name} 吃 {''.join(seq)}"
                            self.broadcast(msg, exclude={p_seat.info.player_id})
                            await self.emit("action", {"message": msg, "state": snap(next_idx, msg)}, actor=p_seat.info.name, thought=resp_c.thought)
                            current = next_idx
                            need_draw = False
                            gang_flower = False
                            claimed = True

            if not claimed:
                nxt = next_active(current)
                if nxt is None:
                    break
                current = nxt
                need_draw = True
                gang_flower = False

        if hu_records:
            max_sc = max(scores.values())
            winners = [nm for nm, sc in scores.items() if sc == max_sc]
            rec_desc = "；".join(f"第{r['order']}胡 {r['winner']}({r['type']} {r['fan']}番)" for r in hu_records)
            summary = f"中国麻将[{mode_label}]结束！{rec_desc}。得分王：{'/'.join(winners)}（{max_sc:+.0f}分）。"
        else:
            winners = []
            summary = f"中国麻将[{mode_label}]牌墙摸尽，本局荒庄流局。"

        await self.emit(
            "game_end",
            {"winners": winners, "scores": scores, "summary": summary, "state": snap(0, summary, reveal_all=True)},
        )
        return self.make_result(
            winners=winners,
            scores=scores,
            summary=summary,
            stats={"mode": mode, "wall_remaining": len(wall), "hu_records": hu_records, "turns": turn_no},
        )
