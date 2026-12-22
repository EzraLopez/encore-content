#!/usr/bin/env python3
"""An artist may be in two scenes' lists (Dec 21, 2026: Maná is Latin and
rock). Run: python3 tests/test_scene_artists.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import enrich_artists  # noqa: E402
import validate_config  # noqa: E402


class SceneArtists(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "scene-artists.json"
        self.was = enrich_artists.SCENE_ARTISTS
        enrich_artists.SCENE_ARTISTS = self.path
        validate_config.errors.clear()

    def tearDown(self):
        enrich_artists.SCENE_ARTISTS = self.was
        validate_config.errors.clear()
        self.dir.cleanup()

    def write(self, lists):
        self.path.write_text(json.dumps(lists), encoding="utf-8")

    def test_the_first_list_leads_and_scenes_names_them_all(self):
        self.write({"latin": ["Feid", "Maná"], "rock": ["Maná"]})
        artists = {"Maná": {"color": "#111111"}, "Old": {"scene": "rock", "sceneOrder": 1, "scenes": ["rock", "latin"]}}
        enrich_artists.apply_scenes(artists)
        self.assertEqual(artists["Maná"], {"color": "#111111", "scene": "latin", "sceneOrder": 2, "scenes": ["latin", "rock"]})
        self.assertEqual(artists["Feid"], {"scene": "latin", "sceneOrder": 1})
        self.assertNotIn("Old", artists)

    def test_the_validator_reads_the_same(self):
        self.write({"latin": ["Feid", "Maná"], "rock": ["Maná"]})
        config = self.path.parent / "config.json"
        self.assertEqual(validate_config.load_scene_artists(config), {"Feid": ["latin"], "Maná": ["latin", "rock"]})
        self.assertEqual(validate_config.load_scene_orders(config), {"Feid": 1, "Maná": 2})
        self.assertEqual(validate_config.errors, [])

    def test_twice_in_one_list_or_an_unknown_scene_is_an_error(self):
        self.write({"latin": ["Feid", "Feid"], "jazz": ["X"]})
        validate_config.load_scene_artists(self.path.parent / "config.json")
        self.assertEqual(len(validate_config.errors), 2)


if __name__ == "__main__":
    unittest.main()
