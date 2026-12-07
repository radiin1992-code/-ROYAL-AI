import unittest

from royal_ai.tracking import ObjectTracker


class ObjectTrackerTests(unittest.TestCase):
    def test_new_detection_gets_identity_and_unknown_direction(self):
        tracker = ObjectTracker()
        result = tracker.update([{
            "name": "hog_rider", "side": "red", "lane": "left",
            "screen_x": 0.25, "screen_y": 0.30, "confidence": 0.9,
        }], now=10.0)
        self.assertEqual(result[0]["tracking_status"], "new")
        self.assertEqual(result[0]["direction"], "unknown")
        self.assertEqual(result[0]["track_id"], 1)

    def test_consecutive_frames_preserve_track_and_measure_velocity(self):
        tracker = ObjectTracker()
        first = {"name": "hog_rider", "side": "red", "lane": "left",
                 "screen_x": 0.25, "screen_y": 0.30, "confidence": 0.9}
        second = dict(first, screen_y=0.36)
        tracker.update([first], now=10.0)
        result = tracker.update([second], now=10.5)[0]
        self.assertEqual(result["tracking_status"], "tracked")
        self.assertEqual(result["track_id"], 1)
        self.assertAlmostEqual(result["previous_y"], 0.30)
        self.assertAlmostEqual(result["velocity_y"], 0.12)
        self.assertEqual(result["direction"], "down")

    def test_velocity_smoothing_reduces_single_frame_jitter(self):
        tracker = ObjectTracker()
        base = {
            "name": "hog_rider", "side": "red", "lane": "left",
            "screen_x": 0.25, "screen_y": 0.30, "confidence": 0.9,
        }
        tracker.update([base], now=10.0)
        first = tracker.update([dict(base, screen_y=0.36)], now=10.5)[0]
        second = tracker.update([dict(base, screen_y=0.40)], now=11.0)[0]
        self.assertAlmostEqual(first["velocity_y"], 0.12)
        self.assertAlmostEqual(second["velocity_y"], 0.106)
        self.assertGreater(second["velocity_y"], 0.08)
        self.assertLess(second["velocity_y"], 0.12)

    def test_different_side_or_identity_never_shares_track(self):
        tracker = ObjectTracker()
        tracker.update([{"name": "hog_rider", "side": "red", "lane": "left",
                         "screen_x": 0.25, "screen_y": 0.30}], now=1.0)
        result = tracker.update([{"name": "hog_rider", "side": "blue", "lane": "left",
                                  "screen_x": 0.25, "screen_y": 0.31}], now=1.2)[0]
        self.assertEqual(result["tracking_status"], "new")
        self.assertEqual(result["track_id"], 2)

    def test_unknown_or_invalid_position_is_not_guessed(self):
        tracker = ObjectTracker()
        result = tracker.update([{"name": "unknown", "side": "red", "lane": "left"}], now=1.0)[0]
        self.assertIsNone(result["track_id"])
        self.assertEqual(result["tracking_status"], "unknown")
        self.assertIsNone(result["velocity_x"])

    def test_stale_track_expires(self):
        tracker = ObjectTracker(max_age=1.0)
        first = {"name": "knight", "side": "blue", "lane": "right",
                 "screen_x": 0.75, "screen_y": 0.75}
        tracker.update([first], now=1.0)
        result = tracker.update([first], now=3.0)[0]
        self.assertEqual(result["tracking_status"], "new")
        self.assertEqual(result["track_id"], 2)

    def test_reset_clears_track_ids(self):
        tracker = ObjectTracker()
        first = {"name": "knight", "side": "blue", "lane": "right",
                 "screen_x": 0.75, "screen_y": 0.75}
        tracker.update([first], now=1.0)
        tracker.reset()
        result = tracker.update([first], now=2.0)[0]
        self.assertEqual(result["track_id"], 1)


if __name__ == "__main__":
    unittest.main()
