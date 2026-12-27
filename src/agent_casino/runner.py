"""Match orchestrator tying together seats, 20 deterministic engines, Rich display, modular Web SSE, interviews & replays."""

from __future__ import annotations

import asyncio
import webbrowser
from pathlib import Path
from typing import Any

from .display import TerminalDisplay
from .games import get_game_class
from .herdr import HerdrClient
from .models import GameEvent, GameResult, SeatSpec
from .replay import save_replay
from .seats import default_mock_seats, fit_seats_to_game, materialize_seats
from .web import WebDashboardServer


async def run_match(
    game_key: str,
    seat_specs: list[SeatSpec] | None = None,
    *,
    options: dict[str, Any] | None = None,
    seed: int | None = None,
    enable_web: bool = True,
    open_browser: bool = False,
    keep_web: bool = False,
    host: str = "127.0.0.1",
    port: int = 8765,
    cwd: str | None = None,
    cleanup: bool = False,
    replay_dir: str | Path | None = None,
    quiet: bool = False,
    delay: float = 0.0,
    persona: str = "default",
    interview: bool = False,
    herdr_client: HerdrClient | None = None,
) -> GameResult:
    game_cls = get_game_class(game_key)
    meta = game_cls.meta
    display = TerminalDisplay(quiet=quiet)

    raw_specs = seat_specs if seat_specs is not None else default_mock_seats(meta)
    fitted_specs, warnings = fit_seats_to_game(raw_specs, meta)
    for w in warnings:
        display.warn(w)

    has_human = any(s.kind == "human" for s in fitted_specs)

    web_server: WebDashboardServer | None = None
    if enable_web:
        web_server = WebDashboardServer(
            host=host,
            port=port,
            title=f"Agent Casino · {meta.name}",
            has_human=has_human,
        )
        url = web_server.start()
        display.info(f"🌐 实时观战大屏已启动：{url}")
        if open_browser:
            webbrowser.open(url)

    client = herdr_client or HerdrClient()
    seats, spawned_panes = await materialize_seats(
        fitted_specs,
        game_key=meta.key,
        cwd=cwd,
        herdr_client=client,
        seed=seed,
        persona=persona,
        web_bridge=web_server.action_bridge if web_server is not None else None,
    )

    if web_server is not None:
        for s in seats:
            s.on_thinking = web_server.publish_thinking

    async def handle_event(ev: GameEvent) -> None:
        display.on_event(ev)
        if web_server is not None:
            web_server.publish(ev.to_dict())
        if delay > 0:
            await asyncio.sleep(delay)

    try:
        engine = game_cls(seats, options=options or {}, seed=seed, on_event=handle_event)
        result = await engine.play()

        # Optional post-game interview of Champion & Last-place player
        if interview and seats:
            seat_map = {s.info.name: s for s in seats}
            champ_name = result.winners[0] if result.winners else seats[0].info.name
            ranked_asc = sorted(seats, key=lambda s: result.scores.get(s.info.name, 0.0))
            last_name = next((s.info.name for s in ranked_asc if s.info.name != champ_name), None)

            interviews: list[dict[str, str]] = []
            champ_q = await seat_map[champ_name].interview(
                f"恭喜你在《{meta.name}》夺冠！战报：{result.summary}。请用一句话发表夺冠感言。"
            )
            interviews.append({"player": champ_name, "role": "🏆 冠军", "quote": champ_q})
            if last_name and last_name in seat_map:
                last_q = await seat_map[last_name].interview(
                    f"你在本局《{meta.name}》垫底。战报：{result.summary}。请用一句话发表赛后复盘或放狠话。"
                )
                interviews.append({"player": last_name, "role": "🫠 垫底", "quote": last_q})

            result.interviews = interviews
            iv_ev = await engine.emit(
                "interview",
                {"message": "🎤 赛后采访已发布", "interviews": interviews},
            )
            result.events.append(iv_ev)

        save_replay(result, replay_dir=replay_dir)
        display.show_result(result)

        if web_server is not None and keep_web:
            display.info(f"大屏持续运行中（{web_server.url}），按 Ctrl+C 退出…")
            try:
                while True:
                    await asyncio.sleep(1.0)
            except (KeyboardInterrupt, asyncio.CancelledError):
                pass
        return result
    finally:
        if web_server is not None:
            web_server.stop()
        if cleanup and spawned_panes:
            display.info(f"正在清理本次创建的 {len(spawned_panes)} 个 Herdr 分屏…")
            await client.close_panes(spawned_panes)
