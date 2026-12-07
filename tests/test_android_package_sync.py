from pathlib import Path
import unittest


class EmbeddedAndroidPackageSyncTests(unittest.TestCase):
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
