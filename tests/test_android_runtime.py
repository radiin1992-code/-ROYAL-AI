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


if __name__ == "__main__":
    unittest.main()
