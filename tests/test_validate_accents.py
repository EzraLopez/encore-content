#!/usr/bin/env python3
"""Logic tests for the validator's festival colours. No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import validate_config as validate


def festival(fid, accent=None, second=None, site=None, logo=None):
    fest = {"id": fid}
    if accent is not None:
        fest["accentColor"] = accent
    if second is not None:
        fest["accentColor2"] = second
    if site:
        fest["websiteUrl"] = site
    if logo:
        fest["logoUrl"] = f"https://raw.githubusercontent.com/EzraLopez/encore-content/main/v2/logos/{logo}"
    return fest


def errors_for(festivals):
    validate.errors.clear()
    validate.validate_accents(festivals)
    found = list(validate.errors)
    validate.errors.clear()
    return found


class AccentColor2Tests(unittest.TestCase):
    def test_a_second_colour_beside_an_accent_passes(self):
        self.assertEqual(errors_for([festival("a", "#922BB3", "#3A267C")]), [])

    def test_a_second_colour_must_be_rrggbb(self):
        found = errors_for([festival("a", "#922BB3", "3A267C")])
        self.assertTrue(any("accentColor2" in e and "#RRGGBB" in e for e in found), found)

    def test_a_second_colour_needs_an_accent(self):
        found = errors_for([festival("a", second="#3A267C")])
        self.assertTrue(any("needs an accentColor" in e for e in found), found)

    def test_a_second_colour_may_repeat_another_festivals(self):
        self.assertEqual(errors_for([festival("a", "#922BB3", "#3A267C"), festival("b", "#1B8F8A", "#3A267C")]), [])
        self.assertEqual(errors_for([festival("a", "#922BB3", "#1B8F8A"), festival("b", "#1B8F8A", "#3A267C")]), [])

    def test_the_same_accent_on_two_events_is_still_refused(self):
        found = errors_for([festival("a", "#922BB3", site="https://a.com"), festival("b", "#922BB3", site="https://b.com")])
        self.assertEqual(len(found), 1, found)


if __name__ == "__main__":
    unittest.main()
