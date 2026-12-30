import unittest
from datetime import date, datetime, timezone
from tools.catalog_health import coverage, gaps, overdue


class Health(unittest.TestCase):
    def test_saved_and_manual_rows_cannot_mask_outage(self):
        feed = dict(fetchedAt=100000000, shows=[
            dict(source='RA'), dict(source='Encore'), dict(source='19hz', readAt=1)])
        report = coverage(feed, 100000000)
        self.assertEqual(report['live'], {'RA': 1})
        self.assertEqual(report['carried'], {'19hz': 1})
        self.assertTrue(report['alerts'])

    def test_old_feed_with_two_sources_still_alerts(self):
        feed = dict(fetchedAt=1, shows=[dict(source='RA'), dict(source='Songkick')])
        self.assertIn('old response', coverage(feed, 100000000)['alerts'])

    def test_scheduled_sets_count_as_lineup(self):
        f = dict(startDate='2026-12-25', endDate='2026-12-27',
                 days=[dict(stages=[dict(sets=[{}])])])
        self.assertEqual(gaps(f, date(2026, 12, 26)), ['map'])
        self.assertFalse(gaps(f, date(2026, 12, 28)))

    def test_later_partial_report_overrides_success(self):
        comments = [dict(created_at='2026-12-26T10:00:00Z', body='shows ok — sweep INCOMPLETE'),
                    dict(created_at='2026-12-26T09:00:00Z', body='shows ok\nrequests ok'),
                    dict(created_at='2026-12-24T09:00:00Z', body='lineups ok')]
        due = dict(overdue(comments, datetime(2026, 12, 26, 12, tzinfo=timezone.utc)))
        self.assertIn('incomplete', due['shows'])
        self.assertNotIn('requests', due)
        self.assertIn('lineups', due)
