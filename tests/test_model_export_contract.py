import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "export_vision_models.py"
SPEC = importlib.util.spec_from_file_location("royal_ai_model_export", SCRIPT)
EXPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORT)


class ModelExportContractTests(unittest.TestCase):
    def test_hand_labels_are_canonicalized_to_playable_card_keys(self):
        self.assertEqual(
            EXPORT.runtime_labels("cards", ["Hog Rider", "Fireball", "archers"]),
            ["hog_rider", "fireball", "archers"],
        )

    def test_unknown_hand_label_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "do not map"):
            EXPORT.runtime_labels("cards", ["mystery card"])

    def test_alias_collision_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "collide"):
            EXPORT.runtime_labels("cards", ["Hog Rider", "hog_rider"])

    def test_non_hand_labels_are_preserved_for_side_prefix_decoding(self):
        labels = ["ally_hog", "enemy_mega_knight"]
        self.assertEqual(EXPORT.runtime_labels("troops", labels), labels)

    def test_sha256_is_stable_for_model_artifact_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            artifact = Path(folder) / "fixture.bin"
            artifact.write_bytes(b"royal-ai-model-fixture")
            self.assertEqual(
                EXPORT.sha256_file(artifact),
                "3d1f6e1d50e5e9f20b1d3e5bcb9cbbabbbf7f42c5b7d1f1f3a5f8c0b8d7e3a9a",
            )


if __name__ == "__main__":
    unittest.main()
