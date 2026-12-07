import unittest
from types import SimpleNamespace
from royal_ai.live import LiveRunner
from royal_ai.models import Action
from royal_ai.planner import ScreenTarget
from royal_ai.observer import Observation

class FakeAdvisor:
    def analyze(self, _frame):
        return SimpleNamespace(
            action=Action("play", "giant", "left", "back"),
            target=ScreenTarget(.27, .82, "left", "back"),
            observation=Observation(
                width=1024, height=576, elixir=5, own_hand=["giant"],
                hand_slots=["knight", "giant", "zap", "archers"],
                timer_seconds=143
            )
        )

class FakeController:
    def __init__(self): self.commands=[]
    def place_card(self, slot, x, y): self.commands.append((slot,x,y))

class LiveRunnerTests(unittest.TestCase):
    def test_disarmed_runner_never_sends_input(self):
        controller=FakeController()
        result=LiveRunner(FakeAdvisor(),controller).process_frame(object())
        self.assertFalse(result.executed)
        self.assertEqual(controller.commands, [])

    def test_armed_runner_maps_card_to_exact_hand_slot(self):
        controller=FakeController()
        runner=LiveRunner(FakeAdvisor(),controller)
        runner.arm()
        result=runner.process_frame(object())
        self.assertTrue(result.executed)
        self.assertEqual(controller.commands, [(1,.27,.82)])

    def test_runner_refuses_without_controller(self):
        runner=LiveRunner(FakeAdvisor())
        with self.assertRaises(RuntimeError): runner.arm()

if __name__ == "__main__":
    unittest.main()
