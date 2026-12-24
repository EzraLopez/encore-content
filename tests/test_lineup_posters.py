#!/usr/bin/env python3
"""Logic tests for the lineup posters: who gets one, who still needs one, what the validator refuses. No network."""

import contextlib
import datetime
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import lineup_posters as posters
import validate_config as validate
from test_validate_posters import jpeg

NAMES = [{"id": "a-x", "artist": "X"}]


class LineupPosterTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / "lineups").mkdir()
        (self.root / "lineups" / "fest-2027.jpg").write_bytes(jpeg(1600, 2000))
        self.good = dict(zip(posters.KEYS, (posters.BASE + "fest-2027.jpg", 1600, 2000)))

    def tearDown(self):
        self.dir.cleanup()

    def check(self, *festivals):
        validate.errors.clear()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            validate.validate_lineup_posters(list(festivals), self.root, datetime.date(2026, 12, 23))
        found = list(validate.errors)
        validate.errors.clear()
        return found, out.getvalue()

    def test_two_weekends_share_one_and_the_key_art_stays(self):
        festivals = [{"id": "w1", "posterUrl": "art"}, {"id": "w2"}, {"id": "other", **self.good}]
        manifest = {"fest-2027": {"width": 1600, "height": 2000, "festivals": ["w1", "w2"]}}
        self.assertEqual(posters.link(festivals, manifest, self.root / "lineups"), 3)
        self.assertEqual(festivals, [{"id": "w1", "posterUrl": "art", **self.good}, {"id": "w2", **self.good}, {"id": "other"}])
        self.assertEqual(posters.link(festivals, manifest, self.root / "lineups"), 0)

    def test_who_still_needs_one(self):
        festivals = [{"id": "over", "endDate": "2026-12-01", "lineup": NAMES}, {"id": "no-names", "endDate": "2027-05-01"},
                     {"id": "art", "endDate": "2027-05-01", "lineup": NAMES, "posterKind": "art"},
                     {"id": "key-art-with-names", "endDate": "2027-05-01", "lineup": NAMES, "posterKind": "lineup"},
                     {"id": "has", "endDate": "2027-05-01", "lineup": NAMES, **self.good},
                     {"id": "timed", "endDate": "2026-12-23", "days": [{"stages": [{"sets": [{"artist": "X"}]}]}]}]
        self.assertEqual(posters.missing(festivals, "2026-12-23"), ["art", "timed"])

    def test_the_validator_lists_them_and_never_fails(self):
        found, said = self.check({"id": "art", "endDate": "2027-05-01", "lineup": NAMES})
        self.assertEqual(found, [])
        self.assertIn("lineup but no lineup poster (1): art", said)

    def test_the_fields_go_together_and_match_the_file(self):
        fest = {"id": "a", "endDate": "2027-05-01", "lineup": NAMES}
        self.assertEqual(self.check({**fest, **self.good}), ([], ""))
        for wrong in ({"lineupPosterUrl": posters.BASE + "gone.jpg"}, {"lineupPosterUrl": "http://x/fest-2027.jpg"},
                      {"lineupPosterUrl": None}, {"lineupPosterWidth": None}, {"lineupPosterHeight": 1999}):
            self.assertEqual(len(self.check({**fest, **self.good, **wrong})[0]), 1, wrong)


if __name__ == "__main__":
    unittest.main()
