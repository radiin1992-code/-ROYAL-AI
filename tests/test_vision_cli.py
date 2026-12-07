import unittest
from royal_ai.vision_cli import analyze
from royal_ai.advisor import Advice
from royal_ai.models import Action
from royal_ai.observer import Observation
from royal_ai.planner import ScreenTarget


class FakeAdvisor:
    def analyze(self, _path):
        return Advice(
            action=Action("play", "giant", "left", "back"),
            target=ScreenTarget(.27, .82, "left", "back"),
            observation=Observation(width=1024, height=576, elixir=5, own_hand=["giant"]),
            explanation="Recommend giant."
        )


class VisionCliTests(unittest.TestCase):
    def test_analysis_is_machine_readable_and_does_not_claim_control(self):
        result = analyze("frame.png", advisor=FakeAdvisor())
        self.assertEqual(result["recommendation"]["card"], "giant")
        self.assertEqual(result["recommendation"]["target"]["x"], .27)
        self.assertFalse(result["automation"]["screen_control"])
        self.assertEqual(result["observation"]["recognized_hand"], ["giant"])


if __name__ == "__main__":
    unittest.main()
