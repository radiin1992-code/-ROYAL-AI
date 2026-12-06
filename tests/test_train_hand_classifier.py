"""Regression tests for the hand-classifier dataset normalizer."""
import json
import tempfile
import unittest
from pathlib import Path

from training.train_hand_classifier import canonical_key, normalize_dataset


ROOT = Path(__file__).resolve().parents[1]


class HandClassifierDatasetTests(unittest.TestCase):
    def _catalogue_classes(self):
        catalogue = json.loads((ROOT / "assets" / "card_catalog.json").read_text(encoding="utf-8"))
        return [card["key"] for card in catalogue["cards"] if card.get("playable_from_hand")][:100]

    def test_sparse_validation_and_test_splits_keep_training_class_map(self):
        classes = self._catalogue_classes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            output = Path(tmp) / "normalized"
            for split, omitted in (("train", set()), ("valid", {classes[-1]}), ("test", {classes[-1], classes[-2]})):
                for key in classes:
                    if key in omitted:
                        continue
                    folder = root / split / key
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / "sample.jpg").write_bytes(b"synthetic-image-placeholder")

            normalized, info = normalize_dataset(root, output)
            self.assertEqual(len(normalized), 100)
            self.assertEqual(info["train_images"], 100)
            self.assertEqual(info["val_images"], 99)
            self.assertEqual(info["test_images"], 98)
            missing_eval_key = canonical_key(classes[-1])
            self.assertTrue((output / "val" / missing_eval_key).is_dir())
            self.assertTrue((output / "test" / missing_eval_key).is_dir())

    def test_validation_class_not_present_in_training_fails_clearly(self):
        classes = self._catalogue_classes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            for key in classes:
                folder = root / "train" / key
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "sample.jpg").write_bytes(b"x")
                folder = root / "valid" / key
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "sample.jpg").write_bytes(b"x")
            extra = root / "valid" / "not_a_real_card"
            extra.mkdir(parents=True)
            (extra / "sample.jpg").write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "absent from training"):
                normalize_dataset(root, Path(tmp) / "normalized")


if __name__ == "__main__":
    unittest.main()
