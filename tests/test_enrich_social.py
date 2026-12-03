#!/usr/bin/env python3
"""Instagram and Reddit handles from Wikidata. No network."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import enrich_artists as enrich


class HandleTests(unittest.TestCase):
    def test_instagram_username_and_url(self):
        self.assertEqual(enrich.clean_instagram("mathame_"), "mathame_")
        self.assertEqual(enrich.clean_instagram("@fourtetkieran"), "fourtetkieran")
        self.assertEqual(
            enrich.clean_instagram("https://www.instagram.com/fourtetkieran/"),
            "fourtetkieran",
        )
        self.assertIsNone(enrich.clean_instagram("not a handle"))
        self.assertIsNone(enrich.clean_instagram(".hidden"))
        self.assertEqual(enrich.instagram_url("mathame_"), "https://instagram.com/mathame_")

    def test_reddit_username_and_url(self):
        self.assertEqual(enrich.clean_reddit("fourtet"), "fourtet")
        self.assertEqual(enrich.clean_reddit("https://www.reddit.com/user/fourtet/"), "fourtet")
        self.assertEqual(enrich.clean_reddit("u/fourtet"), "fourtet")
        self.assertIsNone(enrich.clean_reddit("no"))
        self.assertIsNone(enrich.clean_reddit("has space"))
        self.assertEqual(enrich.reddit_url("fourtet"), "https://www.reddit.com/user/fourtet/")

    def test_a_recent_check_is_skipped(self):
        artists = {"Mathame": {"appleMusicUrl": "https://music.apple.com/us/artist/mathame/1"}}
        cache = Path(tempfile.mkdtemp()) / "social.json"
        cache.write_text('{"Mathame": "2026-11-29"}\n', encoding="utf-8")
        changed = enrich.update_social(
            artists, ["Mathame"], force=False, today="2026-11-29", cache_path=cache)
        self.assertEqual(changed, 0)
        self.assertNotIn("instagramUrl", artists["Mathame"])

    def test_one_handle_replaces_and_a_miss_keeps_the_old_link(self):
        artists = {"Mathame": {"instagramUrl": "https://instagram.com/old"}}
        cache = Path(tempfile.mkdtemp()) / "social.json"
        key = enrich.lookup_key("Mathame")

        def found(names):
            return ({key: {"instagram": "mathame_"}}, {key})

        original = enrich.wikidata_social
        enrich.wikidata_social = found
        self.addCleanup(lambda: setattr(enrich, "wikidata_social", original))
        changed = enrich.update_social(artists, ["Mathame"], force=True, today="2026-11-29", cache_path=cache)
        self.assertEqual(changed, 1)
        self.assertEqual(artists["Mathame"]["instagramUrl"], "https://instagram.com/mathame_")

        def missing(names):
            return ({}, {key})

        enrich.wikidata_social = missing
        changed = enrich.update_social(artists, ["Mathame"], force=True, today="2026-11-30", cache_path=cache)
        self.assertEqual(changed, 0)
        self.assertEqual(artists["Mathame"]["instagramUrl"], "https://instagram.com/mathame_")


if __name__ == "__main__":
    unittest.main()
