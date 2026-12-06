import json
import unittest
from pathlib import Path


class CardCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "assets" / "card_catalog.json"
        cls.catalog = json.loads(path.read_text(encoding="utf-8"))

    def test_catalog_has_all_current_reference_entries(self):
        self.assertEqual(self.catalog["total_entries"], 127)
        self.assertEqual(len(self.catalog["cards"]), 127)
        self.assertEqual(self.catalog["playable_card_count"], 123)
        self.assertEqual(self.catalog["tower_troop_count"], 4)

    def test_every_playable_card_has_a_card_art_reference(self):
        playable = [c for c in self.catalog["cards"] if c["playable_from_hand"]]
        self.assertEqual(len(playable), 123)
        missing = [c["name"] for c in playable if not c["image_url"]]
        self.assertEqual(missing, [])

    def test_card_keys_and_names_are_unique(self):
        cards = self.catalog["cards"]
        self.assertEqual(len({c["key"] for c in cards}), len(cards))
        self.assertEqual(len({c["name"] for c in cards}), len(cards))

    def test_tower_troops_are_not_hand_playable(self):
        towers = [c for c in self.catalog["cards"] if c["type"] == "Tower Troop"]
        self.assertEqual(len(towers), 4)
        self.assertTrue(all(not c["playable_from_hand"] for c in towers))


if __name__ == "__main__":
    unittest.main()
