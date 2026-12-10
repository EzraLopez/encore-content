# Winter DJ and après-ski sources

Added December 8, 2026 after Heavenly's verified account announced its
2026–27 DJ Cat headliners. Include these sources in the daily **Encore shows
→ catalog PR** review alongside the city venues. These are human-reviewed
discovery sources, not additional server scrapers.

| Area | Official source | What to check |
| --- | --- | --- |
| Lake Tahoe (region 22) | [Heavenly events](https://www.skiheavenly.com/explore-the-resort/experience-heavenly/events-calendar.aspx) | DJ Cat headliners, season-opening parties and après DJ sets. Follow each event's detail page. |
| Lake Tahoe (region 22) | [Palisades Tahoe KT Bass Bar](https://www.palisadestahoe.com/events-and-activities/activity-finder/kt-bass-bar) | Named DJs and dated après performances; also check the resort's linked events calendar. |
| Lake Tahoe (region 22) | [Diamond Peak](https://www.diamondpeak.com/events/) | Friday Fundays / Fun Fridays après DJ series at the Loft Bar. Verify individual dates and artists; a season announcement alone is not a show. |
| Vail, Colorado | [Discover Vail Après](https://discovervail.com/series/vail-apres/) | Electronic headliners and named DJ sets, including Dobson Arena; omit non-music holiday activities. |
| Whistler, British Columbia | [Tourism Whistler calendar](https://www.whistler.com/events/calendar/) | GLC après sets, SkiiTour Apraves and mountain electronic events. Follow organizer/ticket pages for confirmation. |

## Publishing rules

- Review the **whole announced winter season**, including dates beyond the
  external feeds' 60-day window. November/December belong to the first year
  and January–April to the second year of a season such as 2026–27.
- Publish a show only with a named act, confirmed calendar date and actual
  resort/town. Use official event or ticket links. Keep the artist's canonical
  name in `artists`; put “DJ Set” / “Club Set” in the title.
- Check the live catalog for duplicates. Keep unknown start times, age limits
  and mountain access requirements out of fields that imply confirmation.
  A lift pass or tram ticket may still be required for an advertised free set.
- Tahoe goes in `shows/lake-tahoe.json`, not San Francisco. Vail and Whistler
  are source coverage for future expansion: create/register their own regions
  before publishing there; do not put them under Denver or Vancouver.
- Old season pages are not current evidence. On December 8 the Heavenly
  `/dj-cat-schedule` page still said **Winter 2025–26**. Prefer dated event
  detail pages and the supplied official 2026–27 announcement.
- The five initial Heavenly rows use Ezra's supplied `@skiheavenly` poster
  for the season and dates. Elderbrook (December 19) and Vandelux (January 23)
  also have official detail pages; Bob Moses's management confirms March 5
  at Heavenly. Snakehips (March 20) and SkiiTour (April 3) use the supplied
  poster until individual event pages are published. Venue sublocations and
  unannounced times remain unspecified.

Validate with `python3 tools/validate_shows.py` before publishing. Catalog
content updates require no mobile release and no `v2/config.json` bump.
