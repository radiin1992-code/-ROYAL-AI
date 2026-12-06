from .cards import CARDS
from .models import Action, BattleState

class StrategyAgent:
    """Explainable baseline policy for the local sandbox."""
    def choose(self, state: BattleState, side: str = "blue") -> Action:
        player = state.players[side]
        affordable = [name for name in player.hand if name in CARDS and CARDS[name].cost <= player.elixir]
        if not affordable:
            return Action("wait")
        enemy_by_lane = {lane: sum(u.hp for u in state.units if u.side != side and u.lane == lane) for lane in ("left", "right")}
        lane = max(enemy_by_lane, key=enemy_by_lane.get)
        # Prefer a defensive spell when enemy pressure is present; otherwise cycle cheaply.
        spells = [n for n in affordable if CARDS[n].role == "spell"]
        if enemy_by_lane[lane] > 100 and spells:
            return Action("play", spells[0], lane)
        affordable.sort(key=lambda n: (CARDS[n].role != "win_condition", CARDS[n].cost))
        return Action("play", affordable[0], "left" if enemy_by_lane["left"] <= enemy_by_lane["right"] else "right")
