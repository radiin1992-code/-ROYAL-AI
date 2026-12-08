import unittest

from royal_ai.agent import StrategyAgent
from royal_ai.models import BattleState, PlayerState


class AffordableFallbackTests(unittest.TestCase):
    def test_expensive_affordable_troop_does_not_idle_without_visible_enemies(self):
        state = BattleState(players={
            "blue": PlayerState(elixir=10, hand=["pekka"]),
            "red": PlayerState(elixir=10, hand=[]),
        })

        action = StrategyAgent().choose(state, "blue")

        self.assertEqual(action.kind, "play")
        self.assertEqual(action.card, "pekka")
        self.assertIn(action.lane, ("left", "right"))

    def test_unknown_or_unsupported_spell_is_not_used_as_fallback(self):
        state = BattleState(players={
            "blue": PlayerState(elixir=10, hand=["unknown_spell"]),
            "red": PlayerState(elixir=10, hand=[]),
        })

        action = StrategyAgent().choose(state, "blue")

        self.assertEqual(action.kind, "wait")


if __name__ == "__main__":
    unittest.main()
