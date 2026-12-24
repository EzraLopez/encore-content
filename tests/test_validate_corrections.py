"""The corrections in shows/*.json (Dec 24, 2026): python3 -m unittest tests.test_validate_corrections"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "validate_shows.py"
GOOD = {"id": 5, "date": "2026-12-31", "found": "https://example.com/official"}


def problems(*corrections):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "los-angeles.json"
        path.write_text(json.dumps({"region": 2, "updatedAt": "2026-12-24", "shows": [], "corrections": list(corrections)}))
        out = subprocess.run([sys.executable, str(TOOL), str(path)], capture_output=True, text=True)
        return out.returncode, out.stderr


class Corrections(unittest.TestCase):
    def test_the_three_kinds_pass(self):
        for says in ({"notHappening": "Cancelled"}, {"sameAs": 6}, {"startTime": "15:00", "venue": "EQ"}, {"artists": []}):
            self.assertEqual(problems({**GOOD, **says}), (0, ""), says)

    def test_what_the_server_would_drop_fails_here(self):
        for bad in ({}, {"notHappening": ""}, {"sameAs": 5}, {"sameAs": "6"}, {"startTime": "3 PM"}, {"sameAs": 6, "title": "X"}, {"reason": "x", "notHappening": "Cancelled"},
                    {"notHappening": "Cancelled", "found": "a friend"}, {"notHappening": "Cancelled", "date": "2026-02-30"}, {"notHappening": "Cancelled", "id": None}):
            self.assertEqual(problems({**GOOD, **bad})[0], 1, bad)

    def test_a_listing_is_corrected_once(self):
        self.assertIn("twice", problems({**GOOD, "title": "A"}, {**GOOD, "startTime": "20:00"})[1])


if __name__ == "__main__":
    unittest.main()
