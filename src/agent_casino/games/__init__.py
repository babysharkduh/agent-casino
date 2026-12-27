"""Registry of all 23 deterministic games in Agent Casino v1.1."""

from __future__ import annotations

from ..models import GameMeta
from .backpack import BackpackBattlesGame
from .balatro import BalatroGame
from .base import BaseGame
from .battlegrounds import BattlegroundsGame
from .blackjack import BlackjackGame
from .chess_game import ChessGame
from .chinese_checkers import ChineseCheckersGame
from .civ import CivGame
from .doudizhu import DoudizhuGame
from .go import GoGame
from .gomoku import GomokuGame
from .gwent import GwentGame
from .hearthstone import HearthstoneGame
from .holdem import HoldemGame
from .mahjong import MahjongGame
from .mars import MarsGame
from .monopoly import MonopolyGame
from .pd import PrisonersDilemmaGame
from .pokemon import PokemonGame
from .sanguosha import SanguoshaGame
from .tft import TFTGame
from .undercover import UndercoverGame
from .uno import UnoGame
from .werewolf import WerewolfGame

GAME_CLASSES: list[type[BaseGame]] = [
    GomokuGame,
    GoGame,
    ChessGame,
    ChineseCheckersGame,
    DoudizhuGame,
    MahjongGame,
    UnoGame,
    HoldemGame,
    BlackjackGame,
    PrisonersDilemmaGame,
    UndercoverGame,
    WerewolfGame,
    BalatroGame,
    GwentGame,
    HearthstoneGame,
    PokemonGame,
    MarsGame,
    MonopolyGame,
    CivGame,
    SanguoshaGame,
    TFTGame,
    BattlegroundsGame,
    BackpackBattlesGame,
]

GAME_REGISTRY: dict[str, type[BaseGame]] = {cls.meta.key: cls for cls in GAME_CLASSES}


def get_game_class(key: str) -> type[BaseGame]:
    k = key.strip().lower()
    if k not in GAME_REGISTRY:
        raise KeyError(f"未知游戏 '{key}'，可用游戏（共 {len(GAME_REGISTRY)} 款）：{', '.join(GAME_REGISTRY.keys())}")
    return GAME_REGISTRY[k]


def list_game_metas() -> list[GameMeta]:
    return [cls.meta for cls in GAME_CLASSES]
