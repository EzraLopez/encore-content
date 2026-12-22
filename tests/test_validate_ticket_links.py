#!/usr/bin/env python3
"""Logic tests for the validator's festival ticket links. No network."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import validate_config as validate


class TicketLinkTests(unittest.TestCase):
    def found(self, today="2026-12-22", **fields):
        validate.errors.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            validate.validate_ticket_links([{"id": "a", "websiteUrl": "https://www.fest.com", "startDate": "2027-05-01", "endDate": "2027-05-03", **fields}], today)
        out = (list(validate.errors), printed.getvalue().splitlines())
        validate.errors.clear()
        return out

    def test_none_and_a_page_of_its_own_pass(self):
        for fields in ({}, {"ticketUrl": "https://www.fest.com/tickets"}, {"ticketUrl": "https://fest.frontgatetickets.com/"}):
            self.assertEqual(self.found(**fields), ([], []), fields)

    def test_only_https(self):
        for bad in ("http://fest.com/tickets", "fest.com/tickets", "", None, 3):
            self.assertEqual(len(self.found(ticketUrl=bad)[0]), 1, bad)

    def test_not_the_website_again(self):
        for same in ("https://www.fest.com", "https://fest.com/", "https://fest.com/#tickets"):
            self.assertTrue(any("websiteUrl again" in e for e in self.found(ticketUrl=same)[0]), same)

    def test_no_tracking_or_affiliate(self):
        for tracked in ("https://t.com/e?utm_source=x", "https://t.com/e?id=1&afflky=Fest", "https://t.com/e?tc=website"):
            self.assertTrue(any("affiliate" in e for e in self.found(ticketUrl=tracked)[0]), tracked)

    def test_over_warns_for_a_week_then_fails(self):
        link = "https://fest.com/tickets"
        self.assertEqual(self.found("2027-05-03", ticketUrl=link), ([], []))
        self.assertEqual([len(x) for x in self.found("2027-05-04", ticketUrl=link)], [0, 1])
        self.assertEqual([len(x) for x in self.found("2027-05-11", ticketUrl=link)], [1, 0])


if __name__ == "__main__":
    unittest.main()
