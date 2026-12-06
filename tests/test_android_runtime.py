import json
import unittest

from royal_ai.android_runtime import analyze_state, health_check


class AndroidRuntimeTests(unittest.TestCase):
    def test_health_check(self):
        result = health_check()
        self.assertTrue(result["ok"])
        self.assertGreater(result["cards"], 0)

    def test_missing_vision_never_emits_command(self):
        result = json.loads(analyze_state({
            "elixir": None,
            "timer_seconds": None,
            "hand_slots": [None, None, None, None],
            "units": [],
        }))
        self.assertIsNone(result["command"])
        self.assertFalse(result["ready"])

    def test_defense_target_tracks_advanced_enemy_position(self):
        from royal_ai.android_runtime import _placement_coordinates
        from royal_ai.models import Action
        units = [
            {"side": "red", "lane": "left", "screen_x": 0.24, "screen_y": 0.71}
        ]
        x, y = _placement_coordinates(Action("play", "knight", "left", "defensive"), "blue", units)
        self.assertAlmostEqual(x, 0.25)
        self.assertAlmostEqual(y, 0.78)

    def test_defensive_building_uses_center_pull_position(self):
        from royal_ai.android_runtime import _placement_coordinates
        from royal_ai.models import Action
        units = [
            {"side": "red", "lane": "right", "screen_x": 0.75, "screen_y": 0.62}
        ]
        x, y = _placement_coordinates(Action("play", "cannon", "right", "defensive"), "blue", units)
        self.assertAlmostEqual(x, 0.50)
        self.assertAlmostEqual(y, 0.69)

    def test_spell_target_centers_on_detected_cluster(self):
        from royal_ai.android_runtime import _placement_coordinates
        from royal_ai.models import Action
        units = [
            {"side": "red", "lane": "left", "screen_x": 0.20, "screen_y": 0.32},
            {"side": "red", "lane": "left", "screen_x": 0.30, "screen_y": 0.42},
        ]
        x, y = _placement_coordinates(Action("play", "fireball", "left", "spell_cluster"), "blue", units)
        self.assertAlmostEqual(x, 0.25)
        self.assertAlmostEqual(y, 0.37)


if __name__ == "__main__":
    unittest.main()
