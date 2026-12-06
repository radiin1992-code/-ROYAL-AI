import tempfile
import unittest
from pathlib import Path
from royal_ai.knowledge import CARD_CATALOG, counter_value, tactical_advice
from royal_ai.opponent_memory import OpponentMemory
from royal_ai.agent import StrategyAgent
from royal_ai.models import BattleState, PlayerState, Unit

class KnowledgeTests(unittest.TestCase):
    def test_reference_catalog_contains_current_cards_and_tower_troops(self):
        self.assertGreaterEqual(len(CARD_CATALOG), 120)
        self.assertEqual(CARD_CATALOG["mega_knight"].elixir, 7)
        self.assertEqual(CARD_CATALOG["tower_princess"].kind, "tower_troop")

    def test_mega_knight_counter_preferences(self):
        self.assertGreater(counter_value("mega_knight", "mini_pekka"), 0)
        self.assertGreater(counter_value("mega_knight", "inferno_tower"), 0)
        self.assertLess(counter_value("mega_knight", "skeleton_army"), 0)
        self.assertIn("splash", tactical_advice("mega_knight"))

    def test_agent_prefers_real_mega_knight_counter_over_swarm(self):
        state = BattleState(players={
            "blue": PlayerState(7, ["skeleton_army", "mini_pekka"], []),
            "red": PlayerState(0, [], []),
        })
        state.units.append(Unit("Mega Knight", "red", "left", 3900, 3900, 250, .8, 1.2, "tank", splash=True, progress=.72))
        action = StrategyAgent().choose(state, "blue")
        self.assertEqual(action.card, "mini_pekka")
        self.assertEqual(action.placement, "defensive")

    def test_agent_uses_confirmed_low_elixir_window_to_pressure_opposite_lane(self):
        state = BattleState(players={
            "blue": PlayerState(5, ["giant"], []),
            "red": PlayerState(0, [], []),
        })
        normal = StrategyAgent().choose(state, "blue")
        pressure = StrategyAgent().choose(
            state, "blue", opponent_elixir=1.0, opponent_uncertainty=0.2
        )
        self.assertEqual(normal.card, "giant")
        self.assertEqual(normal.lane, "left")
        self.assertEqual(pressure.lane, "right")

    def test_unknown_opponent_elixir_is_not_assumed_empty(self):
        state = BattleState(players={
            "blue": PlayerState(5, ["giant"], []),
            "red": PlayerState(0, [], []),
        })
        unknown = StrategyAgent().choose(state, "blue", opponent_elixir=None)
        self.assertEqual(unknown.lane, "left")

    def test_opponent_memory_persists_plays_cycle_and_elixir(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "memory.json"
            memory = OpponentMemory(path)
            memory.start_match("test-match")
            memory.update_clock(150)
            memory.record_play("mega_knight", 150, cost=7)
            self.assertIn("mega_knight", memory.unavailable_cards())
            self.assertEqual(memory.estimate()["recently_played"], ["mega_knight"])
            loaded = OpponentMemory(path)
            self.assertEqual(loaded.estimate()["recently_played"], ["mega_knight"])
            for card in ("zap", "hog_rider", "fireball", "knight"):
                loaded.record_play(card, 149, cost=2)
            self.assertNotIn("mega_knight", loaded.unavailable_cards())

if __name__ == "__main__":
    unittest.main()
