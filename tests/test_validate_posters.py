#!/usr/bin/env python3
"""Logic tests for the validator's festival posters. No network."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import validate_config as validate

BASE = validate.POSTER_BASE


def jpeg(width, height):
    """The smallest bytes jpeg_size reads: SOI, a baseline frame header, EOI."""
    frame = b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + b"\x00" * 9
    return b"\xff\xd8" + b"\xff\xc0" + (len(frame) + 2).to_bytes(2, "big") + frame + b"\xff\xd9"


class PosterTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.posters = Path(self.dir.name)
        (self.posters / "fest.jpg").write_bytes(jpeg(1600, 2000))

    def tearDown(self):
        self.dir.cleanup()

    def errors_for(self, **fields):
        validate.errors.clear()
        validate.validate_posters([{"id": "a", **fields}], self.posters)
        found = list(validate.errors)
        validate.errors.clear()
        return found

    def test_no_poster_passes(self):
        self.assertEqual(self.errors_for(), [])

    def test_a_stored_poster_with_its_size_passes(self):
        self.assertEqual(self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=1600, posterHeight=2000, posterKind="art"), [])

    def test_the_url_must_be_https(self):
        found = self.errors_for(posterUrl="http://example.com/fest.jpg", posterWidth=1600, posterHeight=2000, posterKind="art")
        self.assertTrue(any("https" in e for e in found), found)

    def test_the_file_must_be_stored(self):
        found = self.errors_for(posterUrl=BASE + "missing.jpg", posterWidth=1600, posterHeight=2000, posterKind="art")
        self.assertTrue(any("v2/posters" in e for e in found), found)

    def test_the_size_must_be_positive_ints(self):
        for width in (0, -5, "1600", 1600.0, True, None):
            found = self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=width, posterHeight=2000, posterKind="art")
            self.assertTrue(any("positive integers" in e for e in found), (width, found))

    def test_a_size_without_a_url_fails(self):
        found = self.errors_for(posterWidth=1600, posterHeight=2000)
        self.assertTrue(any("need a posterUrl" in e for e in found), found)

    def test_a_lineup_flier_passes(self):
        self.assertEqual(self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=1600, posterHeight=2000,
                                         posterKind="lineup"), [])

    def test_the_kind_is_required_beside_a_poster(self):
        found = self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=1600, posterHeight=2000)
        self.assertTrue(any("posterKind" in e for e in found), found)

    def test_the_kind_must_be_lineup_or_art(self):
        for kind in ("Lineup", "photo", "", 1, None):
            found = self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=1600, posterHeight=2000, posterKind=kind)
            self.assertTrue(any("posterKind must be one of" in e for e in found), (kind, found))

    def test_a_kind_without_a_url_fails(self):
        found = self.errors_for(posterKind="lineup")
        self.assertTrue(any("need a posterUrl" in e for e in found), found)

    def test_the_size_must_match_the_file(self):
        found = self.errors_for(posterUrl=BASE + "fest.jpg", posterWidth=2000, posterHeight=1600, posterKind="art")
        self.assertTrue(any("is 1600x2000" in e for e in found), found)


if __name__ == "__main__":
    unittest.main()
