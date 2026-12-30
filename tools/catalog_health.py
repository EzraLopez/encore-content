"""Read-only catalog review. Python 3.9+, no model, keys or third-party packages."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
API = 'https://us-central1-encore-ca65a.cloudfunctions.net/cityShows?'
HOUR = 3600000


def coverage(feed, now):
    live, carried = Counter(), Counter()
    manual = 0
    alerts = []
    age = (now - feed['fetchedAt']) / HOUR
    if age > 12:
        alerts.append('old response')
    for row in feed['shows']:
        source = row.get('source')
        if row.get('readAt') is not None:
            carried[source or 'unknown'] += 1
        elif source == 'Encore':
            manual += 1
        elif source:
            live[source] += 1
    if len(live) < 2:
        alerts.append('limited source diversity')
    if sum(carried.values()) > len(feed['shows']) / 4:
        alerts.append('over 25% carried')
    return dict(total=len(feed['shows']), hours=round(age, 1), live=live,
                manual=manual, carried=carried, alerts=alerts)


def gaps(f, today):
    days = (date.fromisoformat(f['startDate']) - today).days
    if date.fromisoformat(f['endDate']) < today or days > 30:
        return []
    timed = any(stage.get('sets') for day in f['days'] for stage in day['stages'])
    review = []
    if not timed and not f.get('lineup'):
        review.append('lineup')
    if days <= 7 and not timed:
        review.append('set times')
    if days <= 7 and not (f.get('mapImageUrl') or f.get('mapImageUrls')):
        review.append('map')
    return review


def read(query):
    with urlopen(API + query, timeout=90) as response:
        return json.load(response)


def check(city):
    try:
        feed = read('locationId=' + str(city['id']))
        if feed['locationId'] != city['id']:
            raise ValueError('wrong region')
        return coverage(feed, time.time() * 1000)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return dict(alerts=[str(error)])


ROUTINES = ('past-lineups', 'lineups', 'requests', 'feedback', 'shows')


def overdue(comments, now):
    latest = {}
    for comment in comments:
        stamp = datetime.fromisoformat(comment['created_at'].replace('Z', '+00:00'))
        for line in comment['body'].splitlines():
            match = re.match(r'^[\s>*`_-]*([a-z-]+)[`*_]*\s+(ok|failed)\b', line, re.I)
            if not match:
                continue
            slug, status = (x.lower() for x in match.groups())
            if slug in latest and stamp < latest[slug][0]:
                continue
            if re.search(r'\bincomplete\b', line, re.I):
                status = 'incomplete'
            latest[slug] = (stamp, status)
    for slug in ROUTINES:
        if slug not in latest:
            yield slug, 'no check-in'
            continue
        stamp, status = latest[slug]
        age = (now - stamp).total_seconds() / 3600
        if status != 'ok' or age > 36:
            yield slug, f'{status}, {age:.0f} hours ago'


def github_review():
    repo = 'EzraLopez/encore-content'
    def gh(*args):
        return json.loads(subprocess.check_output(['gh', *args], cwd=ROOT, text=True))
    pages = gh('api', f'repos/{repo}/issues/60/comments?per_page=100', '--paginate', '--slurp')
    for slug, reason in overdue((c for page in pages for c in page), datetime.now(timezone.utc)):
        if slug == 'feedback':
            print('Review routine', slug, reason)
    for pr in gh('pr', 'list', '-R', repo, '--limit', '100', '--json', 'number,mergeable'):
        if pr['mergeable'] != 'MERGEABLE':
            print('Check PR', pr['number'], pr['mergeable'])
    for issue in gh('issue', 'list', '-R', repo, '--limit', '100', '--json', 'number,labels'):
        if any(tag['name'].startswith('run-') for tag in issue['labels']):
            print('Pending request', issue['number'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--github', action='store_true', help='Also check routine reports and pending work via gh')
    args = parser.parse_args()
    if args.github:
        github_review()
    catalog = json.loads((ROOT / 'v2/config.json').read_text())
    print('Catalog', catalog['meta']['version'], catalog['meta']['publishedAt'])
    for f in sorted(catalog['festivals'], key=lambda item: item['startDate']):
        missing = gaps(f, datetime.now(ZoneInfo(f['timezone'])).date())
        if missing:
            print('Review', f['id'], ', '.join(missing))
    for file in sorted((ROOT / 'v2').glob('*.json')):
        stamp = subprocess.check_output(['git', 'log', '-1', '--format=%at', '--', str(file)],
                                        cwd=ROOT, text=True).strip()
        if stamp:
            print(file.name, 'last change', datetime.fromtimestamp(int(stamp), timezone.utc).date())
    cities = read('locations=1')['locations']
    failed = not cities
    with ThreadPoolExecutor(max_workers=3) as pool:
        for city, report in zip(cities, pool.map(check, cities)):
            print(city['city'], json.dumps(report, ensure_ascii=False), flush=True)
            failed |= 'total' not in report or not report.get('total')
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
