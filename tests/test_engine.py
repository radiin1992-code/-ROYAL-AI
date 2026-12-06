import unittest
from royal_ai.engine import BattleEngine
from royal_ai.models import Action, BattleState

class EngineTests(unittest.TestCase):
    def test_play_spends_elixir_and_rotates_hand(self):
        state = BattleState()
        before = state.players["blue"].elixir
        self.assertTrue(BattleEngine().apply(state, "blue", Action("play", "knight", "left")))
        self.assertEqual(state.players["blue"].elixir, before - 3)
        self.assertEqual(len(state.units), 1)

    def test_rejects_unaffordable_card(self):
        state = BattleState()
        state.players["blue"].elixir = 0
        self.assertFalse(BattleEngine().apply(state, "blue", Action("play", "giant", "left")))

if __name__ == "__main__":
    unittest.main()
