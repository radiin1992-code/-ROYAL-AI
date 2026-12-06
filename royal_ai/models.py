from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class Unit:
    name: str
    side: str
    lane: str
    hp: float
    dps: float
    target: str = "tower"

@dataclass
class Tower:
    side: str
    lane: str
    hp: float = 1000.0

@dataclass
class PlayerState:
    elixir: float = 5.0
    hand: List[str] = field(default_factory=lambda: ["knight", "archers", "giant", "fireball"])
    next_cards: List[str] = field(default_factory=lambda: ["skeletons", "musketeer"])

@dataclass
class BattleState:
    time_left: int = 180
    players: dict = field(default_factory=lambda: {"blue": PlayerState(), "red": PlayerState()})
    towers: dict = field(default_factory=lambda: {
        ("blue", "left"): Tower("blue", "left"), ("blue", "right"): Tower("blue", "right"),
        ("red", "left"): Tower("red", "left"), ("red", "right"): Tower("red", "right"),
    })
    units: List[Unit] = field(default_factory=list)
    winner: Optional[str] = None

@dataclass(frozen=True)
class Action:
    kind: str
    card: Optional[str] = None
    lane: Optional[str] = None
