from .cards import CARDS
from .models import Action, BattleState, Unit

class BattleEngine:
    """Minimal turn-based sandbox engine; deliberately separate from the live game."""
    def apply(self, state: BattleState, side: str, action: Action) -> bool:
        if state.winner or side not in state.players:
            return False
        player = state.players[side]
        if action.kind == "play":
            if action.card not in player.hand or action.card not in CARDS or action.lane not in ("left", "right"):
                return False
            card = CARDS[action.card]
            if player.elixir < card.cost:
                return False
            player.elixir -= card.cost
            player.hand.remove(action.card)
            if player.next_cards:
                player.hand.append(player.next_cards.pop(0))
            if card.role != "spell":
                state.units.append(Unit(card.name, side, action.lane, card.health, card.damage))
            else:
                enemies = [u for u in state.units if u.side != side and u.lane == action.lane]
                for unit in enemies:
                    unit.hp -= card.damage
                state.units = [u for u in state.units if u.hp > 0]
            return True
        if action.kind == "wait":
            return True
        return False

    def tick(self, state: BattleState, seconds: int = 1) -> None:
        if state.winner:
            return
        for _ in range(max(1, seconds)):
            state.time_left = max(0, state.time_left - 1)
            for player in state.players.values():
                player.elixir = min(10.0, player.elixir + 0.1)
            for unit in state.units:
                enemy_tower = state.towers[("red" if unit.side == "blue" else "blue", unit.lane)]
                enemy_tower.hp -= unit.dps * 0.1
            state.units = [u for u in state.units if u.hp > 0]
            blue_dead = all(t.hp <= 0 for (s, _), t in state.towers.items() if s == "blue")
            red_dead = all(t.hp <= 0 for (s, _), t in state.towers.items() if s == "red")
            if blue_dead or red_dead:
                state.winner = "red" if blue_dead else "blue"
                break
