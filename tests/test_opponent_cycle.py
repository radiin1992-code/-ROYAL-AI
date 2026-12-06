import unittest

from royal_ai.cards import CARDS
from royal_ai.opponent import OpponentCycle


class OpponentCycleTests(unittest.TestCase):
    def test_catalogue_cards_have_play_profiles(self):
        self.assertIn("hog_rider", CARDS)
        self.assertIn("goblinstein", CARDS)
        self.assertEqual(CARDS["rocket"].role, "unsupported_spell")
        tracker = OpponentCycle()
        tracker.record_play("Hog Rider")
        self.assertEqual(tracker.estimate()["recently_played"], ["hog rider"])

    def test_enemy_spawn_is_counted_once_across_frames(self):
        tracker = OpponentCycle()
        first = [{"name": "hog_rider", "side": "red", "lane": "left", "progress": 0.20}]
        second = [{"name": "hog_rider", "side": "red", "lane": "left", "progress": 0.24}]
        state1 = tracker.update_frame(first, 170)
        state2 = tracker.update_frame(second, 169)
        self.assertEqual(state1["play_counts"].get("hog_rider"), 1)
        self.assertEqual(state2["play_counts"].get("hog_rider"), 1)
        self.assertGreater(state2["elixir"], state1["elixir"])

    def test_swarm_boxes_count_as_one_card_play(self):
        tracker = OpponentCycle()
        units = [
            {"name": "goblins", "side": "red", "lane": "right", "progress": 0.35},
            {"name": "goblins", "side": "red", "lane": "right", "progress": 0.37},
            {"name": "goblins", "side": "red", "lane": "right", "progress": 0.39},
        ]
        state = tracker.update_frame(units, 175)
        self.assertEqual(state["play_counts"].get("goblins"), 1)

    def test_elixir_regenerates_with_double_elixir_phase(self):
        tracker = OpponentCycle()
        tracker.update_frame([], 65)
        tracker.elixir = 0.0
        later = tracker.update_frame([], 55)["elixir"]
        self.assertGreater(later, 5.0)
        self.assertLess(later, 6.0)


if __name__ == "__main__":
    unittest.main()
