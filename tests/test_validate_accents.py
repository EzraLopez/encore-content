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


class DuplicateRuleTests(unittest.TestCase):
    def test_editions_sharing_a_logo_file_share_a_colour(self):
        self.assertEqual(errors_for([
            festival("reading", "#3D3D3D", site="https://readingfestival.com", logo="officialrandl.jpg"),
            festival("leeds", "#3D3D3D", site="https://leedsfestival.com", logo="officialrandl.jpg"),
        ]), [])
        self.assertEqual(errors_for([
            festival("co", "#81433E", site="https://co.example", logo="decadencenye.jpg"),
            festival("az", "#81433E", site="https://az.example", logo="decadencenye.jpg"),
        ]), [])

    def test_two_neutral_greys_are_not_a_slip(self):
        self.assertEqual(errors_for([
            festival("lolla", "#3D3D3D", site="https://lolla.com", logo="lolla.jpg"),
            festival("burn", "#423F38", site="https://burningman.org", logo="burningman.jpg"),
        ]), [])

    def test_a_colour_beside_a_grey_is_still_judged(self):
        found = errors_for([
            festival("a", "#CDB498", site="https://a.com", logo="a.jpg"),
            festival("b", "#CDB298", site="https://b.com", logo="b.jpg"),
        ])
        self.assertEqual(len(found), 1, found)


if __name__ == "__main__":
    unittest.main()
