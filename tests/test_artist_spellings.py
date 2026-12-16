#!/usr/bin/env python3
"""Logic tests for one spelling per artist (tools/artist_spellings.py and the validator's check). No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import artist_spellings as spell  # noqa: E402
import validate_config as validate  # noqa: E402


def catalog(*festivals, artists=None):
    return {"festivals": list(festivals), "artists": artists or {}}


def fest(fid, names, end="2027-06-27", timed=False):
    out = {"id": fid, "endDate": end}
    if timed:
        out["days"] = [{"date": end, "stages": [{"name": "Main", "sets": [
            {"id": f"{fid}-{i}", "artist": n, "start": "20:00", "end": "21:00"} for i, n in enumerate(names)]}]}]
    else:
        out["lineup"] = [{"id": f"{fid}-{i}", "artist": n} for i, n in enumerate(names)]
    return out


class Key(unittest.TestCase):
    def test_the_apps_artist_follow_key(self):
        # encore-contract artist-identity's cases.
        self.assertEqual(spell.artist_key("Oskar Med K"), "oskarmedk")
        self.assertEqual(spell.artist_key("oskar med k"), "oskarmedk")
        self.assertEqual(spell.artist_key("Disclosure (DJ Set)"), "disclosure")
        self.assertEqual(spell.artist_key("HALŌ"), "halo")
        self.assertEqual(spell.artist_key("it’s murph"), "itsmurph")
        self.assertEqual(spell.artist_key("BUNT."), "bunt")


class Canonical(unittest.TestCase):
    def test_most_used_wins(self):
        self.assertEqual(spell.canonical({"oskar med k": 3, "Oskar Med K": 1}, set()), "oskar med k")

    def test_a_tie_goes_to_the_artists_map_key(self):
        self.assertEqual(spell.canonical({"KILIMANJARO": 1, "Kilimanjaro": 1}, {"Kilimanjaro"}), "Kilimanjaro")
        self.assertEqual(spell.canonical({"Kilimanjaro": 1, "KILIMANJARO": 1}, {"KILIMANJARO"}), "KILIMANJARO")

    def test_then_not_all_capitals_then_first_seen(self):
        self.assertEqual(spell.canonical({"RUSOWSKY": 2, "rusowsky": 2}, {"RUSOWSKY", "rusowsky"}), "rusowsky")
        self.assertEqual(spell.canonical({"Agents of Time": 1, "Agents Of Time": 1}, set()), "Agents of Time")


class Plan(unittest.TestCase):
    def test_respells_keeping_the_billings_extra(self):
        config = catalog(fest("a", ["oskar med k", "Fisher"], end="2026-01-01"),
                         fest("b", ["oskar med k"], end="2026-01-01"),
                         fest("c", ["Oskar Med K (DJ Set)"], end="2026-01-01"))
        changes, left = spell.plan(config, {}, "2026-12-16")
        self.assertEqual([(fid, new) for fid, _, new in changes], [("c", "oskar med k (DJ Set)")])
        self.assertEqual(dict(left), {})

    def test_a_held_upcoming_untimed_festival_waits(self):
        config = catalog(fest("past", ["oskar med k"], end="2026-01-01"), fest("past2", ["oskar med k"], end="2026-01-01"),
                         fest("ef", ["Oskar Med K"]))
        holds = {"ef": {"Oskar Med K"}}
        changes, left = spell.plan(config, holds, "2026-12-16")
        self.assertEqual(changes, [])
        self.assertEqual(dict(left), {"ef": {"Oskar Med K"}})
        # With set times (that publish notifies anyway), or once over, it is respelled.
        timed = catalog(fest("past", ["oskar med k"], end="2026-01-01"), fest("past2", ["oskar med k"], end="2026-01-01"),
                        fest("ef", ["Oskar Med K"], timed=True))
        self.assertEqual([new for _, _, new in spell.plan(timed, holds, "2026-12-16")[0]], ["oskar med k"])
        self.assertEqual(len(spell.plan(config, holds, "2027-07-01")[0]), 1)


class Validator(unittest.TestCase):
    def setUp(self):
        validate.errors.clear()

    def tearDown(self):
        validate.errors.clear()

    def test_a_new_lineup_with_another_spelling_fails(self):
        config = catalog(fest("portola", ["oskar med k"], end="2026-01-01"), fest("x", ["oskar med k"], end="2026-01-01"),
                         fest("ef", ["Oskar Med K"]))
        validate.validate_artist_spellings(config, holds={}, today="2026-12-16")
        self.assertEqual(len(validate.errors), 1)
        self.assertIn("'Oskar Med K' is spelled 'oskar med k'", validate.errors[0])

    def test_held_spellings_and_one_spelling_pass(self):
        config = catalog(fest("portola", ["oskar med k"], end="2026-01-01"), fest("x", ["oskar med k"], end="2026-01-01"),
                         fest("ef", ["Oskar Med K"]))
        validate.validate_artist_spellings(config, holds={"ef": {"Oskar Med K"}}, today="2026-12-16")
        validate.validate_artist_spellings(catalog(fest("a", ["Fisher", "FISHER (b2b)"][:1])), holds={}, today="2026-12-16")
        self.assertEqual(validate.errors, [])

    def test_different_artists_stay_apart(self):
        validate.validate_artist_spellings(catalog(fest("a", ["oskar", "Don Oskar", "oskar med k"])), holds={}, today="2026-12-16")
        self.assertEqual(validate.errors, [])


if __name__ == "__main__":
    unittest.main()
