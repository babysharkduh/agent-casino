"""JSONL event log, Chinese Markdown battle reports (with post-game interviews), and chronological Multiplayer Elo leaderboard."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .models import GameResult

DEFAULT_REPLAY_DIR = Path.home() / ".agent-casino" / "replays"


def resolve_replay_dir(replay_dir: str | Path | None = None) -> Path:
    path = Path(replay_dir).expanduser() if replay_dir else DEFAULT_REPLAY_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def elo_tier_badge(elo: float) -> str:
    if elo >= 1320:
        return "👑宗师"
    if elo >= 1260:
        return "💎大师"
    if elo >= 1220:
        return "🥇钻石"
    if elo >= 1180:
        return "🥈黄金"
    return "🥉白银"


def render_markdown_report(result: GameResult) -> str:
    lines: list[str] = [
        f"# 🎰 Agent Casino 战报：{result.game_name} (`{result.game}`)",
        "",
        f"- **对局 ID**：`{result.game_id}`",
        f"- **开始时间**：{result.started_at}",
        f"- **结束时间**：{result.ended_at}",
        f"- **胜者**：{', '.join(result.winners) if result.winners else '平局 / 流局'}",
        f"- **总结**：{result.summary}",
        "",
        "## 参战席位与结算",
        "",
        "| 玩家 | 席位类型 | 风格/模型 | 得分 | 结果 |",
        "| --- | --- | --- | ---: | --- |",
    ]
    winner_set = set(result.winners)
    for p in result.players:
        sc = result.scores.get(p.name, 0.0)
        badge = "🏆 胜" if p.name in winner_set else "—"
        lines.append(f"| {p.name} | `{p.seat_kind}` | `{p.style}` | {sc:+.1f} | {badge} |")

    if result.interviews:
        lines.extend(["", "## 🎤 赛后采访", ""])
        for iv in result.interviews:
            lines.append(f"- **{iv.get('player', '')}**（{iv.get('role', '')}）：「{iv.get('quote', '')}」")

    if result.stats:
        lines.extend(["", "## 对局统计", "", "```json", json.dumps(result.stats, ensure_ascii=False, indent=2), "```"])

    lines.extend(["", "## 关键进程回放", ""])
    for ev in result.events:
        msg = ev.payload.get("message") or ev.payload.get("summary") or ev.payload.get("title") or ""
        if not msg:
            continue
        actor = f"**{ev.actor}** " if ev.actor else ""
        lines.append(f"- `#{ev.seq:03d}` [{ev.kind}] {actor}{msg}")
        if ev.thought:
            short_t = ev.thought.replace("\n", " ").strip()
            if len(short_t) > 160:
                short_t = short_t[:160] + "…"
            lines.append(f"  - *内心 OS*：{short_t}")

    lines.append("")
    return "\n".join(lines)


def save_replay(result: GameResult, replay_dir: str | Path | None = None) -> tuple[Path, Path]:
    out_dir = resolve_replay_dir(replay_dir)
    jsonl_path = out_dir / f"{result.game_id}.jsonl"
    md_path = out_dir / f"{result.game_id}.md"

    result.replay_jsonl = str(jsonl_path)
    result.replay_md = str(md_path)

    with jsonl_path.open("w", encoding="utf-8") as fh:
        header = {
            "record_type": "meta",
            "game_id": result.game_id,
            "game": result.game,
            "game_name": result.game_name,
            "started_at": result.started_at,
            "ended_at": result.ended_at,
            "players": [p.to_dict() for p in result.players],
            "winners": result.winners,
            "scores": result.scores,
            "summary": result.summary,
            "stats": result.stats,
            "interviews": result.interviews,
        }
        fh.write(json.dumps(header, ensure_ascii=False) + "\n")
        for ev in result.events:
            rec = {"record_type": "event", **ev.to_dict()}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    md_path.write_text(render_markdown_report(result), encoding="utf-8")
    return jsonl_path, md_path


def list_replays(replay_dir: str | Path | None = None) -> list[dict[str, Any]]:
    out_dir = resolve_replay_dir(replay_dir)
    items: list[dict[str, Any]] = []
    for path in sorted(out_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            with path.open("r", encoding="utf-8") as fh:
                first = fh.readline().strip()
            if not first:
                continue
            meta = json.loads(first)
            meta["jsonl_path"] = str(path)
            md_p = path.with_suffix(".md")
            meta["md_path"] = str(md_p) if md_p.exists() else ""
            items.append(meta)
        except Exception:  # noqa: BLE001
            continue
    return items


def load_replay(replay_ref: str, replay_dir: str | Path | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    p = Path(replay_ref).expanduser()
    if not p.exists():
        out_dir = resolve_replay_dir(replay_dir)
        cand = out_dir / (replay_ref if replay_ref.endswith(".jsonl") else f"{replay_ref}.jsonl")
        if cand.exists():
            p = cand
        else:
            matches = sorted(out_dir.glob(f"*{replay_ref}*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True)
            if not matches:
                raise FileNotFoundError(f"未找到战报 '{replay_ref}'（目录：{out_dir}）")
            p = matches[0]

    meta: dict[str, Any] = {}
    events: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("record_type") == "meta":
                meta = rec
            elif rec.get("record_type") == "event":
                rec.pop("record_type", None)
                events.append(rec)
    return meta, events


def compute_leaderboard(replay_dir: str | Path | None = None) -> dict[str, Any]:
    """Chronological (oldest->newest) multiplayer pairwise Elo across all >=2-player games (init=1200, K=24/(N-1))."""
    replays = list_replays(replay_dir)
    # Sort chronologically oldest -> newest by started_at then game_id
    chrono = sorted(replays, key=lambda r: (str(r.get("started_at", "")), str(r.get("game_id", ""))))

    by_game: dict[str, int] = defaultdict(int)
    elo: dict[str, float] = {}
    stats_by_player: dict[str, dict[str, Any]] = {}

    for r in chrono:
        g = str(r.get("game", "unknown"))
        by_game[g] += 1
        winners = set(r.get("winners") or [])
        scores = r.get("scores") or {}
        plist = [p for p in (r.get("players") or []) if isinstance(p, dict) and p.get("name")]

        for p in plist:
            nm = str(p["name"])
            if nm not in elo:
                elo[nm] = 1200.0
            entry = stats_by_player.setdefault(
                nm,
                {
                    "name": nm,
                    "seat_kind": p.get("seat_kind", ""),
                    "games": 0,
                    "wins": 0,
                    "total_score": 0.0,
                    "game_wins": defaultdict(int),
                    "game_plays": defaultdict(int),
                    "best_elo": 1200.0,
                },
            )
            entry["games"] += 1
            entry["game_plays"][g] += 1
            if nm in winners:
                entry["wins"] += 1
                entry["game_wins"][g] += 1
            entry["total_score"] += float(scores.get(nm, 0.0))

        # Multiplayer pairwise Elo for all >=2-player games
        names = [str(p["name"]) for p in plist]
        n = len(names)
        if n >= 2:
            k_pair = 24.0 / (n - 1)
            deltas = {nm: 0.0 for nm in names}
            # Rank key: (is_winner, score)
            rank_val = {nm: (1 if nm in winners else 0, float(scores.get(nm, 0.0))) for nm in names}
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = names[i], names[j]
                    ra, rb = elo[a], elo[b]
                    ea = 1.0 / (1.0 + 10.0 ** ((rb - ra) / 400.0))
                    eb = 1.0 - ea
                    if rank_val[a] > rank_val[b]:
                        sa, sb = 1.0, 0.0
                    elif rank_val[a] < rank_val[b]:
                        sa, sb = 0.0, 1.0
                    else:
                        sa, sb = 0.5, 0.5
                    deltas[a] += k_pair * (sa - ea)
                    deltas[b] += k_pair * (sb - eb)
            for nm in names:
                elo[nm] += deltas[nm]
                if elo[nm] > stats_by_player[nm]["best_elo"]:
                    stats_by_player[nm]["best_elo"] = elo[nm]

    leaderboard: list[dict[str, Any]] = []
    for nm, ent in stats_by_player.items():
        rating = round(elo.get(nm, 1200.0), 1)
        g_wins: dict[str, int] = dict(ent["game_wins"])
        g_plays: dict[str, int] = dict(ent["game_plays"])
        if g_wins:
            best_g = max(g_wins.items(), key=lambda x: (x[1], -g_plays.get(x[0], 0)))[0]
            best_g_label = f"{best_g} ({g_wins[best_g]}/{g_plays[best_g]}胜)"
        elif g_plays:
            top_p = max(g_plays.items(), key=lambda x: x[1])[0]
            best_g_label = f"{top_p} ({g_plays[top_p]}局)"
        else:
            best_g_label = "—"

        distinct_games = len(g_plays)
        highlight = f"涉猎 {distinct_games} 款 · 峰值 {ent['best_elo']:.0f} · 累计分 {ent['total_score']:+.0f}"
        leaderboard.append(
            {
                "name": nm,
                "seat_kind": ent["seat_kind"],
                "elo": rating,
                "tier": elo_tier_badge(rating),
                "games": ent["games"],
                "wins": ent["wins"],
                "win_rate": round(ent["wins"] / max(1, ent["games"]) * 100.0, 1),
                "total_score": round(ent["total_score"], 1),
                "best_game": best_g_label,
                "highlights": highlight,
            }
        )

    leaderboard.sort(key=lambda x: (x["elo"], x["wins"], x["total_score"]), reverse=True)
    return {
        "total_games": len(replays),
        "by_game": dict(by_game),
        "leaderboard": leaderboard,
    }


def aggregate_stats(replay_dir: str | Path | None = None) -> dict[str, Any]:
    """Backwards-compatible alias returning the full Elo leaderboard & per-game counts."""
    return compute_leaderboard(replay_dir)
