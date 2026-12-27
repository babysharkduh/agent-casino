"""Base abstract deterministic game engine."""

from __future__ import annotations

import random
import secrets
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from ..models import GameEvent, GameMeta, GameResult, TurnRequest, TurnResponse
from ..protocol import generate_turn_id
from ..seats import ActionValidator, Seat

EventCallback = Callable[[GameEvent], Awaitable[None] | None]


class BaseGame(ABC):
    """Base class for all 12 deterministic game engines."""

    meta: GameMeta

    def __init__(
        self,
        seats: list[Seat],
        *,
        options: dict[str, Any] | None = None,
        seed: int | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        self.seats = seats
        self.seat_by_id: dict[str, Seat] = {s.info.player_id: s for s in seats}
        self.options = options or {}
        self.seed = seed if seed is not None else secrets.randbits(32)
        self.rng = random.Random(self.seed)
        self.on_event = on_event
        self.events: list[GameEvent] = []
        self._seq = 0
        self._step = 0
        self.fallback_count = 0
        self.game_id = f"{self.meta.key}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        self.started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.has_human = any(s.info.is_human for s in seats)

    async def emit(
        self,
        kind: str,
        payload: dict[str, Any],
        *,
        actor: str | None = None,
        thought: str | None = None,
    ) -> GameEvent:
        self._seq += 1
        ev = GameEvent.create(
            seq=self._seq,
            kind=kind,
            game=self.meta.key,
            payload=payload,
            actor=actor,
            thought=thought,
        )
        self.events.append(ev)
        if self.on_event is not None:
            res = self.on_event(ev)
            if res is not None:
                await res
        return ev

    def broadcast(self, message: str, *, exclude: set[str] | None = None) -> None:
        """Append passive broadcast message to non-excluded seats' inboxes."""
        skip = exclude or set()
        for seat in self.seats:
            if seat.info.player_id not in skip:
                seat.notify(message)

    async def ask(
        self,
        seat: Seat,
        *,
        round_no: int,
        phase: str,
        prompt: str,
        schema_hint: str,
        fallback_action: dict[str, Any],
        validator: ActionValidator | None = None,
        legal_actions: list[dict[str, Any]] | None = None,
        context: dict[str, Any] | None = None,
    ) -> TurnResponse:
        self._step += 1
        turn_id = generate_turn_id(round_no, self._step)
        req = TurnRequest(
            turn_id=turn_id,
            game=self.meta.key,
            player_id=seat.info.player_id,
            player_name=seat.info.name,
            phase=phase,
            prompt=prompt,
            schema_hint=schema_hint,
            fallback_action=fallback_action,
            legal_actions=legal_actions,
            context=context or {},
        )
        resp = await seat.request_action(req, validator=validator)
        if resp.fallback_used:
            self.fallback_count += 1
        return resp

    def make_result(
        self,
        *,
        winners: list[str],
        scores: dict[str, float],
        summary: str,
        stats: dict[str, Any] | None = None,
    ) -> GameResult:
        return GameResult(
            game=self.meta.key,
            game_name=self.meta.name,
            game_id=self.game_id,
            started_at=self.started_at,
            ended_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            players=[s.info for s in self.seats],
            winners=winners,
            scores=scores,
            summary=summary,
            stats=stats or {},
            events=list(self.events),
            fallback_count=self.fallback_count,
        )

    @abstractmethod
    async def play(self) -> GameResult:
        """Run the deterministic game to completion."""
