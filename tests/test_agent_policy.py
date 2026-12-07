import unittest

from royal_ai.agent import StrategyAgent
from royal_ai.models import BattleState, PlayerState


class OpponentCyclePolicyTests(unittest.TestCase):
    def test_recently_played_enemy_card_does_not_bias_same_card_in_our_hand(self):
        state = BattleState()
        state.players["blue"] = PlayerState(
            elixir=10,
            hand=["knight", "archers"],
            played=0,
        )
        agent = StrategyAgent()

        baseline = agent.choose(
            state,
            "blue",
            opponent_elixir=0,
            opponent_uncertainty=0,
            opponent_unavailable_cards=(),
            opponent_probable_hand=(),
        )
        recently_played_same_name = agent.choose(
            state,
            "blue",
            opponent_elixir=0,
            opponent_uncertainty=0,
            opponent_unavailable_cards=("knight",),
            opponent_probable_hand=(),
        )

        self.assertEqual(baseline, recently_played_same_name)
        self.assertEqual(baseline.card, "archers")


if __name__ == "__main__":
    unittest.main()
