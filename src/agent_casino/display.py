"""Rich terminal display for Agent Casino v1.0 live matches, 20-game catalog, interviews, and Elo ladder."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import GameEvent, GameMeta, GameResult


class TerminalDisplay:
    def __init__(self, *, quiet: bool = False, show_thoughts: bool = True, console: Console | None = None) -> None:
        self.quiet = quiet
        self.show_thoughts = show_thoughts
        self.console = console or Console()

    def info(self, msg: str) -> None:
        if not self.quiet:
            self.console.print(f"[bold cyan]ℹ[/bold cyan] {msg}")

    def warn(self, msg: str) -> None:
        self.console.print(f"[bold yellow]⚠[/bold yellow] {msg}")

    def on_event(self, ev: GameEvent) -> None:
        if self.quiet:
            return
        payload = ev.payload
        if ev.kind == "game_start":
            title = payload.get("title", ev.game)
            players = payload.get("players", [])
            p_str = " · ".join(f"{p['name']}({p['seat_kind']})" for p in players)
            self.console.print(
                Panel.fit(
                    f"[bold magenta]{title}[/bold magenta]\n[dim]席位：{p_str}[/dim]",
                    border_style="bright_magenta",
                    title="🎰 Agent Casino v1.0",
                )
            )
            return

        if ev.kind == "interview":
            ivs = payload.get("interviews") or []
            if ivs:
                body = "\n".join(f"• [bold]{it['player']}[/bold]（{it['role']}）：「{it['quote']}」" for it in ivs)
                self.console.print(Panel(body, border_style="cyan", title="🎤 赛后采访"))
            return

        msg = payload.get("message") or payload.get("summary") or ""
        if not msg:
            return
        badge_style = {
            "action": "green",
            "chat": "cyan",
            "phase": "yellow",
            "round_end": "bright_blue",
            "game_end": "bold magenta",
        }.get(ev.kind, "white")
        prefix = f"[{badge_style}]#{ev.seq:03d}[/{badge_style}]"
        if ev.actor:
            self.console.print(f"{prefix} [bold]{ev.actor}[/bold]: {msg}")
        else:
            self.console.print(f"{prefix} {msg}")

        if self.show_thoughts and ev.thought:
            t_line = ev.thought.replace("\n", " ").strip()
            if len(t_line) > 120:
                t_line = t_line[:120] + "…"
            self.console.print(f"     [dim italic]💭 {t_line}[/dim italic]")

    def show_result(self, result: GameResult) -> None:
        if self.quiet:
            return
        table = Table(title=f"🏆 对局结算 — {result.game_name}", show_lines=False, border_style="magenta")
        table.add_column("玩家", style="bold")
        table.add_column("席位", style="cyan")
        table.add_column("风格/模型", style="dim")
        table.add_column("得分", justify="right", style="green")
        table.add_column("结果", justify="center")
        w_set = set(result.winners)
        for p in result.players:
            sc = result.scores.get(p.name, 0.0)
            res_txt = Text("🏆 WIN", style="bold yellow") if p.name in w_set else Text("—", style="dim")
            table.add_row(p.name, p.seat_kind, p.style, f"{sc:+.1f}", res_txt)

        self.console.print()
        self.console.print(table)
        self.console.print(Panel(result.summary, border_style="green", title="战报摘要"))
        if result.replay_jsonl or result.replay_md:
            self.console.print(f"[dim]JSONL 战报: {result.replay_jsonl}[/dim]")
            self.console.print(f"[dim]Markdown 战报: {result.replay_md}[/dim]")


def print_games_table(metas: list[GameMeta], console: Console | None = None) -> None:
    con = console or Console()
    table = Table(
        title=f"🎰 Agent Casino v1.0 — 内置 {len(metas)} 款确定性桌游竞技场",
        border_style="bright_magenta",
        show_lines=True,
    )
    table.add_column("#", justify="right", style="dim", width=3)
    table.add_column("游戏标识", style="bold cyan", no_wrap=True)
    table.add_column("名称", style="bold white", no_wrap=True)
    table.add_column("分类", style="yellow", no_wrap=True)
    table.add_column("人数", style="green", no_wrap=True)
    table.add_column("特色规则")
    for idx, m in enumerate(metas, start=1):
        table.add_row(str(idx), m.key, f"{m.name} ({m.en_name})", m.category, m.players_label(), m.description)
    con.print(table)


def print_stats_table(stats: dict[str, Any], console: Console | None = None) -> None:
    con = console or Console()
    con.print(
        Panel.fit(
            f"累计战报场次：[bold green]{stats['total_games']}[/bold green] · 跨 20 款游戏多人配对 Elo（初始 1200，K=24/(N-1)）",
            title="🏆 Agent Casino 跨局 Elo 天梯榜",
            border_style="bright_magenta",
        )
    )
    if stats["leaderboard"]:
        lt = Table(title="全站 Elo 段位排行榜", border_style="magenta", show_lines=True)
        lt.add_column("#", justify="right", style="dim", width=3)
        lt.add_column("段位", style="bold yellow", no_wrap=True)
        lt.add_column("玩家", style="bold white", no_wrap=True)
        lt.add_column("Elo", justify="right", style="bold cyan")
        lt.add_column("场次", justify="right")
        lt.add_column("总胜率", justify="right", style="green")
        lt.add_column("拿手项目", style="bright_blue")
        lt.add_column("跨品类数据", style="dim")
        for idx, row in enumerate(stats["leaderboard"], start=1):
            lt.add_row(
                str(idx),
                row.get("tier", "🥈黄金"),
                row["name"],
                f"{row.get('elo', 1200.0):.1f}",
                str(row["games"]),
                f"{row['win_rate']:.1f}% ({row['wins']}胜)",
                row.get("best_game", "—"),
                row.get("highlights", "—"),
            )
        con.print(lt)
    if stats["by_game"]:
        gt = Table(title="各游戏开局场次", border_style="cyan")
        gt.add_column("游戏", style="bold")
        gt.add_column("场次", justify="right")
        for g, cnt in sorted(stats["by_game"].items(), key=lambda x: -x[1]):
            gt.add_row(g, str(cnt))
        con.print(gt)
