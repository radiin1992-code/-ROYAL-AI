import unittest

from tools.download_card_audio_references import select_references


class AudioReferenceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {
            "playable_card_count": 2,
            "cards": [
                {"key": "hog_rider", "name": "Hog Rider", "playable_from_hand": True},
                {"key": "knight", "name": "Knight", "playable_from_hand": True},
                {"key": "tower", "name": "Tower Troop", "playable_from_hand": False},
            ],
        }

    def test_selects_labelled_deployment_samples_by_card_folder(self):
        tree = [
            {"type": "blob", "path": "Cards/Hog Rider/hogrider_deploy_01.ogg", "size": 120},
            {"type": "blob", "path": "Cards/Hog Rider/hogrider_attack_01.ogg", "size": 100},
            {"type": "blob", "path": "Cards/Knight/knight_deploy_01.ogg", "size": 110},
            {"type": "blob", "path": "Cards/Tower/tower_deploy_01.ogg", "size": 90},
        ]
        selected, coverage = select_references(tree, self.catalog)
        self.assertEqual(coverage, ["hog_rider", "knight"])
        self.assertEqual({item["card"] for item in selected}, {"hog_rider", "knight"})
        self.assertEqual(len(selected), 2)

    def test_prefers_non_voice_and_base_deploy_samples(self):
        tree = [
            {"type": "blob", "path": "Cards/Knight/knight_deploy_vo_01.ogg", "size": 10},
            {"type": "blob", "path": "Cards/Knight/knight_evo_deploy_01.ogg", "size": 10},
            {"type": "blob", "path": "Cards/Knight/knight_deploy_01.ogg", "size": 10},
            {"type": "blob", "path": "Cards/Knight/knight_deploy_02.ogg", "size": 10},
        ]
        selected, _ = select_references(tree, self.catalog, per_card=2)
        paths = [item["path"] for item in selected]
        self.assertEqual(paths, [
            "Cards/Knight/knight_deploy_01.ogg",
            "Cards/Knight/knight_deploy_02.ogg",
        ])

    def test_ignores_non_audio_and_unlabelled_events(self):
        tree = [
            {"type": "blob", "path": "Cards/Hog Rider/icon.png", "size": 10},
            {"type": "blob", "path": "Cards/Hog Rider/hogrider_attack_01.ogg", "size": 10},
            {"type": "blob", "path": "Menu/deploy_01.ogg", "size": 10},
        ]
        selected, coverage = select_references(tree, self.catalog)
        self.assertEqual(selected, [])
        self.assertEqual(coverage, [])


if __name__ == "__main__":
    unittest.main()
