"""Deterministic local match runner for policy and regression testing.

This is a deliberately simplified sandbox, not a clone of Supercell's game
server. It exercises elixir, hand cycling, lane pressure, defense, tower damage,
and match termination without connecting to a live account.
"""
from .cards import STARTER_DECK, CARDS
from .models import BattleState, PlayerState, Action
from .engine import BattleEngine
from .agent import StrategyAgent


def _validate_deck(deck, label):
    values = list(STARTER_DECK if deck is None else deck)
    if len(values) != 8:
        raise ValueError(f"{label} deck must contain exactly 8 cards")
    if len(set(values)) != 8:
        raise ValueError(f"{label} deck must contain 8 unique cards")
    unknown = [card for card in values if card not in CARDS]
    if unknown:
        raise ValueError(f"{label} deck contains unknown cards: {unknown}")
    return values


def new_match(blue_deck=None, red_deck=None):
    decks = {
        "blue": _validate_deck(blue_deck, "blue"),
        "red": _validate_deck(red_deck, "red"),
    }
    players = {
        side: PlayerState(5.0, deck[:4].copy(), deck[4:].copy())
        for side, deck in decks.items()
    }
    return BattleState(players=players)


class PassiveOpponent:
    """Never plays; control opponent for checking that pushes can reach towers."""
    def choose(self, state, side="red", **_kwargs):
        return Action("wait")


class CycleOpponent:
    """Deterministic baseline player used to test the policy against varied decks."""

    def choose(self, state, side="red", **_kwargs):
        player = state.players[side]
        affordable = [
            (name, CARDS[name]) for name in player.hand
            if name in CARDS and CARDS[name].role != "unsupported_spell"
            and CARDS[name].cost <= player.elixir
        ]
        if not affordable:
            return Action("wait")
        enemy_units = [u for u in state.units if u.side != side]
        own_units = [u for u in state.units if u.side == side]
        lanes = ("left", "right")
        threat = {
            lane: sum(u.damage + u.hp * 0.03 for u in enemy_units if u.lane == lane)
            for lane in lanes
        }
        lane = max(lanes, key=lambda item: threat[item])
        if max(threat.values()) > 0:
            placement = "defensive"
        else:
            attack_scores = {
                item: state.towers[("blue" if side == "red" else "red", item)].hp
                - sum(u.hp for u in own_units if u.lane == item) * 0.1
                for item in lanes
            }
            if abs(attack_scores["left"] - attack_scores["right"]) < 1e-6:
                lane = lanes[player.played % 2]
            else:
                lane = min(lanes, key=lambda item: attack_scores[item])
            placement = "back"
        name, card = max(
            affordable,
            key=lambda item: (
                (item[1].damage + item[1].hp * 0.04) / max(1, item[1].cost),
                item[1].role == "win_condition",
            ),
        )
        if card.role == "spell":
            targets = [u for u in enemy_units if u.lane == lane]
            if len(targets) < 2:
                return Action("wait")
            placement = "spell_cluster"
        return Action("play", name, lane, placement)


def simulate(max_seconds=180, blue_deck=None, red_deck=None,
             blue_agent=None, red_agent=None):
    """Run one complete sandbox match and return its final BattleState."""
    state = new_match(blue_deck, red_deck)
    engine = BattleEngine()
    agents = {
        "blue": blue_agent or StrategyAgent(),
        "red": red_agent or StrategyAgent(),
    }
    for _ in range(max(1, int(max_seconds))):
        for side in ("blue", "red"):
            action = agents[side].choose(state, side)
            if not engine.apply(state, side, action):
                state.log.append(f"INVALID_ACTION:{side}:{action}")
        engine.tick(state)
        if state.winner:
            break
    return state


def run_policy_tournament(rounds=1):
    """Play the strategy as both sides against a fixed set of deck archetypes."""
    archetypes = {
        "beatdown": ["golem", "baby_dragon", "night_witch", "tornado",
                     "lightning", "barbarian_barrel", "mega_minion", "tombstone"],
        "cycle": ["hog_rider", "cannon", "musketeer", "fireball",
                  "skeletons", "ice_spirit", "the_log", "ice_golem"],
        "air": ["lava_hound", "balloon", "inferno_dragon", "baby_dragon",
                "arrows", "fireball", "tombstone", "mega_minion"],
        "bridge_spam": ["pekka", "bandit", "battle_ram", "royal_ghost",
                        "electro_wizard", "poison", "zap", "dark_prince"],
        "bait": ["goblin_barrel", "princess", "knight", "inferno_tower",
                 "rocket", "the_log", "goblin_gang", "ice_spirit"],
    }
    results = []
    control = simulate(
        blue_deck=STARTER_DECK,
        red_deck=STARTER_DECK,
        blue_agent=StrategyAgent(),
        red_agent=PassiveOpponent(),
    )
    results.append({
        "archetype": "passive_control",
        "winner": control.winner or "time_limit",
        "seconds_played": 180 - control.time_left,
        "blue_tower_hp": sum(t.hp for (side, _), t in control.towers.items() if side == "blue"),
        "red_tower_hp": sum(t.hp for (side, _), t in control.towers.items() if side == "red"),
        "invalid_actions": sum(line.startswith("INVALID_ACTION:") for line in control.log),
        "plays": sum(" deployed " in line for line in control.log),
    })
    for _ in range(max(1, int(rounds))):
        for name, deck in archetypes.items():
            state = simulate(
                blue_deck=STARTER_DECK,
                red_deck=deck,
                blue_agent=StrategyAgent(),
                red_agent=CycleOpponent(),
            )
            results.append({
                "archetype": name,
                "winner": state.winner or "time_limit",
                "seconds_played": 180 - state.time_left,
                "blue_tower_hp": sum(t.hp for (side, _), t in state.towers.items() if side == "blue"),
                "red_tower_hp": sum(t.hp for (side, _), t in state.towers.items() if side == "red"),
                "invalid_actions": sum(line.startswith("INVALID_ACTION:") for line in state.log),
                "plays": sum(" deployed " in line for line in state.log),
            })
    return results
