"""Core data models for Agent Casino v1.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


MOCK_STYLES = (
    "balanced",
    "aggressive",
    "passive",
    "betrayer",
    "tit_for_tat",
    "cooperator",
)

PERSONAS: dict[str, str] = {
    "default": "",
    "trash_talk": "【全局人设：牌桌嘴炮王】你在内心分析与发言中保持犀利幽默、略带挑衅的竞技垃圾话风格（保持礼貌底线，聚焦牌技心理战）。",
    "pro": "【全局人设：职业冠军选手】你在内心分析与决策中极致冷静、数据驱动，优先计算胜率、期望值、手牌范围与最优路线。",
    "drama": "【全局人设：戏精剧本杀大师】你热爱戏剧张力与心理博弈，发言富有画面感与情绪张力，把每一手牌都当成史诗级决战。",
}


@dataclass(slots=True)
class SeatSpec:
    kind: str  # "attach" | "herdr" | "human" | "mock"
    target: str = ""
    alias: str = ""
    style: str = "balanced"
    raw: str = ""

    @property
    def display_name(self) -> str:
        if self.alias:
            return self.alias
        if self.kind == "human":
            return "人类玩家"
        if self.kind == "mock":
            return f"Mock({self.style})"
        if self.kind == "herdr":
            return self.target or "herdr"
        if self.kind == "attach":
            return self.target or "attach"
        return self.raw or self.kind


@dataclass(slots=True)
class GameMeta:
    key: str
    name: str
    en_name: str
    category: str
    min_players: int
    max_players: int
    default_players: int
    description: str
    allowed_counts: tuple[int, ...] | None = None

    def players_label(self) -> str:
        if self.allowed_counts:
            return "/".join(str(c) for c in self.allowed_counts) + "人"
        if self.min_players == self.max_players:
            return f"{self.min_players}人"
        return f"{self.min_players}-{self.max_players}人"


@dataclass(slots=True)
class PlayerInfo:
    player_id: str
    name: str
    seat_kind: str
    is_human: bool = False
    style: str = "balanced"
    pane_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "player_id": self.player_id,
            "name": self.name,
            "seat_kind": self.seat_kind,
            "is_human": self.is_human,
            "style": self.style,
            "pane_id": self.pane_id,
        }


@dataclass(slots=True)
class TurnRequest:
    turn_id: str
    game: str
    player_id: str
    player_name: str
    phase: str
    prompt: str
    schema_hint: str
    fallback_action: dict[str, Any]
    legal_actions: list[dict[str, Any]] | None = None
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TurnResponse:
    turn_id: str
    player_id: str
    action: dict[str, Any]
    thought: str = ""
    raw_output: str = ""
    fallback_used: bool = False
    retries: int = 0
    error: str | None = None


@dataclass(slots=True)
class GameEvent:
    seq: int
    ts: str
    kind: str
    game: str
    payload: dict[str, Any]
    actor: str | None = None
    thought: str | None = None

    @classmethod
    def create(
        cls,
        seq: int,
        kind: str,
        game: str,
        payload: dict[str, Any],
        actor: str | None = None,
        thought: str | None = None,
    ) -> "GameEvent":
        return cls(
            seq=seq,
            ts=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            kind=kind,
            game=game,
            payload=payload,
            actor=actor,
            thought=thought,
        )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "seq": self.seq,
            "ts": self.ts,
            "kind": self.kind,
            "game": self.game,
            "payload": self.payload,
        }
        if self.actor is not None:
            data["actor"] = self.actor
        if self.thought:
            data["thought"] = self.thought
        return data


@dataclass(slots=True)
class GameResult:
    game: str
    game_name: str
    game_id: str
    started_at: str
    ended_at: str
    players: list[PlayerInfo]
    winners: list[str]
    scores: dict[str, float]
    summary: str
    stats: dict[str, Any] = field(default_factory=dict)
    events: list[GameEvent] = field(default_factory=list)
    interviews: list[dict[str, str]] = field(default_factory=list)
    fallback_count: int = 0
    replay_jsonl: str | None = None
    replay_md: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "game": self.game,
            "game_name": self.game_name,
            "game_id": self.game_id,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "players": [p.to_dict() for p in self.players],
            "winners": self.winners,
            "scores": self.scores,
            "summary": self.summary,
            "stats": self.stats,
            "interviews": self.interviews,
            "fallback_count": self.fallback_count,
            "replay_jsonl": self.replay_jsonl,
            "replay_md": self.replay_md,
        }
