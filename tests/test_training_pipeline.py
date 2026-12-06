"""Offline checks for the training data plumbing.

They cover class-name normalisation and dataset writing. They do not measure
model accuracy: no model is trained here.
"""
import json
import tempfile
import unittest
from pathlib import Path

from training.fetch_public_dataset import build_class_map, split_for
from training.train_detector import canonical_classes, build_class_remap
from tools.download_card_icons import canonical_key, plan, playable_keys

ROOT = Path(__file__).resolve().parents[1]


class DetectorClassMappingTests(unittest.TestCase):
    def test_dataset_names_map_to_catalog_card_keys(self):
        names = ["archer-queen", "hog-rider", "mega-knight-evolution",
                 "ice-wizard-hero", "elite-barbarian", "xbow"]
        mapping, unmapped, collisions = canonical_classes(names)
        self.assertEqual(unmapped, [])
        self.assertEqual(collisions, [])
        self.assertEqual(mapping, ["archer_queen", "hog_rider", "mega_knight",
                                   "ice_wizard", "elite_barbarians", "x_bow"])

    def test_unknown_label_stops_the_run_instead_of_being_dropped(self):
        mapping, unmapped, _ = canonical_classes(["knight", "not-a-card"])
        self.assertEqual(mapping[0], "knight")
        self.assertIsNone(mapping[1])
        self.assertEqual(unmapped, [(1, "not-a-card")])

    def test_two_names_for_one_card_are_reported_as_a_collision(self):
        _, _, collisions = canonical_classes(["hog", "hog-rider"])
        self.assertEqual(len(collisions), 1)
        self.assertEqual(collisions[0][3], "hog_rider")

    def test_side_labels_keep_ownership_and_unknown_labels_are_dropped(self):
        names, remap, unmapped, collisions = build_class_remap(
            ["ally_knight", "enemy_knight", "not-a-card", "hog-rider", "enemy_hog"]
        )
        self.assertEqual(names, ["ally_knight", "enemy_knight", "hog_rider", "enemy_hog_rider"])
        self.assertEqual(remap, {0: 0, 1: 1, 3: 2, 4: 3})
        self.assertEqual(unmapped, [(2, "not-a-card")])
        self.assertEqual(collisions, [])


class DatasetConverterTests(unittest.TestCase):
    def test_class_map_drops_unmapped_classes_and_renumbers(self):
        keys, remap, dropped = build_class_map(
            ["knight", "not-a-card", "hog-rider"]
        )
        self.assertEqual(keys, ["hog_rider", "knight"])
        self.assertNotIn(1, remap)
        self.assertEqual(remap[0], 1)
        self.assertEqual(remap[2], 0)
        self.assertEqual(dropped, ["not-a-card"])

    def test_val_split_is_deterministic_and_a_fifth_of_ids(self):
        ids = [f"frame-{index}" for index in range(500)]
        splits = [split_for(value) for value in ids]
        self.assertEqual(splits, [split_for(value) for value in ids])
        self.assertAlmostEqual(splits.count("val") / len(splits), 0.2, delta=0.05)


class CardIconTemplateTests(unittest.TestCase):
    def test_listing_plan_keeps_playable_cards_and_skips_variants(self):
        allowed = playable_keys(ROOT / "assets/card_catalog.json")
        self.assertIn("archer_queen", allowed)
        listing = [
            {"name": "archer-queen.png"},
            {"name": "archers-ev1.png"},
            {"name": "hog-rider.png"},
            {"name": "tower-troop.png"},
        ]
        selected, skipped = plan(listing, {"archer_queen", "hog_rider"})
        self.assertEqual([key for key, _ in selected], ["archer_queen", "hog_rider"])
        self.assertEqual(len(skipped), 2)

    def test_icon_file_names_become_canonical_keys(self):
        self.assertEqual(canonical_key("archer-queen"), "archer_queen")
        self.assertEqual(canonical_key("skeleton-army"), "skeleton_army")


class CatalogConsistencyTests(unittest.TestCase):
    def test_every_playable_card_can_be_a_hand_template(self):
        catalog = json.loads((ROOT / "assets/card_catalog.json").read_text(encoding="utf-8"))
        keys = playable_keys(ROOT / "assets/card_catalog.json")
        self.assertEqual(len(keys), sum(1 for card in catalog["cards"]
                                        if card.get("playable_from_hand")))
        self.assertTrue(all("-" not in key for key in keys))


if __name__ == "__main__":
    unittest.main()
