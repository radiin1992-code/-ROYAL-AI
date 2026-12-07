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

    def test_upstream_hand_label_variants_map_to_catalogue(self):
        self.assertEqual(
            EXPORT.runtime_labels(
                "cards",
                ["beserker", "mega-miner", "mirror", "snowball",
                 "snowball-evo", "spirit-empress"],
            ),
            ["berserker", "mighty_miner", "mirror", "giant_snowball",
             "giant_snowball_evo", "spirit_empress"],
        )

    def test_mystery_placeholder_is_preserved_as_non_playable_sentinel(self):
        self.assertEqual(
            EXPORT.runtime_labels("cards", ["mystery-card"]),
            ["unknown_card"],
        )

    def test_unknown_hand_label_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "do not map"):
            EXPORT.runtime_labels("cards", ["not-a-real-card"])

    def test_alias_collision_uses_unique_non_playable_sentinel(self):
        self.assertEqual(
            EXPORT.runtime_labels("cards", ["Hog Rider", "hog_rider"]),
            ["hog_rider", "unknown_card_duplicate_1"],
        )

    def test_non_hand_labels_are_preserved_for_side_prefix_decoding(self):
        labels = ["ally_hog", "enemy_mega_knight"]
        self.assertEqual(EXPORT.runtime_labels("troops", labels), labels)

    def test_sha256_is_stable_for_model_artifact_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            artifact = Path(folder) / "fixture.bin"
            artifact.write_bytes(b"royal-ai-model-fixture")
            self.assertEqual(
                EXPORT.sha256_file(artifact),
                "58e55644c180185b97f75019abcabdbaa5300ecb059dc6e2d5add896846eb342",
            )


    def test_exported_asset_names_match_android_runtime_constants(self):
        kotlin = (
            ROOT / "android/app/src/main/java/com/radiin/royalai/OnDeviceVision.kt"
        ).read_text(encoding="utf-8")
        for config in EXPORT.MODELS.values():
            self.assertIn(config["target"], kotlin)
            self.assertIn(config["classes"], kotlin)
        self.assertIn("royal_ai_model_manifest.json", kotlin)
        exporter_source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('manifest["license_file"] = "THIRD_PARTY_CRBOT_LICENSE.txt"', exporter_source)
        self.assertIn('manifest.getString("license_file")', kotlin)



if __name__ == "__main__":
    unittest.main()
