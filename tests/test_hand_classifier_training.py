i}port json
import tempfile
import unittest
from pathlib import Path

from training.train_hand_classifier import canonical_key, normalize_dataset


class HandClassifierPreparationTests(unittest.TestCase):
    def test_canonical_card_names(self):
        self.assertEqual(canonical_key("Archer Queen"), "archer_queen")
        self.assertEqual(canonical_key("The Log"), "the_log")
        self.assertEqual(canonical_key("lighhning"), "lightning")
        self.assertEqual(canonical_key("MiniPekka"), "mini_pekka")
        self.assertEqual(canonical_key("MegaMinion"), "mega_minion")
        self.assertEqual(canonical_key("RoyalGhost"), "royal_ghost")

    def test_normalize_train_and_validation_folders(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"
            destination = root / "normalized"
            catalog = json.loads(
                (Path(__file__).resolve().parents[1] / "assets/card_catalog.json")
                .read_text(encoding="utf-8")
            )
            names = sorted(
                card["key"] for card in catalog["cards"]
                if card.get("playable_from_hand")
            )[:100]
            for split in ("train", "valid", "test"):
                for name in names:
                    folder = source / split / name
                    folder.mkdir(parents=True)
                    (folder / "sample.jpg").write_bytes(b"test")
            classes, report = normalize_dataset(source, destination)
            self.assertEqual(len(classes), 100)
            # Exported class names are what the app compares against CARDS, so
            # they must be the canonical snake_case keys, not the catalogue's
            # kebab-case source folder names.
            self.assertEqual(classes, sorted(canonical_key(name) for name in names))
            self.assertIn("archer_queen", classes)
            self.assertFalse(any("-" in name for name in classes))
            self.assertEqual(report["train_images"], 100)
            self.assertEqual(report["val_images"], 100)
            # Folders are written under the canonical card key, which is what
            # ultralytics reads back as the class name.
            self.assertTrue((destination / "train" / classes[0] / "sample.jpg").is_file())
            self.assertTrue((destination / "val" / classes[-1] / "sample.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
