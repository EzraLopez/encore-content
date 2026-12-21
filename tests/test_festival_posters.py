#!/usr/bin/env python3
"""Logic tests for which festivals get their account's poster. No network."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import festival_posters as posters


def festival(start, account="fest"):
    return {"id": f"fest-{start[:4]}", "startDate": start, "instagramUrl": f"https://instagram.com/{account}"}


class PosterFieldsTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.posters = Path(self.dir.name)
        (self.posters / "fest.jpg").write_bytes(b"jpeg")

    def tearDown(self):
        self.dir.cleanup()

    def fields(self, fest, entry):
        return posters.poster_fields(fest, {"posters": {"fest": entry}, "rejected": {}}, self.posters)

    def test_an_undated_poster_goes_on_every_edition(self):
        entry = {"source": "x", "width": 1200, "height": 630}
        for start in ("2026-05-01", "2027-05-01"):
            self.assertEqual(self.fields(festival(start), entry),
                             {"posterUrl": posters.BASE + "fest.jpg", "posterWidth": 1200, "posterHeight": 630})

    def test_a_dated_poster_goes_only_on_its_year(self):
        entry = {"source": "x", "width": 1200, "height": 630, "year": 2027}
        self.assertEqual(self.fields(festival("2027-05-01"), entry)["posterUrl"], posters.BASE + "fest.jpg")
        self.assertEqual(self.fields(festival("2026-05-01"), entry), {})
        self.assertEqual(self.fields(festival("2028-05-01"), entry), {})

    def test_no_stored_file_or_account_means_no_poster(self):
        entry = {"source": "x", "width": 1200, "height": 630}
        self.assertEqual(self.fields(festival("2027-05-01", account="other"), entry), {})
        self.assertEqual(self.fields({"id": "a", "startDate": "2027-05-01"}, entry), {})
        (self.posters / "fest.jpg").unlink()
        self.assertEqual(self.fields(festival("2027-05-01"), entry), {})


if __name__ == "__main__":
    unittest.main()
