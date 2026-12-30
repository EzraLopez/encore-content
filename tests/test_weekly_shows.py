import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from tools import monitor, weekly_shows as w

TODAY = date(2027, 1, 4)
OLD = {'title': 'Over', 'date': '2027-01-03'}
NEXT = {'title': 'Next', 'date': '2027-02-01'}


class WeeklyTests(unittest.TestCase):
    def test_only_new_rows(self):
        before = {'region': 1, 'shows': [OLD, NEXT], 'corrections': [1]}
        self.assertFalse(w.only_additions(before, {**before, 'shows': [NEXT, {'title': 'New', 'date': '2027-03-01'}]}, TODAY))
        self.assertTrue(w.only_additions(before, {**before, 'shows': [OLD]}, TODAY))
        self.assertTrue(w.only_additions(before, {**before, 'shows': [OLD, {**NEXT, 'date': '2027-02-02'}]}, TODAY))
        self.assertTrue(w.only_additions(before, {**before, 'corrections': []}, TODAY))

    def test_changed_files_are_read_whole(self):
        listing = json.dumps({'shows': [NEXT]})
        answers = {'status': ' M shows/austin.json', 'ls-files': 'shows/austin.json', 'show': listing}
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(w.subprocess, 'check_output', side_effect=lambda cmd, **_: answers[cmd[1]] + '\n'), \
             patch.object(w.subprocess, 'run') as run:
            run.return_value.returncode = 0
            (Path(folder) / 'shows').mkdir()
            (Path(folder) / 'shows/austin.json').write_text(listing)
            self.assertEqual(w.check(Path(folder), TODAY), ['shows/austin.json'])

    def test_every_city_is_in_one_group(self):
        self.assertEqual([c for g in w.groups(list(range(13))) for c in g], list(range(13)))

    def test_open_pull_request_waits(self):
        prs = json.dumps([{'number': 9, 'headRefName': 'shows/weekly-2026-12-28'}])
        with patch.object(w.subprocess, 'check_output', return_value=prs):
            self.assertEqual(w.search(TODAY, '/nowhere'), 'waiting for #9')

    def test_weekly_and_retried_after_a_failure(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(monitor, 'STORE', Path(folder)), \
             patch.object(w, 'search') as search:
            search.side_effect = RuntimeError
            self.assertTrue(monitor.weekly(TODAY))
            search.side_effect = None
            search.return_value = 'waiting for #9'
            self.assertFalse(monitor.weekly(TODAY))
            search.return_value = 'https://example.com/pull/10'
            self.assertFalse(monitor.weekly(TODAY))
            self.assertFalse(monitor.weekly(date(2027, 1, 10)))
            self.assertEqual(search.call_count, 3)
            monitor.weekly(date(2027, 1, 11))
            self.assertEqual(search.call_count, 4)

    def test_app_requests_count(self):
        self.assertTrue(monitor.is_request(['research', 'show']))
        self.assertTrue(monitor.is_request(['set-times', 'run-lineups']))
        self.assertFalse(monitor.is_request(['heartbeat']))
