"""Perception tests that run on generated frames, not on real gameplay.

They verify the geometry and plumbing of the screenshot pipeline (calibrated
hand crops, elixir meter measurement, unit-label to card-key mapping). They do
not measure accuracy on real Clash Royale screenshots; that needs captured
frames from the target phone.
"""
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from royal_ai.advisor import ScreenshotAdvisor
from royal_ai.android_runtime import analyze_state, _placement_coordinates
from royal_ai.cards import CARDS
from royal_ai.knowledge import CARD_CATALOG
from royal_ai.observer import Detection, Layout, Observation, ScreenshotObserver
from royal_ai.opponent import OpponentCycle, canonical_card_for_unit
from royal_ai.opponent_memory import OpponentMemory
from royal_ai.models import Action

WIDTH, HEIGHT = 1024, 576


def blank_frame():
    return np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)


def draw_hand(frame, patterns):
    """Draw one distinctive card face per calibrated hand slot."""
    layout = Layout()
    for center, pattern in zip(layout.hand_centers, patterns):
        left = int((center - layout.hand_half_width) * WIDTH)
        right = int((center + layout.hand_half_width) * WIDTH)
        top = int(layout.hand_rows[0] * HEIGHT)
        bottom = int(layout.hand_rows[1] * HEIGHT)
        cv2.rectangle(frame, (left, top), (right - 1, bottom - 1), (30, 30, 30), -1)
        # Deterministic pseudo-random texture so every card looks different.
        rng = np.random.default_rng(pattern)
        noise = rng.integers(0, 255, (bottom - top, right - left, 3), dtype=np.uint8)
        frame[top:bottom, left:right] = noise


class HandSlotGeometryTests(unittest.TestCase):
    def test_timer_crop_is_centered_on_the_landscape_match_clock(self):
        left, top, right, bottom = Layout().timer
        self.assertLess(left, 0.5)
        self.assertGreater(right, 0.5)
        self.assertGreaterEqual(left, 0.30)
        self.assertLessEqual(right, 0.70)
        self.assertLess(top, bottom)
        self.assertLess(bottom, 0.25)

    def test_portrait_capture_is_rejected_for_live_game_layout(self):
        observer = ScreenshotObserver(template_dir="missing", unit_template_dir="missing")
        portrait = np.zeros((1024, 576, 3), dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "landscape"):
            observer.observe(portrait)

    def test_templates_are_matched_at_the_calibrated_card_centers(self):
        with tempfile.TemporaryDirectory() as folder:
            templates = Path(folder) / "cards"
            templates.mkdir()
            frame = blank_frame()
            draw_hand(frame, [1, 2, 3, 4])
            layout = Layout()
            expected = []
            for slot, center in enumerate(layout.hand_centers):
                left = int((center - layout.hand_half_width) * WIDTH)
                right = int((center + layout.hand_half_width) * WIDTH)
                top = int(layout.hand_rows[0] * HEIGHT)
                bottom = int(layout.hand_rows[1] * HEIGHT)
                name = f"card_{slot}"
                self.assertTrue(cv2.imwrite(str(templates / f"{name}.png"),
                                            frame[top:bottom, left:right]))
                expected.append(name)

            observer = ScreenshotObserver(
                template_dir=str(templates),
                unit_template_dir=str(Path(folder) / "units"),
            )
            observation = observer.observe(frame)
            self.assertEqual(observation.hand_slots, expected)
            self.assertEqual(observation.own_hand, expected)

    def test_one_template_cannot_claim_multiple_hand_slots(self):
        with tempfile.TemporaryDirectory() as folder:
            templates = Path(folder) / "cards"
            templates.mkdir()
            frame = blank_frame()
            draw_hand(frame, [21, 21, 21, 21])
            layout = Layout()
            center = layout.hand_centers[0]
            left = int((center - layout.hand_half_width) * WIDTH)
            right = int((center + layout.hand_half_width) * WIDTH)
            top = int(layout.hand_rows[0] * HEIGHT)
            bottom = int(layout.hand_rows[1] * HEIGHT)
            cv2.imwrite(str(templates / "same_card.png"), frame[top:bottom, left:right])

            observer = ScreenshotObserver(
                template_dir=str(templates),
                unit_template_dir=str(Path(folder) / "units"),
            )
            observation = observer.observe(frame)
            self.assertEqual(observation.hand_slots, ["same_card", None, None, None])

    def test_missing_slot_is_reported_as_unknown_not_guessed(self):
        with tempfile.TemporaryDirectory() as folder:
            templates = Path(folder) / "cards"
            templates.mkdir()
            frame = blank_frame()
            draw_hand(frame, [7, 8, 9, 10])
            layout = Layout()
            center = layout.hand_centers[0]
            left = int((center - layout.hand_half_width) * WIDTH)
            right = int((center + layout.hand_half_width) * WIDTH)
            top = int(layout.hand_rows[0] * HEIGHT)
            bottom = int(layout.hand_rows[1] * HEIGHT)
            cv2.imwrite(str(templates / "card_0.png"), frame[top:bottom, left:right])

            observer = ScreenshotObserver(
                template_dir=str(templates),
                unit_template_dir=str(Path(folder) / "units"),
            )
            observation = observer.observe(frame)
            self.assertEqual(observation.hand_slots[0], "card_0")
            self.assertEqual(observation.hand_slots[1:], [None, None, None])
            self.assertTrue(any("hand card" in w for w in observation.warnings))


class ElixirMeterTests(unittest.TestCase):
    def test_fill_fraction_is_measured_over_the_whole_meter(self):
        frame = blank_frame()
        layout = Layout()
        left = int(layout.elixir[0] * WIDTH)
        right = int(layout.elixir[2] * WIDTH)
        top = int(layout.elixir[1] * HEIGHT)
        bottom = int(layout.elixir[3] * HEIGHT)
        filled = left + int(round(0.7 * (right - left)))
        # Magenta pixel: high red/blue, low green, as in the elixir meter.
        frame[top:bottom, left:filled] = (230, 40, 235)
        observer = ScreenshotObserver(template_dir="missing", unit_template_dir="missing")
        self.assertEqual(observer.observe(frame).elixir, 7)

    def test_empty_meter_reads_zero(self):
        frame = blank_frame()
        observer = ScreenshotObserver(template_dir="missing", unit_template_dir="missing")
        self.assertEqual(observer.observe(frame).elixir, 0)

    def test_bar_must_belong_to_the_opponent_side_to_be_counted(self):
        # A card in the player's own half is not an opponent deployment.
        tracker = OpponentCycle()
        tracker.update_frame(
            [{"name": "hog", "side": "blue", "lane": "left", "progress": 0.2}], 170
        )
        self.assertEqual(tracker.estimate()["play_counts"], {})


class UnitLabelMappingTests(unittest.TestCase):
    def test_every_catalogue_troop_and_building_maps_to_an_arena_unit(self):
        missing = [
            key for key, ref in CARD_CATALOG.items()
            if ref.kind in ("troop", "building") and canonical_card_for_unit(key) != key
        ]
        self.assertEqual(missing, [])

    def test_detector_aliases_resolve_to_canonical_card_keys(self):
        self.assertEqual(canonical_card_for_unit("hog"), "hog_rider")
        self.assertEqual(canonical_card_for_unit("Enemy Mega Knight"), None)
        self.assertEqual(canonical_card_for_unit("mega_knight_evolution"), "mega_knight")
        self.assertEqual(canonical_card_for_unit("skeleton_dragons"), "skeleton_dragons")
        self.assertEqual(canonical_card_for_unit("xbow"), "x_bow")

    def test_unit_aliases_are_real_catalogue_cards(self):
        for label, key in (("mortar", "mortar"), ("goblinstein", "goblinstein"),
                           ("skeleton_dragons", "skeleton_dragons")):
            self.assertIn(key, CARDS)
            self.assertEqual(canonical_card_for_unit(label), key)

    def test_opponent_cycle_records_previously_unmapped_cards(self):
        tracker = OpponentCycle()
        units = [
            {"name": "mortar", "side": "red", "lane": "left", "progress": 0.2},
            {"name": "skeleton_dragons", "side": "red", "lane": "right", "progress": 0.25},
        ]
        estimate = tracker.update_frame(units, 170)
        self.assertEqual(estimate["play_counts"].get("mortar"), 1)
        self.assertEqual(estimate["play_counts"].get("skeleton_dragons"), 1)


class AdvisorPerceptionTests(unittest.TestCase):
    def test_advisor_passes_screen_positions_for_area_spell_clustering(self):
        class FakeObserver:
            layout = Layout()

            def observe(self, _source):
                return Observation(
                    width=WIDTH, height=HEIGHT, elixir=5,
                    own_hand=["fireball"], hand_slots=["fireball"],
                    timer_seconds=120,
                    visible_units=[
                        Detection("archers", 0.94, (190, 150, 220, 180)),
                        Detection("musketeer", 0.93, (225, 160, 255, 190)),
                    ],
                )

        with tempfile.TemporaryDirectory() as folder:
            advisor = ScreenshotAdvisor(
                observer=FakeObserver(),
                opponent_memory=OpponentMemory(Path(folder) / "memory.json"),
            )
            advisor.start_match("spell-cluster-test")
            advice = advisor.analyze("frame")
            self.assertEqual(advice.action.card, "fireball")
            self.assertEqual(advice.action.placement, "spell_cluster")

    def test_opponent_elixir_regenerates_between_visible_card_plays(self):
        class FakeObserver:
            layout = Layout()
            timer = 150

            def observe(self, _source):
                return Observation(
                    width=WIDTH, height=HEIGHT, elixir=5,
                    own_hand=["giant"], hand_slots=["giant"],
                    timer_seconds=self.timer, visible_units=[],
                )

        with tempfile.TemporaryDirectory() as folder:
            observer = FakeObserver()
            memory = OpponentMemory(Path(folder) / "memory.json")
            advisor = ScreenshotAdvisor(observer=observer, opponent_memory=memory)
            advisor.start_match("elixir-clock")
            advisor.analyze("frame")
            before = memory.estimate()["opponent_elixir_estimate"]
            observer.timer = 140
            advisor.analyze("frame")
            after = memory.estimate()["opponent_elixir_estimate"]
            self.assertGreater(after, before)

    def test_persistent_opponent_troop_is_not_counted_as_a_new_play(self):
        class FakeObserver:
            layout = Layout()
            timer = 150

            def observe(self, _source):
                return Observation(
                    width=WIDTH, height=HEIGHT, elixir=5,
                    own_hand=["giant"], hand_slots=["giant"],
                    timer_seconds=self.timer,
                    visible_units=[Detection("hog", 0.9, (140, 200, 190, 260))],
                )

        with tempfile.TemporaryDirectory() as folder:
            observer = FakeObserver()
            memory = OpponentMemory(Path(folder) / "memory.json")
            advisor = ScreenshotAdvisor(observer=observer, opponent_memory=memory)
            advisor.start_match("persistent-troop")
            advisor.analyze("frame")
            observer.timer = 144
            advisor.analyze("frame")
            self.assertEqual(memory.estimate()["play_counts"].get("hog_rider"), 1)

    def test_opponent_play_memory_does_not_repeat_when_timer_is_unreadable(self):
        class FakeObserver:
            layout = Layout()

            def observe(self, _source):
                return Observation(
                    width=WIDTH, height=HEIGHT, elixir=5,
                    own_hand=["giant"], hand_slots=["giant"],
                    timer_seconds=None,
                    visible_units=[Detection("hog", 0.9, (140, 200, 190, 260))],
                )

        with tempfile.TemporaryDirectory() as folder:
            memory = OpponentMemory(Path(folder) / "memory.json")
            advisor = ScreenshotAdvisor(observer=FakeObserver(), opponent_memory=memory)
            advisor.start_match("timer-unreadable")
            advisor.analyze("frame")
            advisor.analyze("frame")
            self.assertEqual(memory.plays, [])

    def test_arena_detection_reaches_the_strategy_as_a_card(self):
        class FakeObserver:
            layout = Layout()

            def observe(self, _source):
                return Observation(
                    width=WIDTH, height=HEIGHT, elixir=6,
                    own_hand=["giant", "archers", "zap", "knight"],
                    hand_slots=["giant", "archers", "zap", "knight"],
                    timer_seconds=150,
                    visible_units=[Detection("hog", 0.9, (140, 200, 190, 260))],
                )

        with tempfile.TemporaryDirectory() as folder:
            advisor = ScreenshotAdvisor(
                observer=FakeObserver(),
                opponent_memory=OpponentMemory(Path(folder) / "memory.json"),
            )
            advisor.start_match("perception-test")
            advisor.analyze("frame")
            memory = advisor.opponent_memory.estimate()
            self.assertEqual(memory["recently_played"], ["hog_rider"])


class AndroidRuntimePlacementTests(unittest.TestCase):
    def test_defender_is_placed_relative_to_the_live_enemy_position(self):
        action = Action("play", "mini_pekka", "left", "defensive")
        x, y = _placement_coordinates(
            action, "blue",
            [{"side": "red", "lane": "left", "screen_y": 0.62}],
        )
        self.assertAlmostEqual(x, 0.25)
        self.assertAlmostEqual(y, 0.69)

    def test_defensive_placement_leads_an_approaching_tracked_troop(self):
        action = Action("play", "mini_pekka", "left", "defensive")
        x, y = _placement_coordinates(
            action, "blue",
            [{
                "side": "red", "lane": "left", "screen_y": 0.58,
                "velocity_y": 0.20,
            }],
        )
        self.assertAlmostEqual(x, 0.25)
        self.assertAlmostEqual(y, 0.666)

    def test_defensive_building_is_centered_to_pull_a_win_condition(self):
        action = Action("play", "cannon", "right", "defensive")
        x, y = _placement_coordinates(
            action, "blue",
            [{"side": "red", "lane": "right", "screen_y": 0.58}],
        )
        self.assertAlmostEqual(x, 0.50)
        self.assertAlmostEqual(y, 0.65)

    def test_area_spell_targets_the_detected_enemy_cluster(self):
        action = Action("play", "fireball", "right", "spell_cluster")
        x, y = _placement_coordinates(
            action, "blue",
            [
                {"side": "red", "lane": "right", "screen_x": 0.70, "screen_y": 0.35},
                {"side": "red", "lane": "right", "screen_x": 0.78, "screen_y": 0.43},
            ],
        )
        self.assertAlmostEqual(x, 0.74)
        self.assertAlmostEqual(y, 0.39)

    def test_area_spell_ignores_distant_same_lane_outlier(self):
        action = Action("play", "fireball", "right", "spell_cluster")
        x, y = _placement_coordinates(
            action, "blue",
            [
                {"side": "red", "lane": "right", "screen_x": 0.70, "screen_y": 0.35},
                {"side": "red", "lane": "right", "screen_x": 0.78, "screen_y": 0.43},
                {"side": "red", "lane": "right", "screen_x": 0.93, "screen_y": 0.18},
            ],
        )
        self.assertAlmostEqual(x, 0.74)
        self.assertAlmostEqual(y, 0.39)


class AndroidRuntimeContractTests(unittest.TestCase):
    def test_wait_response_still_reports_the_proposed_action(self):
        payload = {
            "elixir": 0,
            "timer_seconds": 120,
            "hand_slots": ["giant", "archers", "zap", "knight"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertIsNone(result["command"])
        self.assertIn("action", result)

    def test_unknown_lane_is_dropped_instead_of_guessed(self):
        payload = {
            "elixir": 8,
            "timer_seconds": 100,
            "hand_slots": ["giant", "archers", "zap", "knight"],
            "units": [{"name": "hog_rider", "side": "red", "lane": "middle",
                       "progress": 0.8}],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        # The malformed detection must not be counted as a threat or a play.
        self.assertEqual(result["opponent"]["play_counts"], {})

    def test_opponent_cycle_exposes_played_cards_separately_from_probable_hand(self):
        tracker = OpponentCycle()
        for name in ("knight", "archers", "giant", "fireball", "skeletons",
                     "musketeer", "mini_pekka", "zap"):
            tracker.record_play(name)
        estimate = tracker.estimate()
        self.assertIn("zap", estimate["cards_not_yet_cycled_back"])
        self.assertNotIn("zap", estimate["probable_hand"])


if __name__ == "__main__":
    unittest.main()
