"""CLI entrypoint (`casino`) for Agent Casino v1.0 (20 games + variants + persona + interview + Elo ladder)."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
import webbrowser
from typing import Sequence

from rich.console import Console
from rich.table import Table

from .display import print_games_table, print_stats_table
from .games import GAME_REGISTRY, list_game_metas
from .herdr import HerdrClient, HerdrError
from .models import PERSONAS
from .replay import compute_leaderboard, list_replays, load_replay
from .runner import run_match
from .seats import parse_seats_arg
from .web import WebDashboardServer

SEAT_HELP = """席位语法（--seats，逗号分隔，可混搭，均支持 :别名）：
  attach:<标签/Agent名/PaneID>[:别名]   跨全部 Workspace 附着已运行的 Herdr 会话（不新开、不关闭，禁自附着）
  herdr:<kind>[:别名]                  自动新开独立 Tab + 平衡网格分屏拉起 Agent（默认 cwd=~）
  human[:别名]                         人类亲自上桌（支持浏览器点击/棋盘落子 + 终端输入并行，防剧透脱敏）
  mock[:别名[:风格]]                   零 Token 策略机器人（balanced/aggressive/passive/betrayer/tit_for_tat/cooperator）"""


def _games_epilog() -> str:
    metas = list_game_metas()
    lines = [f"内置 {len(metas)} 款游戏："]
    for m in metas:
        lines.append(f"  {m.key:<18} {m.name} ({m.players_label()}) — {m.description}")
    lines.append("")
    lines.append(SEAT_HELP)
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    epilog = _games_epilog()
    parser = argparse.ArgumentParser(
        prog="casino",
        description=f"🎰 Agent Casino — {len(GAME_REGISTRY)} 款多厂商 AI 棋牌桌游与自走棋竞技场 + 浏览器互动观战大屏 + 跨局 Elo 天梯",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("games", help=f"表格列出全部 {len(GAME_REGISTRY)} 款内置游戏及人数/规则")

    p_play = sub.add_parser(
        "play",
        help="启动一局游戏（默认开启本地浏览器观战大屏 --web）",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_play.add_argument("game", choices=list(GAME_REGISTRY.keys()), help=f"要游玩的 {len(GAME_REGISTRY)} 款游戏之一")
    p_play.add_argument("--seats", type=str, default=None, help="逗号分隔的席位列表（省略时自动使用 Mock 机器人）")
    p_play.add_argument("--variant", choices=("nlh", "omaha", "draw5", "stud5"), default=None, help="扑克变体：nlh/omaha/draw5/stud5")
    p_play.add_argument("--blinds-up", type=int, default=0, help="扑克 SNG 锦标赛每 N 手盲注翻倍（0=不涨盲）")
    p_play.add_argument("--mode", choices=("standard", "xuezhan"), default=None, help="麻将模式：standard / xuezhan（四川血战到底）")
    p_play.add_argument("--persona", choices=tuple(PERSONAS.keys()), default="default", help="全局人设：default/trash_talk/pro/drama")
    p_play.add_argument("--interview", action="store_true", default=False, help="终局自动采访冠军与垫底玩家并写入战报")
    p_play.add_argument("--web", dest="web", action="store_true", default=True, help="开启本地浏览器观战大屏（默认开启）")
    p_play.add_argument("--no-web", dest="web", action="store_false", help="关闭浏览器观战大屏")
    p_play.add_argument("--open", dest="open_browser", action="store_true", default=False, help="自动在浏览器中打开观战大屏")
    p_play.add_argument("--keep-web", action="store_true", default=False, help="对局结束后保持网页大屏运行以便回放")
    p_play.add_argument("--port", type=int, default=8765, help="网页大屏端口（默认 8765）")
    p_play.add_argument("--host", type=str, default="127.0.0.1", help="网页大屏监听地址（默认 127.0.0.1）")
    p_play.add_argument("--cwd", type=str, default=None, help="herdr 新开分屏的工作目录（默认 ~）")
    p_play.add_argument("--cleanup", action="store_true", default=False, help="对局结束后仅关闭本次创建的 Herdr 分屏")
    p_play.add_argument("--replay-dir", type=str, default=None, help="战报保存目录（默认 ~/.agent-casino/replays）")
    p_play.add_argument("--board-size", type=int, default=None, help="棋盘尺寸（五子棋 15/9；围棋 9）")
    p_play.add_argument("--rounds", type=int, default=None, help="轮数（囚徒困境/大富翁/三国杀/金铲铲/战棋/背包乱斗）")
    p_play.add_argument("--hands", type=int, default=None, help="手数（扑克/21点）")
    p_play.add_argument("--seed", type=int, default=None, help="随机种子（用于可复现对局）")
    p_play.add_argument("--delay", type=float, default=0.0, help="每步事件播报延时（秒）")
    p_play.add_argument("--quiet", action="store_true", default=False, help="静默模式（仅输出战报路径）")

    sub.add_parser("agents", help="跨全部 Herdr Workspace 列出可附着的 Agent / Tab / Pane")

    p_rep = sub.add_parser("replay", help="列出或回放历史战报（支持网页大屏逐帧回放）")
    p_rep.add_argument("replay_id", nargs="?", default=None, help="战报 ID（或前缀/路径）")
    p_rep.add_argument("--list", dest="list_only", action="store_true", default=False, help="列出所有历史战报")
    p_rep.add_argument("--web", action="store_true", default=False, help="在网页大屏中打开逐帧回放")
    p_rep.add_argument("--open", dest="open_browser", action="store_true", default=False, help="自动打开浏览器")
    p_rep.add_argument("--port", type=int, default=8765, help="网页大屏端口（默认 8765）")
    p_rep.add_argument("--replay-dir", type=str, default=None, help="战报目录")

    p_stats = sub.add_parser("stats", help=f"汇总全 {len(GAME_REGISTRY)} 款游戏跨局 Elo 天梯榜与胜率统计")
    p_stats.add_argument("--replay-dir", type=str, default=None, help="战报目录")

    return parser


async def _cmd_agents() -> int:
    con = Console()
    client = HerdrClient()
    try:
        targets = await client.discover_live_agents()
    except HerdrError as exc:
        con.print(f"[red]Herdr 查询失败：[/red]{exc}")
        return 1
    if not targets:
        con.print("[yellow]当前未检测到运行中的 Herdr Agent / Pane。请先启动 herdr。[/yellow]")
        return 0
    table = Table(title="Herdr 跨 Workspace 运行中会话（可用于 --seats attach:<标识>）", border_style="cyan")
    table.add_column("Space", style="dim")
    table.add_column("Pane ID", style="bold cyan")
    table.add_column("Agent 名", style="green")
    table.add_column("类型", style="magenta")
    table.add_column("Tab 标签")
    table.add_column("状态", style="yellow")
    for t in targets:
        table.add_row(t.workspace_id or "—", t.pane_id or "—", t.agent_name or "—", t.agent_kind or "—", t.tab_label or "—", t.status or "—")
    con.print(table)
    return 0


def _cmd_replay(args: argparse.Namespace) -> int:
    con = Console()
    if args.list_only or not args.replay_id:
        items = list_replays(args.replay_dir)
        if not items:
            con.print("[yellow]暂无历史战报。运行 `casino play mahjong` 即可生成战报。[/yellow]")
            return 0
        table = Table(title="🎞️ 历史战报列表", border_style="magenta")
        table.add_column("战报 ID", style="bold cyan")
        table.add_column("游戏", style="green")
        table.add_column("胜者", style="yellow")
        table.add_column("时间", style="dim")
        table.add_column("摘要")
        for it in items[:30]:
            table.add_row(
                it.get("game_id", ""),
                f"{it.get('game_name', '')} ({it.get('game', '')})",
                ", ".join(it.get("winners") or []) or "平局",
                it.get("started_at", ""),
                (it.get("summary") or "")[:60],
            )
        con.print(table)
        return 0

    meta, events = load_replay(args.replay_id, args.replay_dir)
    if args.web:
        srv = WebDashboardServer(
            host="127.0.0.1",
            port=args.port,
            title=f"Agent Casino 回放 · {meta.get('game_name', meta.get('game', ''))}",
            replay_events=events,
        )
        url = srv.start()
        con.print(f"[bold cyan]🎞️ 战报回放大屏已启动：{url}[/bold cyan]（共 {len(events)} 帧，按 Ctrl+C 退出）")
        if args.open_browser:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            srv.stop()
        return 0

    con.print(f"[bold magenta]{meta.get('game_name')} ({meta.get('game_id')})[/bold magenta]")
    con.print(f"胜者：{', '.join(meta.get('winners') or []) or '平局'}")
    con.print(f"摘要：{meta.get('summary', '')}")
    con.print(f"事件数：{len(events)}（附加 `--web --open` 可在浏览器逐帧回放）")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    # Ensure UTF-8 output on Windows PowerShell / CMD (avoids GBK UnicodeEncodeError on emoji/CJK)
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "games":
        print_games_table(list_game_metas())
        return 0

    if args.command == "stats":
        print_stats_table(compute_leaderboard(args.replay_dir))
        return 0

    if args.command == "agents":
        return asyncio.run(_cmd_agents())

    if args.command == "replay":
        return _cmd_replay(args)

    if args.command == "play":
        try:
            seat_specs = parse_seats_arg(args.seats) if args.seats else None
        except ValueError as exc:
            Console(stderr=True).print(f"[bold red]错误：[/bold red]{exc}")
            return 2

        options: dict[str, object] = {}
        if args.board_size is not None:
            options["board_size"] = args.board_size
        if args.rounds is not None:
            options["rounds"] = args.rounds
        if args.hands is not None:
            options["hands"] = args.hands
        if args.variant is not None:
            options["variant"] = args.variant
        if args.blinds_up:
            options["blinds_up"] = args.blinds_up
        if args.mode is not None:
            options["mode"] = args.mode

        try:
            asyncio.run(
                run_match(
                    args.game,
                    seat_specs,
                    options=options,
                    seed=args.seed,
                    enable_web=args.web,
                    open_browser=args.open_browser,
                    keep_web=args.keep_web,
                    host=args.host,
                    port=args.port,
                    cwd=args.cwd,
                    cleanup=args.cleanup,
                    replay_dir=args.replay_dir,
                    quiet=args.quiet,
                    delay=args.delay,
                    persona=args.persona,
                    interview=args.interview,
                )
            )
            return 0
        except (ValueError, KeyError, HerdrError) as exc:
            Console(stderr=True).print(f"[bold red]错误：[/bold red]{exc}")
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
