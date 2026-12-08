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


    def test_player_play_count_requires_stable_single_slot_change(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        initial = ["knight", "archers", "fireball", "hog_rider"]
        changed = ["knight", "archers", "fireball", "musketeer"]
        self.assertEqual(runtime._observe_hand_transition(initial), 0)
        self.assertEqual(runtime._observe_hand_transition(changed), 0)
        self.assertEqual(runtime._observe_hand_transition(changed), 1)
        # Multiple simultaneous changes are treated as recognition noise.
        noisy = ["pekka", "archers", "fireball", "musketeer"]
        self.assertEqual(runtime._observe_hand_transition(noisy), 1)
        runtime.reset_match()
        self.assertEqual(runtime._observe_hand_transition(initial), 0)

    def test_player_play_count_survives_unrecognized_unchanged_hand_slot(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        initial = ["knight", None, "fireball", "hog_rider"]
        changed = ["knight", None, "fireball", "musketeer"]
        self.assertEqual(runtime._observe_hand_transition(initial), 0)
        self.assertEqual(runtime._observe_hand_transition(changed), 0)
        self.assertEqual(runtime._observe_hand_transition(changed), 1)

    def test_player_play_count_ignores_transition_into_or_out_of_unknown_slot(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        initial = ["knight", "archers", "fireball", "hog_rider"]
        unknown_change = ["knight", None, "fireball", "hog_rider"]
        self.assertEqual(runtime._observe_hand_transition(initial), 0)
        self.assertEqual(runtime._observe_hand_transition(unknown_change), 0)
        self.assertEqual(runtime._observe_hand_transition(unknown_change), 0)
        # Re-establish a fully known baseline before accepting a later play.
        known = ["knight", "musketeer", "fireball", "hog_rider"]
        self.assertEqual(runtime._observe_hand_transition(known), 0)
        self.assertEqual(runtime._observe_hand_transition(known), 0)
        played = ["knight", "musketeer", "fireball", "mini_pekka"]
        self.assertEqual(runtime._observe_hand_transition(played), 0)
        self.assertEqual(runtime._observe_hand_transition(played), 1)

    def test_new_match_timer_resets_player_and_opponent_memory(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        first = {
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "elixir": 8, "timer_seconds": 100, "units": [],
        }
        runtime.analyze_state(first)
        changed = ["knight", "archers", "fireball", "musketeer"]
        runtime._observe_hand_transition(changed)
        runtime._observe_hand_transition(changed)
        self.assertEqual(runtime._PLAYER_PLAYS, 1)
        self.assertEqual(len(runtime._OPPONENT.observed), 0)
        # A fresh 3:00 countdown after a lower timer must reset both trackers.
        runtime.analyze_state({
            "hand_slots": first["hand_slots"],
            "elixir": 5, "timer_seconds": 180, "units": [],
        })
        self.assertEqual(runtime._PLAYER_PLAYS, 0)
        self.assertEqual(len(runtime._OPPONENT.observed), 0)

    def test_live_strategy_command_includes_selected_card_and_slot(self):
        from unittest.mock import patch
        from royal_ai import android_runtime as runtime
        from royal_ai.models import Action

        runtime.reset_match()
        payload = {
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "elixir": 8, "timer_seconds": 150, "units": [],
        }
        with patch.object(runtime._AGENT, "choose",
                          return_value=Action("play", "knight", "left", "back")):
            result = json.loads(runtime.analyze_state(payload))

        self.assertEqual(result["reason"], "strategy_decision")
        self.assertEqual(result["command"]["card"], "knight")
        self.assertEqual(result["command"]["slot"], 0)
        self.assertEqual(result["hand_slots"], payload["hand_slots"])
        self.assertEqual(result["hand_slot_confidences"], [None, None, None, None])
        self.assertGreaterEqual(result["command"]["x"], 0.03)
        self.assertLessEqual(result["command"]["x"], 0.97)
        self.assertGreaterEqual(result["command"]["y"], 0.12)
        self.assertLessEqual(result["command"]["y"], 0.82)


    def test_wait_response_preserves_hand_slots_for_android_retry_guard(self):
        from unittest.mock import patch
        from royal_ai import android_runtime as runtime
        from royal_ai.models import Action

        runtime.reset_match()
        hand = ["knight", "archers", "fireball", "hog_rider"]
        payload = {
            "hand_slots": hand,
            "hand_slot_confidences": [0.91, 0.88, 0.93, 0.90],
            "elixir": 1, "timer_seconds": 120, "units": [],
        }
        with patch.object(runtime._AGENT, "choose", return_value=Action("wait")):
            result = json.loads(runtime.analyze_state(payload))

        self.assertTrue(result["ready"])
        self.assertIsNone(result["command"])
        self.assertEqual(result["hand_slots"], hand)
        self.assertEqual(result["hand_slot_confidences"], payload["hand_slot_confidences"])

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


    def test_malformed_json_is_rejected_with_reason(self):
        result = json.loads(analyze_state("{not-json"))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "malformed_json")
        self.assertIsNone(result["command"])

    def test_stale_observation_is_rejected(self):
        import time
        payload = {
            "schema_version": 1,
            "observed_at_ms": int(time.time() * 1000) - 10000,
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "stale_observation")

    def test_unreadable_elixir_preserves_observations_but_blocks_strategy(self):
        payload = {
            "elixir": None, "timer_seconds": 120,
            "hand_slots": ["knight", None, "fireball", "hog_rider"],
            "hand_slot_confidences": [0.91, 0.0, 0.93, 0.90],
            "units": [{"name": "hog_rider", "side": "red", "lane": "left"}],
            "towers": [{"name": "ally_king_tower", "type": "king", "side": "blue"}],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "invalid_elixir")
        self.assertTrue(result["placement_blocked"])
        self.assertIsNone(result["command"])
        self.assertIsNone(result["action"])
        self.assertEqual(result["tracked_units"], payload["units"])
        self.assertEqual(result["visible_towers"], payload["towers"])
        self.assertEqual(result["hand_slots"], payload["hand_slots"])
        self.assertEqual(result["hand_slot_confidences"], payload["hand_slot_confidences"])

    def test_invalid_elixir_is_rejected(self):
        payload = {
            "elixir": 11, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "invalid_elixir")

    def test_unknown_hand_label_remains_unknown(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["unmapped_model_label", None, None, None],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "vision_not_confident")




    def test_valid_landscape_geometry_is_accepted(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        payload = {
            "schema_version": 1, "screen_width": 1920, "screen_height": 1080,
            "orientation": "landscape", "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])

    def test_portrait_geometry_is_rejected_until_a_calibrated_transform_exists(self):
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        payload = {
            "schema_version": 1, "screen_width": 1080, "screen_height": 1920,
            "orientation": "portrait", "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "unsupported_portrait_match_frame")
        self.assertIsNone(result["command"])

    def test_orientation_must_match_screenshot_geometry(self):
        payload = {
            "schema_version": 1, "screen_width": 1920, "screen_height": 1080,
            "orientation": "portrait", "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "orientation_geometry_mismatch")

    def test_out_of_bounds_detection_coordinates_are_dropped(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [{
                "name": "hog_rider", "side": "red", "lane": "left",
                "progress": 0.7, "screen_x": 1.4, "screen_y": 0.5,
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["opponent"]["play_counts"], {})



    def test_valid_tower_observations_are_preserved_without_inventing_hp(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
            "towers": [{
                "name": "ally_king_tower", "type": "king", "side": "blue",
                "screen_x": 0.5, "screen_y": 0.91, "confidence": 0.93, "hp": None,
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(len(result["visible_towers"]), 1)
        self.assertEqual(result["visible_towers"][0]["type"], "king")
        self.assertIsNone(result["visible_towers"][0]["hp"])

    def test_invalid_tower_geometry_is_dropped_not_guessed(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
            "towers": [{
                "name": "enemy_princess_tower", "type": "princess", "side": "red",
                "screen_x": 1.4, "screen_y": 0.4, "confidence": 0.9,
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["visible_towers"], [])

    def test_malformed_tower_collection_is_rejected(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [], "towers": {"king": "unknown"},
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "invalid_towers_payload")



    def test_low_confidence_enemy_detection_is_excluded(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [{
                "name": "hog_rider", "side": "red", "lane": "left",
                "progress": 0.7, "confidence": 0.12,
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["opponent"]["play_counts"], {})
        self.assertEqual(result["tracked_units"], [])

    def test_tracker_motion_is_forwarded_to_live_tactical_state(self):
        import time
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        base = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["mini_pekka", "archers", "fireball", "hog_rider"],
            "units": [{
                "name": "giant", "side": "red", "lane": "left",
                "progress": 0.65, "screen_x": 0.45, "screen_y": 0.55,
                "confidence": 0.95,
            }],
        }
        first = json.loads(analyze_state(base))
        self.assertTrue(first["ready"])
        time.sleep(0.02)
        moved = dict(base)
        moved["units"] = [dict(base["units"][0], screen_y=0.60, progress=0.70)]
        second = json.loads(analyze_state(moved))
        self.assertTrue(second["ready"])
        self.assertEqual(len(second["tracked_units"]), 1)
        self.assertGreater(second["tracked_units"][0]["velocity_y"], 0.0)
        runtime.reset_match()

    def test_non_numeric_velocity_does_not_reach_tactical_engine(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [{
                "name": "hog_rider", "side": "red", "lane": "left",
                "progress": 0.7, "screen_x": 0.5, "screen_y": 0.6,
                "velocity_y": "fast",
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["opponent"]["play_counts"], {})
        self.assertEqual(result["tracked_units"], [])

    def test_malformed_optional_unit_stats_are_dropped_safely(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [{
                "name": "hog_rider", "side": "red", "lane": "left",
                "progress": 0.7, "hp": "not-a-number",
            }],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["opponent"]["play_counts"], {})

    def test_boolean_schema_version_is_rejected(self):
        payload = {
            "schema_version": True,
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "unsupported_schema_version")

    def test_boolean_observation_timestamp_is_rejected(self):
        payload = {
            "schema_version": 1, "observed_at_ms": True,
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "invalid_observation_timestamp")



    def test_recommendation_explains_card_threat_region_and_expiry(self):
        from royal_ai import android_runtime as runtime
        from royal_ai.models import Action
        recommendation = runtime._build_recommendation(
            Action("play", "hog_rider", "left", "back"),
            "blue",
            [{
                "name": "mega_knight", "side": "red", "lane": "left",
                "progress": 0.72, "confidence": 0.91, "track_id": 8,
            }],
            ["hog_rider", "archers", "fireball", "knight"],
            [0.88, 0.90, 0.92, 0.94],
            {"x": 0.25, "y": 0.80},
            {"uncertainty": 1.0},
            1000,
        )
        self.assertEqual(recommendation["status"], "recommended")
        self.assertEqual(recommendation["card"], "hog_rider")
        self.assertEqual(recommendation["threat"]["name"], "mega_knight")
        self.assertEqual(recommendation["suggested_region"]["lane"], "left")
        self.assertEqual(recommendation["expires_at_ms"], 5500)
        self.assertGreater(recommendation["confidence_score"], 0.0)
        self.assertIn("not a probability", recommendation["confidence_basis"])
        self.assertTrue(recommendation["reason"])

    def test_live_recommendation_and_command_share_expiration(self):
        import time
        from royal_ai import android_runtime as runtime
        runtime.reset_match()
        observed = int(time.time() * 1000)
        payload = {
            "schema_version": 1, "observed_at_ms": observed,
            "elixir": 10, "timer_seconds": 120,
            "hand_slots": ["hog_rider", "archers", "fireball", "knight"],
            "hand_slot_confidences": [0.91, 0.90, 0.89, 0.92],
            "units": [], "towers": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertTrue(result["ready"])
        self.assertEqual(result["recommendation"]["expires_at_ms"], observed + 4500)
        self.assertLessEqual(result["recommendation"]["expires_at_ms"] - observed, 5000)
        if result["command"] is not None:
            self.assertEqual(
                result["command"]["expires_at_ms"],
                result["recommendation"]["expires_at_ms"],
            )

    def test_invalid_hand_confidence_contract_is_rejected(self):
        payload = {
            "elixir": 5, "timer_seconds": 120,
            "hand_slots": ["knight", "archers", "fireball", "hog_rider"],
            "hand_slot_confidences": [0.9, 0.8],
            "units": [],
        }
        result = json.loads(analyze_state(payload))
        self.assertFalse(result["ready"])
        self.assertEqual(result["reason"], "invalid_hand_confidences")



if __name__ == "__main__":
    unittest.main()
