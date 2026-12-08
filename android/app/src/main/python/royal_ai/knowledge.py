"""Clash Royale card reference and tactical matchup knowledge.

The catalog is a name/cost reference snapshot, not a claim that every card
has complete combat simulation. Tactical rules are explicit and conservative.
Card catalog snapshot: RoyaleTools, Dec 2 2026; verify balance changes in-game.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class CardReference:
    name: str
    elixir: int | None
    kind: str = "troop"

# Standard card catalog snapshot. Tower troops have no elixir cost.
_CARD_ROWS = """
Electro Spirit|1|troop
Fire Spirit|1|troop
Ice Spirit|1|troop
Skeletons|1|troop
Bats|2|troop
Berserker|2|troop
Bomber|2|troop
Giant Snowball|2|spell
Goblins|2|troop
Spear Goblins|2|troop
Zap|2|spell
Archers|3|troop
Arrows|3|spell
Cannon|3|building
Firecracker|3|troop
Goblin Gang|3|troop
Knight|3|troop
Minions|3|troop
Royal Delivery|3|spell
Skeleton Barrel|3|troop
Mortar|4|building
Skeleton Dragons|4|troop
Tesla|4|building
Barbarians|5|troop
Minion Horde|5|troop
Rascals|5|troop
Elite Barbarians|6|troop
Royal Giant|6|troop
Royal Recruits|7|troop
Heal Spirit|1|troop
Ice Golem|2|troop
Suspicious Bush|2|troop
Dart Goblin|3|troop
Earthquake|3|spell
Elixir Golem|3|troop
Mega Minion|3|troop
Tombstone|3|building
Battle Healer|4|troop
Battle Ram|4|troop
Bomb Tower|4|building
Fireball|4|spell
Flying Machine|4|troop
Furnace|4|building
Goblin Cage|4|building
Goblin Demolisher|4|troop
Goblin Hut|4|building
Hog Rider|4|troop
Mini P.E.K.K.A|4|troop
Minion Giant|4|troop
Musketeer|4|troop
Valkyrie|4|troop
Zappies|4|troop
Giant|5|troop
Inferno Tower|5|building
Royal Hogs|5|troop
Wizard|5|troop
Barbarian Hut|6|building
Elixir Collector|6|building
Rocket|6|spell
Three Musketeers|9|troop
Barbarian Barrel|2|spell
Goblin Curse|2|spell
Rage|2|spell
Wall Breakers|2|troop
Clone|3|spell
Goblin Barrel|3|troop
Guards|3|troop
Skeleton Army|3|troop
Tornado|3|spell
Vines|3|spell
Baby Dragon|4|troop
Dark Prince|4|troop
Freeze|4|spell
Goblin Drill|4|troop
Hunter|4|troop
Poison|4|spell
Rune Giant|4|troop
Balloon|5|troop
Bowler|5|troop
Cannon Cart|5|troop
Electro Dragon|5|troop
Executioner|5|troop
Prince|5|troop
Void|5|spell
Witch|5|troop
Giant Skeleton|6|troop
Goblin Giant|6|troop
Lightning|6|spell
X-Bow|6|building
Electro Giant|7|troop
P.E.K.K.A|7|troop
Golem|8|troop
Mirror||spell
The Log|2|spell
Bandit|3|troop
Fisherman|3|troop
Ice Wizard|3|troop
Miner|3|troop
Princess|3|troop
Royal Ghost|3|troop
Electro Wizard|4|troop
Inferno Dragon|4|troop
Lumberjack|4|troop
Magic Archer|4|troop
Mother Witch|4|troop
Night Witch|4|troop
Phoenix|4|troop
Goblin Machine|5|troop
Graveyard|5|spell
Ram Rider|5|troop
Ronin|5|troop
Sparky|6|troop
Spirit Empress||troop
Lava Hound|7|troop
Mega Knight|7|troop
Little Prince|3|troop
Golden Knight|4|troop
Mighty Miner|4|troop
Skeleton King|4|troop
Archer Queen|5|troop
Goblinstein|5|troop
Monk|5|troop
Boss Bandit|6|troop
Cannoneer||tower_troop
Dagger Duchess||tower_troop
Royal Chef||tower_troop
Tower Princess||tower_troop
"""
CARD_CATALOG = {}
for row in _CARD_ROWS.strip().splitlines():
    name, cost, kind = row.split("|")
    CARD_CATALOG[name.lower().replace(" ", "_").replace(".", "").replace("-", "_")] = CardReference(
        name, int(cost) if cost else None, kind
    )

# These are matchup principles, not guaranteed hard counters. Positioning,
# levels, evolutions, support troops, and spell cycle can change the outcome.
COUNTER_RULES = {
    "mega_knight": {
        "preferred": {"pekka": 38, "mini_pekka": 31, "inferno_tower": 34,
                      "inferno_dragon": 30, "knight": 18, "valkyrie": 16,
                      "hunter": 22, "guards": 14},
        "avoid": {"skeletons": 20, "goblins": 16, "skeleton_army": 24,
                  "bats": 10, "minion_horde": 10},
        "advice": "Avoid clumping fragile ground swarms. Pull or distract it, then use a high-DPS tank killer or Inferno unit; keep support separated from its jump splash.",
    },
    "giant": {
        "preferred": {"mini_pekka": 30, "pekka": 34, "inferno_tower": 30,
                      "inferno_dragon": 28, "hunter": 20, "cannon": 16},
        "advice": "Meet the Giant with a high-DPS tank killer or a defensive building; support troops may change the best response.",
    },
    "hog_rider": {
        "preferred": {"cannon": 34, "tesla": 34, "bomb_tower": 32,
                      "inferno_tower": 28, "tombstone": 30, "mini_pekka": 25,
                      "valkyrie": 20, "tornado": 24},
        "advice": "Use a building or a high-DPS defender centrally to pull it; do not overspend if the tower can finish it.",
    },
    "balloon": {
        "preferred": {"musketeer": 30, "archers": 24, "tesla": 32,
                      "inferno_tower": 30, "hunter": 32, "executioner": 24,
                      "electro_wizard": 28, "fireball": 18},
        "advice": "Prioritize reliable air-targeting damage and pull it toward the center; ground-only units do not defend Balloon.",
    },
    "golem": {
        "preferred": {"pekka": 30, "mini_pekka": 25, "inferno_tower": 34,
                      "inferno_dragon": 32, "hunter": 22, "cannon": 16},
        "advice": "Pressure the opposite lane if the opponent invested heavily, but keep enough defense for the support troops behind the tank.",
    },
    "sparky": {
        "preferred": {"electro_wizard": 38, "electro_dragon": 30,
                      "zap": 26, "electro_spirit": 22, "rocket": 24,
                      "lightning": 22, "minion_horde": 14},
        "advice": "Reset or interrupt its charge with a stun/reset effect; avoid feeding it a single expensive tank without support.",
    },
    "graveyard": {
        "preferred": {"poison": 32, "valkyrie": 26, "baby_dragon": 24,
                      "wizard": 22, "executioner": 22, "arrows": 18},
        "advice": "Defend the Graveyard area with splash or a spell; preserve a small reserve for the accompanying tank.",
    },
    "goblin_barrel": {
        "preferred": {"the_log": 38, "arrows": 34, "barbarian_barrel": 32,
                      "zap": 22, "snowball": 20, "valkyrie": 18},
        "advice": "Use a reliable small spell or splash response and remember which spell was spent before the next bait cycle.",
    },
    "lava_hound": {
        "preferred": {"musketeer": 24, "archers": 24, "minion_horde": 28,
                      "inferno_dragon": 28, "hunter": 24, "fireball": 18,
                      "lightning": 20},
        "advice": "Defend the air push with air-targeting units; do not rely on ground-only tank killers.",
    },
    "royal_giant": {
        "preferred": {"pekka": 26, "mini_pekka": 25, "inferno_tower": 32,
                      "tesla": 28, "cannon": 24, "hunter": 26},
        "advice": "Pull or meet it with a building or high-DPS defender before it gets repeated tower shots.",
    },
    "pekka": {
        "preferred": {"inferno_tower": 30, "inferno_dragon": 28,
                      "skeletons": 18, "guards": 18, "bats": 18,
                      "ice_golem": 20, "tombstone": 22},
        "advice": "Kite it and distract with cheap units; avoid sending a lone high-cost melee tank into it.",
    },
}

def normalize_card(name):
    return str(name or "").strip().lower().replace(" ", "_").replace(".", "").replace("-", "_")

def counter_value(threat, candidate):
    rule = COUNTER_RULES.get(normalize_card(threat))
    if not rule:
        return 0
    key = normalize_card(candidate)
    return rule.get("preferred", {}).get(key, 0) - rule.get("avoid", {}).get(key, 0)

def tactical_advice(threat):
    rule = COUNTER_RULES.get(normalize_card(threat))
    return rule.get("advice") if rule else None
