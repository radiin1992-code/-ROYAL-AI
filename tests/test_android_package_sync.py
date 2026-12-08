from pathlib import Path
import unittest


class EmbeddedAndroidPackageSyncTests(unittest.TestCase):
    def test_android_service_is_recommendation_only(self):
        project = Path(__file__).resolve().parents[1]
        service = (project / "android/app/src/main/java/com/radiin/royalai/RoyalAccessibilityService.kt").read_text()
        activity = (project / "android/app/src/main/java/com/radiin/royalai/MainActivity.kt").read_text()
        for forbidden in ("dispatchGesture", "GestureDescription", "dispatchCardPlacement", "performPlacement"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, service)
        self.assertIn("LIVE AI RECOMMENDATIONS ACTIVE", activity)
        self.assertNotIn("AUTO CARD PLACEMENT", activity)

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
