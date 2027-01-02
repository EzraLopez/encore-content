"""The corrections in shows/*.json (Dec 24, 2026): python3 -m unittest tests.test_validate_corrections"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "validate_shows.py"
GOOD = {"id": 5, "date": "2026-12-31", "found": "https://example.com/official"}


def problems(*corrections, lineups=()):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "los-angeles.json"
        path.write_text(json.dumps({"region": 2, "updatedAt": "2026-12-24", "shows": [], "lineups": list(lineups), "corrections": list(corrections)}))
        out = subprocess.run([sys.executable, str(TOOL), str(path)], capture_output=True, text=True)
        return out.returncode, out.stderr


class Corrections(unittest.TestCase):
    def test_set_times(self):
        for slots in ([], [{"artists": ["A", "B"], "start": "23:30", "end": "01:00"}, {"artist": "C", "start": "01:00"}]):
            self.assertEqual(problems({**GOOD, "doorsTime": "21:00", "setTimes": slots}), (0, ""))
        for slots in (None, [None], [{"artist": "A", "start": "24:00"}], [{"artists": [], "start": "12:00"}]):
            self.assertEqual(problems({**GOOD, "setTimes": slots})[0], 1)

    def test_stages(self):
        main = {"name": "Main", "sets": [{"artist": "A", "label": "DJ set"}, {"artist": "B", "start": "22:00", "end": "23:15"}]}
        patio = {"name": "Patio", "presentedBy": "C", "sets": [{"artists": ["D", "E"], "label": "B2B"}]}
        self.assertEqual(problems({**GOOD, "event": "Night", "stages": [main, patio]}), (0, ""))
        for bad in ([], "Main", [None], [{"name": "Main", "sets": []}], [main, {**patio, "name": "main"}], [{**main, "room": "2"}], [{**patio, "presentedBy": ""}],
                    [{"name": "Main", "sets": [{"artist": "A", "end": "22:00"}]}], [{"name": "Main", "sets": [{"artist": "A", "start": "9 PM"}]}], [{"name": "Main", "sets": [None]}]):
            self.assertEqual(problems({**GOOD, "stages": bad})[0], 1, bad)
        for twice in ({"artists": ["A"]}, {"setTimes": []}):
            self.assertIn("comes from `stages`", problems({**GOOD, "stages": [main, patio], **twice})[1])

    def test_every_kind_passes(self):
        for says in ({"notHappening": "Cancelled"}, {"sameAs": 6}, {"festival": "groove-cruise-2027"}, {"startTime": "15:00", "venue": "EQ", "wasVenue": "The Merrow"}, {"artists": []}):
            self.assertEqual(problems({**GOOD, **says}), (0, ""), says)

    def test_what_the_server_would_drop_fails_here(self):
        for bad in ({}, {"notHappening": ""}, {"sameAs": 5}, {"sameAs": "6"}, {"startTime": "3 PM"}, {"sameAs": 6, "title": "X"}, {"reason": "x", "notHappening": "Cancelled"},
                    {"notHappening": "Cancelled", "found": "a friend"}, {"notHappening": "Cancelled", "date": "2026-02-30"}, {"notHappening": "Cancelled", "id": None}):
            self.assertEqual(problems({**GOOD, **bad})[0], 1, bad)

    def test_a_listing_is_corrected_once(self):
        self.assertIn("twice", problems({**GOOD, "title": "A", "wasTitle": "B"}, {**GOOD, "startTime": "20:00"})[1])


    def test_a_lineup_written_for_the_old_words_is_caught(self):
        glow = {**GOOD, "venue": "W Austin", "wasVenue": "W"}
        lineup = {"date": "2026-12-31", "venue": "W", "artists": ["Red Pig Flower", "Horse Opera"]}
        self.assertIn("written for `W`", problems(glow, lineups=[lineup])[1])
        for fine in ({**lineup, "venue": "W Austin"}, {**lineup, "date": "2027-01-01"}, {**lineup, "venue": "Kingdom"}):
            self.assertEqual(problems(glow, lineups=[fine]), (0, ""), fine)
        party = {**GOOD, "title": "New Name", "wasTitle": "Old Name"}
        self.assertIn("written for `Old name!`", problems(party, lineups=[{**lineup, "event": "Old name!"}])[1])
        self.assertEqual(problems(party, lineups=[{**lineup, "event": "New Name"}]), (0, ""))
        # The same words in other letters still match the lineup.
        self.assertEqual(problems({**glow, "venue": "W."}, lineups=[lineup]), (0, ""))

    def test_a_corrected_venue_or_title_says_what_it_was(self):
        self.assertIn("needs `wasVenue`", problems({**GOOD, "venue": "W Austin"})[1])
        self.assertIn("needs `wasTitle`", problems({**GOOD, "title": "A"})[1])
        self.assertIn("without a corrected", problems({**GOOD, "startTime": "20:00", "wasVenue": "W"})[1])


if __name__ == "__main__":
    unittest.main()
