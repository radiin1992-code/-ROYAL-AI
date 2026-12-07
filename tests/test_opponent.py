import unittest

from royal_ai.opponent import OpponentCycle, canonical_card_for_unit


class OpponentCycleTests(unittest.TestCase):
    def setUp(self):
        self.tracker = OpponentCycle()

    def unit(self, name, side="red", lane="left", progress=0.45):
        return {"name": name, "side": side, "lane": lane, "progress": progress}

    def test_detector_labels_map_to_opponent_card_names(self):
        self.assertEqual(canonical_card_for_unit("enemy_hog_rider"), "hog_rider")
        self.assertEqual(canonical_card_for_unit("enemy_electrogiant"), "electro_giant")
        self.assertEqual(canonical_card_for_unit("ally_mini_pekka"), "mini_pekka")

    def test_compact_dataset_labels_normalize_to_real_cards(self):
        cases = {
            "ally_arrow": "arrows",
            "enemy_battleram": "battle_ram",
            "ally_bombtower": "bomb_tower",
            "enemy_infernodragon": "inferno_dragon",
            "ally_royale_giant": "royal_giant",
            "enemy_skeletonking": "skeleton_king",
            "ally_tesla_hidden": "tesla",
            "enemy_rascalboy": "rascals",
        }
        for label, expected in cases.items():
            with self.subTest(label=label):
                self.assertEqual(canonical_card_for_unit(label), expected)

    def test_blue_side_is_tracked_when_player_is_red(self):
        state = self.tracker.update_frame(
            [self.unit("hog_rider", side="blue")], 179, opponent_side="blue"
        )
        self.assertEqual(state["recently_played"], ["hog rider"])
        self.assertEqual(state["known_deck"], ["hog_rider"])

    def test_invalid_opponent_side_is_rejected(self):
        with self.assertRaises(ValueError):
            self.tracker.update_frame([], 179, opponent_side="green")

    def test_only_opponent_deployments_enter_enemy_cycle(self):
        state = self.tracker.update_frame(
            [self.unit("hog_rider", side="blue")], 180
        )
        self.assertEqual(state["recently_played"], [])
        self.assertEqual(state["known_deck"], [])

        state = self.tracker.update_frame([self.unit("hog_rider")], 179)
        self.assertEqual(state["recently_played"], ["hog rider"])
        self.assertEqual(state["known_deck"], ["hog_rider"])

    def test_same_visible_troop_is_not_counted_each_frame(self):
        self.tracker.update_frame([self.unit("hog_rider", progress=0.40)], 180)
        state = self.tracker.update_frame(
            [self.unit("hog_rider", progress=0.46)], 179
        )
        self.assertEqual(state["play_counts"], {"hog_rider": 1})
        self.assertEqual(len(self.tracker.observed), 1)

    def test_eight_distinct_reveals_produce_cycle_estimate_not_guesswork(self):
        cards = [
            "hog_rider", "musketeer", "valkyrie", "giant",
            "wizard", "balloon", "miner", "fireball",
        ]
        for index, card in enumerate(cards):
            self.tracker.update_frame(
                [self.unit(card, lane="left" if index % 2 == 0 else "right",
                           progress=0.25 + index * 0.06)],
                180 - index,
            )

        state = self.tracker.estimate()
        self.assertEqual(state["known_deck"], cards)
        self.assertEqual(set(state["probable_hand"]), set(cards[:4]))
        self.assertEqual(state["confidence"], "observed-history-only")
        self.assertEqual(state["next_cycle_card"], cards[4])

    def test_unmapped_or_unlocated_detections_are_not_invented_as_cards(self):
        state = self.tracker.update_frame(
            [self.unit("unknown_unit"), self.unit("hog_rider", lane="center")],
            180,
        )
        self.assertEqual(state["recently_played"], [])

    def test_strategy_uses_observed_enemy_threat_to_choose_a_counter(self):
        from royal_ai.agent import StrategyAgent
        from royal_ai.models import BattleState, PlayerState, Unit

        state = BattleState(
            players={
                "blue": PlayerState(elixir=5, hand=["mini_pekka", "hog_rider"]),
                "red": PlayerState(elixir=4, hand=[]),
            },
            units=[
                Unit(
                    name="mega_knight", side="red", lane="left",
                    hp=1200, max_hp=2000, damage=200, speed=0.6,
                    attack_range=1, role="tank", progress=0.72,
                )
            ],
        )
        action = StrategyAgent().choose(state, "blue")
        self.assertEqual(action.kind, "play")
        self.assertEqual(action.card, "mini_pekka")
        self.assertEqual(action.lane, "left")
        self.assertEqual(action.placement, "defensive")

    def test_air_push_never_gets_a_ground_only_defender(self):
        from royal_ai.agent import StrategyAgent
        from royal_ai.models import BattleState, PlayerState, Unit

        state = BattleState(
            players={
                "blue": PlayerState(elixir=7, hand=["mini_pekka", "knight", "skeletons", "giant"]),
                "red": PlayerState(elixir=4, hand=[]),
            },
            units=[
                Unit(
                    name="balloon", side="red", lane="right",
                    hp=1200, max_hp=1200, damage=180, speed=0.7,
                    attack_range=1, role="win_condition", progress=0.72,
                )
            ],
        )
        action = StrategyAgent().choose(state, "blue")
        self.assertEqual(action.kind, "wait")


if __name__ == "__main__":
    unittest.main()
