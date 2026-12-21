#!/usr/bin/env python3
"""tools/related_artists.py: photo addresses, who gets in, and the checks."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import related_artists as r  # noqa: E402

UUID = "1b8be2ae-a83a-e066-4172-5367a548f5cf"
NEW = f"{r.PHOTO_BASE}Features115/v4/1b/8b/e2/{UUID}/pr_source.png/300x300bb.jpg"
OLD = f"{r.PHOTO_BASE}Music/1e/63/3c/mzi.iixjndig.jpg/300x300ac.jpg"


def answer(name, similar=(), genre="House"):
    return {"name": name, "genres": [genre], "art": NEW, "similar": [[i, n, NEW] for i, n in similar]}


def link(i):
    return f"https://music.apple.com/us/artist/x/{i}"


class Photos(unittest.TestCase):
    def test_an_address_comes_back(self):
        self.assertEqual(r.photo_tail(NEW), f"Features115/{UUID}/pr_source.png")
        for url in (NEW, OLD):
            self.assertEqual(r.photo_url(r.photo_tail(url)).rsplit("/", 1)[0], url.rsplit("/", 1)[0])

    def test_no_photo(self):
        self.assertIsNone(r.photo_tail(""))
        self.assertIsNone(r.photo_tail("https://example.com/a.jpg"))


class Building(unittest.TestCase):
    def build(self):
        config = {"festivals": [{"lineup": [{"artist": "ALPHA"}, {"artist": "Alpha b2b Beta"}]}, {"lineup": [{"artist": "ALPHA"}]}],
                  "artists": {"ALPHA": {"appleMusicUrl": link(1), "imageUrl": "https://x/a.jpg"},
                              "Alpha b2b Beta": {"appleMusicUrl": link(2)}}}
        crawled = {"1": answer("Alpha", [("2", "Beta"), ("3", "Gamma"), ("1", "Alpha")]),
                   "2": answer("Beta", [("1", "Alpha"), ("3", "Gamma")]),
                   "3": answer("Gamma", [("1", "Alpha"), ("4", "Delta")], "Metal")}
        return r.build(config, crawled, [])

    def test_a_billing_is_its_artist(self):
        names = [row[0] for row in self.build()["artists"]]
        self.assertIn("Beta", names)
        self.assertNotIn("Alpha b2b Beta", names)

    def test_apples_spelling_and_the_catalogs_photo(self):
        rows = {row[0]: row for row in self.build()["artists"]}
        self.assertEqual(len(rows["Alpha"]), 3, "the catalog has the photo")
        self.assertEqual(rows["Beta"][3], f"Features115/{UUID}/pr_source.png")

    def test_related_are_places_and_never_oneself(self):
        data = self.build()
        rows = data["artists"]
        alpha = next(row for row in rows if row[0] == "Alpha")
        self.assertEqual([rows[n][0] for n in alpha[2]], ["Beta", "Gamma"])
        self.assertEqual(next(row for row in rows if row[0] == "Gamma")[1], "r")


class Checks(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "v2" / "related-artists.json").read_text(encoding="utf-8"))

    def test_the_published_file_is_right(self):
        self.assertEqual(r.problems(self.data), [])

    def test_the_popular_can_all_grow(self):
        rows, popular = self.data["artists"], self.data["popular"]
        for key, places in popular.items():
            for n in places:
                self.assertGreaterEqual(len(rows[n][2]), 4, f"{rows[n][0]} in {key}")
        self.assertIn("Fred again..", [rows[n][0] for n in popular["popular"][:14]])

    def test_whoever_a_first_open_shows_first_has_a_photo_here(self):
        rows = self.data["artists"]
        for key, places in self.data["popular"].items():
            for n in places:
                self.assertEqual(len(rows[n]), 4, f"{rows[n][0]} in {key}")

    def test_latin_is_there_and_some_are_rock_too(self):
        rows, popular = self.data["artists"], self.data["popular"]
        kinds = {row[0]: row[1] for row in rows}
        for name in ("Ricardo Arjona", "Maná", "Romeo Santos", "Peso Pluma", "ROSALÍA", "Rauw Alejandro", "Rata Blanca", "Bunbury"):
            self.assertIn("l", kinds[name], name)
        self.assertEqual(kinds["Maná"], "lr")
        self.assertIn("Bad Bunny", [rows[n][0] for n in popular["latin"][:5]])
        self.assertGreaterEqual(sum("l" in rows[n][1] for n in popular["popular"][:14]), 2)

    def test_what_is_wrong_is_said(self):
        self.data["artists"][0][2] = [0, len(self.data["artists"])]
        self.data["artists"][1][0] = "A b2b B"
        self.data["popular"]["rock"] = []
        found = " / ".join(r.problems(self.data))
        for words in ("every place", "a billing", "under 20"):
            self.assertIn(words, found)
        self.assertNotEqual(r.problems([]), [])


if __name__ == "__main__":
    unittest.main()
