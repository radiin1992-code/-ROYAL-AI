"""Small, illustrative card set for the sandbox; values are abstractions, not game data."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Card:
    name: str
    cost: int
    role: str
    damage: float = 0.0
    health: float = 0.0

CARDS = {
    "knight": Card("Knight", 3, "tank", damage=35, health=420),
    "archers": Card("Archers", 3, "ranged", damage=28, health=150),
    "giant": Card("Giant", 5, "win_condition", damage=45, health=900),
    "fireball": Card("Fireball", 4, "spell", damage=180),
    "skeletons": Card("Skeletons", 1, "cycle", damage=12, health=45),
    "musketeer": Card("Musketeer", 4, "ranged", damage=55, health=260),
}
