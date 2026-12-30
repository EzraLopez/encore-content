import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from tools import monitor as m


class MonitorTests(unittest.TestCase):
    def test_only_changed_or_due(self):
        now = date(2026,12,26)
        signals = {'daily': ('gap',1), 'weekly': ('gap',7), 'once': ('id',0)}
        old = dict(m.due(signals, {}, now))
        self.assertFalse(dict(m.due(signals, old, now)))
        self.assertEqual(list(dict(m.due(signals, old, date(2026,12,27)))), ['daily'])
        self.assertEqual(set(dict(m.due(signals, old, date(2027,1,2)))), {'daily','weekly'})
        self.assertIn('once', dict(m.due({'once': ('updated',0)}, old, now)))

    def test_feedback(self):
        rows = [dict(docId='abc', message='private'),dict(docId='def',reportId='known')]
        self.assertFalse(dict(m.feedback(rows, 'abc known')))
        self.assertNotIn('private', str(dict(m.feedback(rows,''))))

    def test_retry_then_quiet_then_recovery(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(m,'STORE',Path(folder)), \
             patch.object(m,'collect') as collect, patch.object(m.weekly_shows,'codex') as review, \
             (Path(folder)/'lock').open('a') as lock:
            collect.return_value = ({'failure/feed': ('error',0)}, ['feed'])
            review.side_effect = RuntimeError
            with self.assertRaises(RuntimeError):
                m.scan(lock, True)
            self.assertFalse((Path(folder)/'state.json').exists())
            self.assertIn('failed', json.loads((Path(folder)/'status.json').read_text())['triage'])
            def success(options, *_):
                Path(options[-1]).write_text('review')
            review.side_effect = success
            self.assertTrue(m.scan(lock, True))
            self.assertTrue(m.scan(lock, True))
            self.assertEqual(review.call_count, 2)
            collect.return_value = ({}, [])
            self.assertFalse(m.scan(lock, True))
            self.assertEqual(json.loads((Path(folder)/'state.json').read_text()), {})
