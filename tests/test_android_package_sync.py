from pathlib import Path
import unittest


class EmbeddedAndroidPackageSyncTests(unittest.TestCase):
    def test_android_auto_placement_requires_multi_signal_gate(self):
        project = Path(__file__).resolve().parents[1]
        service = (project / "android/app/src/main/java/com/radiin/royalai/RoyalAccessibilityService.kt").read_text()
        gate = (project / "android/app/src/main/java/com/radiin/royalai/AutoPlacementGate.kt").read_text()
        activity = (project / "android/app/src/main/java/com/radiin/royalai/MainActivity.kt").read_text()
        config = (project / "android/app/src/main/res/xml/accessibility_service_config.xml").read_text()
        self.assertIn("AutoPlacementGate.evaluate", service)
        self.assertIn("dispatchGesture", service)
        self.assertIn("same recommendation in 2 frames", gate)
        self.assertIn("tower evidence present", gate)
        self.assertIn("hand confidence ≥ 0.82", gate)
        self.assertIn('android:canPerformGestures="true"', config)
        self.assertIn("START ROYAL AI & OPEN CLASH", activity)

    def test_strategy_sources_match_embedded_android_package(self):
        root = Path(__file__).resolve().parents[1] / "royal_ai"
        embedded = Path(__file__).resolve().parents[1] / "android/app/src/main/python/royal_ai"
        for name in (
            "agent.py",
            "cards.py",
            "knowledge.py",
            "models.py",
            "opponent.py",
            "android_runtime.py",
            "tracking.py",
        ):
            with self.subTest(module=name):
                self.assertEqual((root / name).read_bytes(), (embedded / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
