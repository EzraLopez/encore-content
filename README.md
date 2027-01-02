# Encore Content

**Catalog agents** — Read [the ownership instructions](AGENTS.md) first.
Ezra and Claude own the catalog. Other recurring catalog
jobs should exit before checking sources or writing changes.

Remote content for the Encore festival app. This repo is the publishing
side of Encore's remote-configuration system: the apps fetch the config on
launch, cache the last good payload on-device, and fall back to their
bundled copy when a fetch fails or returns something malformed — a bad
payload never clobbers good data. **Content changes need no app release.**

Two config versions live side by side:

- **`v2/config.json`** — the current config (festivals + standalone shows,
  wrapped in a versioned envelope). Current app builds read this.
- **`v1/festivals.json`** — the original festivals-only format. It stays
  live and unchanged for older app builds that pin v1. Do not edit `v1/`
  when publishing anymore; publish to v2 (and leave v1 as-is).

## Festival logos

A festival may carry `logoUrl`: its Instagram profile picture, stored once
per account as a 256 px JPEG in `v2/logos/<username>.jpg` (Dec 5, 2026;
Ezra chose "Logo replaces date": the apps' festival cards lead with it the
way a show's card leads with the artist's face; no logo, the date badge
stays). `tools/festival_logos.py` fills it from Meta's official Business
Discovery API with the Instagram watcher's token; run it after adding a
festival (`--refresh` fetches every logo again). Never scrape Instagram.
The cloud routines that add festivals have no Meta token: they run
`tools/festival_logos.py --offline`, which links a festival to the logo
already stored for its account (every edition of a series shares one), and
name any account still without a logo in their pull request; run the tool
on the Mac for those after merging. The validator enforces it: a festival whose
account has a stored logo but no `logoUrl` fails (the offline run fixes it),
and an account with no stored logo yet prints a warning.

Search fills a whole square with the logo since Dec 22, 2026, so a file is
square, with its own background to the edges and nothing important in the
corners. Six accounts whose picture is a photo, a flier or a circle on white
have one made by hand from the festival's own site (`BY_HAND` in the tool;
`--refresh` leaves them). Stagecoach and Summer Sonic keep their account's
picture: Stagecoach's site has only 96 px files, and Summer Sonic's own logo
says 2026 until the next one is out.

## Ticket links

A festival may carry `ticketUrl` (Dec 22, 2026; Ezra wants the website and the
tickets as separate links): its official ticket page, when that is a different
page from `websiteUrl`. Apps from iOS 507 on read it; older ones ignore it.

- Take it from the festival's own site only: its own tickets or passes page
  when it has one, else the seller its Buy button opens. Never a reseller, a
  search result or an affiliate link; drop `utm_` and similar parameters.
- It must be for this edition and on sale: the page names the year or dates.
  Sold out, not on sale yet, or unsure: leave it out.
- Respect robots.txt, and stop at a bot check or a 403: no link, and say so
  in the pull request.
- The lineups routine: when you add a festival or read one's site for its
  lineup, look for this too. Every run, remove it from festivals that are
  over: the validator prints a warning for each, and never fails on one.

A change to it alone notifies nobody.

## Festival posters

A festival may carry `posterUrl`, `posterWidth` and `posterHeight` (Dec 19,
2026; Ezra: "I would actually prefer if we use festivals logos or posters
everywhere"): its own key art or poster, stored once per Instagram account
like the logos, as `v2/posters/<username>.jpg` (JPEG, sRGB, 1200-2000 px on
the long side, under about 600 KB; never HEIC or WebP), with its size in
pixels. `tools/festival_posters.py` finds it on the festival's website
(og:image, twitter:image, hero pictures) or in the account's own Instagram
posts through the official API, skips small, banner-shaped and plain-logo
pictures, never works around a bot check, and records each source in
`v2/posters/sources.json`. Look at what it picked: a picture that isn't the
festival's key art (a promo, a photo, an artist portrait, someone else's
brand) is turned down with `--reject <username> <url>` and the account run
again with `--refresh --only <username>`; turned-down pictures stay listed so
no run picks them again. Most website posters are 1200x630 share cards, so
expect landscape. A poster that shows one edition's dates or year gets
`"year": <that year>` in its `sources.json` entry, set by hand after looking
at it, and only festivals starting that year carry it; the account's other
editions keep the logo (Dec 20, 2026: every 2026 edition was showing its
account's 2027 poster). An undated poster has no year and goes on every
edition. A festival in another city with its own account gets its own
`instagramUrl`, never its sister event's (Decadence Arizona had Colorado's
poster and logo). The validator checks the three fields go together, the file
exists, and the size matches the file.

Every poster also says what it shows, as `posterKind` (Dec 21, 2026; Ezra on
Coachella's landscape key art: "the flier doesn't look right. It doesn't have
the lineup"): `"lineup"` when artist names are on it (a lineup flier, even a
first wave or an A-Z teaser) and `"art"` when it is key art, a share card or a
photo with no lineup (a single-artist announcement counts as art). The apps
open the poster as the flier from the festival's logo only when it is
`"lineup"`. Set it by hand after looking at the picture, as `"kind"` in the
account's `sources.json` entry, like `"year"`; `tools/festival_posters.py`
copies it to every festival that gets the poster. An entry with no kind yet (a
picture just fetched) is written as `"art"` and the run names the account so
somebody looks. The validator requires `posterKind` beside `posterUrl` and
allows only those two values.

### Lineup posters

A festival's lineup poster, the flier with the names on it, has its own
fields: `lineupPosterUrl`, `lineupPosterWidth` and `lineupPosterHeight` (Dec
23, 2026; Ezra on Coachella 2027's Lineup: "I thought we had the poster for
this?"). `posterUrl` stays the key art the apps crop to fill cards; a lineup
poster there would be cut through its names. The apps open the lineup poster
whole from the festival's flier button, and without one still open a
`posterUrl` whose `posterKind` is `"lineup"`. Older builds ignore the fields.

It belongs to one edition, not to an account: `v2/posters/lineups/<name>.jpg`
(two weekends may share one), added with
`tools/lineup_posters.py --add <name> <url> --for <festival id>[,<id>]`, which
records the source in `v2/posters/lineups/sources.json`. Only the festival's
own poster, from its site or its accounts, or a press copy that is plainly that
poster. Look at it first: the names can be read, and the year and the weekend
are this edition's. A single artist's announcement is not a lineup.

- The lineups routine: whenever you add or extend a lineup, look for its
  poster in the same run and add it the same way. A new wave usually comes with
  a new poster: replace the old one. None out yet: leave it, and say so in the
  pull request. Without `sips` (a cloud run) put the poster's address in the
  pull request instead, so it is added on the Mac.
- The validator lists every upcoming festival with a lineup and no lineup
  poster ("lineup but no lineup poster"), and never fails on one;
  `tools/lineup_posters.py --missing` prints the same list.

A change to it alone notifies nobody.

### Taglines

Every festival carries a `tagline` (Dec 21, 2026; Ezra: "This fest is also
missing the nice short description"): one line of at most 60 characters, no
emoji, true to that festival. Its genre, its setting, its history, its own
well-known slogan, or the headliners once they are announced ("25th
anniversary — Weekend One: Charli XCX, Skrillex, Turnstile"). Never invent a
claim, a year or a number; when unsure, write a plain line ("Three days of
house and techno on the Barcelona waterfront"). Weekend editions share a base
line and may add "— Weekend One" and so on. A few older taglines run past 60
characters; new ones keep to it.

## v2 publishing workflow

Every publish follows the same steps:

1. Edit `v2/config.json` — add or change a festival, a lineup, set times,
   a map, or a show (formats below).
2. **Bump `meta.version` by exactly 1** and set `meta.publishedAt` to the
   current UTC time (ISO 8601, e.g. `2026-11-09T03:04:58Z`). The apps use
   `meta.version` as the change trigger for update notifications, so a
   content edit without a version bump will be picked up silently at best.
3. Run the validator — it must pass before you push:

   ```sh
   python3 tools/validate_config.py
   ```

4. Commit and push. Changes go live within minutes
   (raw.githubusercontent.com caches briefly). Apps pick the new config up
   on their next fetch — on launch, on pull-to-refresh, or on a background
   refresh — with no app update.

### Announced lineups (names before set times)

Most festivals announce artists weeks or months before set times. Put
them in the festival's optional `lineup` array; leave `days` empty
until times are published:

```json
"lineup": [
  { "id": "dreamstate-socal-2026-armin-van-buuren", "artist": "Armin van Buuren",
    "day": "2026-11-20", "stage": "Dream" },
  { "id": "dreamstate-socal-2026-alpha-9", "artist": "Alpha 9" }
]
```

- `day` (YYYY-MM-DD, within the festival) and `stage` are optional:
  include them only when the festival has said them.
- **Ids are permanent.** Use `<festival-id>-<artist-slug>`. When set times
  come out, move each artist into `days` as a set **with the same id**
  and remove it from `lineup`; a favourite made from the lineup then
  becomes a timed favourite, with a reminder, on the next refresh. (The
  apps also match by artist name if an id changes, but don't rely on it.)
- An artist playing twice gets `-2` on the second set's id.
- Apps since iOS build 61 / Android 49 show the lineup on About, let
  people favourite it, and notify followers "Lineup announced", then
  "Set times are out". Older builds ignore the field.

### v2 envelope

```json
{
  "meta": { "version": 3, "publishedAt": "2026-11-09T03:04:58Z" },
  "festivals": [ /* festival objects, same shape as v1 */ ],
  "shows": [ /* standalone show objects */ ]
}
```

### Adding a festival (v2)

Append an object to the `festivals` array in `v2/config.json`:

```json
{
  "id": "my-fest-2027",
  "name": "My Fest",
  "tagline": "One line description",
  "location": "City, State",
  "venue": "Venue Name",
  "websiteUrl": "https://example.com",
  "instagramUrl": "https://instagram.com/myfest",
  "accentColor": "#FE005E",
  "startDate": "2027-06-04",
  "endDate": "2027-06-06",
  "timezone": "America/Chicago",
  "mapImageUrl": "https://raw.githubusercontent.com/EzraLopez/encore-content/main/v1/maps/my-fest.png",
  "days": [
    {
      "date": "2027-06-04",
      "stages": [
        {
          "name": "Main Stage",
          "sets": [
            { "id": "mf-2027-06-04-main-1", "artist": "Some Artist", "start": "20:00", "end": "21:30" }
          ]
        }
      ]
    }
  ]
}
```

Notes:

- `id` must be unique and stable — favorites and RSVPs are keyed off it.
  Set ids must be unique too, for the same reason.
- `timezone` is required (IANA name, e.g. `America/Chicago`): reminders,
  the Now tab, and schedule times are computed in the festival's timezone.
- `days` may be `[]` for a TBA lineup; the app hides the lineup UI. When a
  lineup later lands (days go from `[]` to non-empty), followers get an
  update notification.
- `mapImageUrl` may be omitted or `null`; the app shows its placeholder map.
- `mapImageUrls` lists several maps in order (grounds, a stage, the
  afterparty, parking…), and `mapNames` names each one, same order and
  same count: `"mapNames": ["Festival grounds", "Parking & rideshare"]`.
  The Maps tab has a dropdown with those names (from iOS 203 / Android
  162; older builds say "Map 2 of 6"). Keep `mapImageUrl` as the first map
  for the oldest builds.
- `requestedAs` (optional) lists the names people asked for this festival
  by in the apps ("Request a festival"), when they differ from its own
  name: `"requestedAs": ["fs fest"]`. A phone that asked for one of them
  is notified, on that phone only, when the festival appears here. The
  festival's own name already answers a request for it (the year and
  anything after a dash are ignored), so this is only for other spellings.
- `accentColor` is the festival's own color as `#RRGGBB`: its cards, its
  glow, its Home countdown card. The apps darken or lighten it where text
  sits on it, so it is the brand color as it is, not a "readable" version of
  it. The brand color wins even when another festival's is similar (Nov 15,
  2026): two festivals may both be blue. The validator refuses only the same
  color on two different events (a copy-paste slip); two weekends of one
  event, read off the `websiteUrl` host, share theirs.
  Since Dec 7, 2026 the colors come from the festival's logo
  (`v2/logos`, see "Festival logos") by `tools/festival_colors.swift`
  (Ezra, of Tahoe Live's neon magenta and cyan beside its green card: "now
  that we fetch festival logos and poster we should be able to more
  accurately color them"). Without an `accentColor` the apps hash the id
  into a hue, which is how Tahoe Live came out green, so every festival with
  a logo should have one. The tool's rule is at its top: the logo's most
  telling color, saturation held at 0.35–0.9 and lightness at 0.25–0.7 (away
  from near-white and near-black only, never darkened for text); a black and
  white logo gets a deep neutral, never a hue it doesn't have. **A
  hand-picked `accentColor` still wins**: the tool keeps it and only finds
  `accentColor2`. Weekends and editions sharing a host or a logo file share
  their colors.
- `accentColor2` (optional, `#RRGGBB`, only beside an `accentColor`) is the
  logo's second brand color: of its telling colors at least 25° of hue away
  from the accent, the one furthest from it (Ezra chose "most different
  hue", Dec 7, 2026, so Tahoe Live is magenta and cyan); else the accent
  shaded darker. No computed accent breaks the duplicate rule: a festival
  whose logo color would land on an earlier one takes its logo's next color,
  else the neutral (Open'er, beside Hellfest's stone). The apps draw a festival card from the
  accent to it, each deepened where white text sits. It is not held to the
  duplicate rule: a second color may repeat another festival's.

  ```sh
  swift tools/festival_colors.swift > /tmp/festival-colours.json   # or: python3 tools/festival_colors.py
  python3 tools/apply_festival_colors.py /tmp/festival-colours.json
  python3 tools/validate_config.py
  ```

  Changing only a color notifies nobody. Builds before iOS 34 / Android 26
  ignore `accentColor`; builds that don't know `accentColor2` ignore it and
  shade the accent as before.
- Dates are `YYYY-MM-DD`, set times are 24h `HH:MM`. An overnight set ends
  after midnight (`"start": "23:30", "end": "01:00"`); `start` may not
  equal `end`.

### Adding a standalone show (v2)

Append an object to the `shows` array in `v2/config.json`. Remote shows
are editorial content shown to every install (they appear in Home, Search,
and Now like festivals); they are separate from shows a user adds for
themselves in the app.

```json
{
  "id": "svdden-death-brooklyn-2026",
  "artist": "SVDDEN DEATH",
  "support": ["Support Act"],
  "venue": "The Brooklyn Monarch",
  "city": "New York, NY",
  "start": "2026-11-28T23:00:00",
  "timezone": "America/New_York"
}
```

`id`, `artist`, `venue`, `city`, `start` (ISO local datetime in the show's
timezone), and `timezone` are required; `support` is optional.

### An afterparty (a second part of the night)

A festival night that continues somewhere else under the same name (an
official afterparty, often a separate ticket) goes beside the day's
`stages`, not inside them:

```json
{ "date": "2026-11-20",
  "stages": [ /* the festival's own stages */ ],
  "afterparty": {
    "name": "Official Afterparty",
    "note": "Separate ticket · aboard the Queen Mary",
    "stages": [ { "name": "Grand", "sets": [ /* ... */ ] } ]
  } }
```

- It belongs to the day whose night it follows: Friday's afterparty, on
  Saturday from midnight to 6 AM, is in Friday's day with times
  `00:00` to `06:00`.
- Apps from iOS build 153 / Android 119 show a Festival / Afterparty
  switch on that day's Schedule and My Sets; hearts, reminders and
  clashes work across both. Older builds ignore the field, which is why
  it is not just more stages: they would draw one grid to 6 AM.
- Set ids are unique across the catalog as always; prefix them with
  `<festival-id>-afterparty-` so an artist who plays both doesn't collide.
- An extra stage inside the grounds (an art car) is an ordinary stage.

### Map artwork

Put PNGs in `v1/maps/` (shared by both config versions) and reference them
with the raw URL above. Landscape, ~1920px wide works well. Keep files
under ~3 MB.

### The validator

`tools/validate_config.py` (Python 3, standard library only) checks the
envelope (`meta.version` is a positive integer, `meta.publishedAt` parses),
required festival fields, unique festival/set/show ids, IANA timezones,
`YYYY-MM-DD` dates, 24h `HH:MM` set times, that no set has `start == end`,
the required show fields, and that each `accentColor` is `#RRGGBB` and
not a near-copy of another festival's, and that each artist is spelled one way
across every lineup and set (Dec 16, 2026: names that differ only by case,
punctuation or accents are one artist to the apps; `python3
tools/artist_spellings.py --write` picks the spelling used most and respells
the rest, keeping the ones `tools/spelling_holds.json` holds back for an
upcoming festival with no set times, whose respelling would notify everyone
going on older app versions). It prints every problem it finds and exits
non-zero. Run it against another file with
`python3 tools/validate_config.py path/to/config.json`.

## Update notifications and deep links
Catalog changes are pushed (Dec 6, 2026; Ezra: "We should always send
notifications to anyone who has rsvpd as soon as thing as updated"). The
`catalogPush` Cloud Function (encore-android functions/catalogPush.js)
reads this file every two minutes; when `meta.version` moves it compares
each upcoming festival with the copy it kept and pushes its news (set times,
a lineup, moves and changes, a new map, new dates or venue, a `notice`) to
the festival's topic, which every phone with it Going or Maybe holds.
`meta.updatesPushed: true` tells phones to leave those festivals to the
push. So: **every publish that changes a followed festival notifies its
followers within minutes**, with no one asked. Publish a lineup only when it
is right; a fix published later is a second notification.


There is no server and there are no accounts yet, so update notifications
are generated **on-device**: when an app fetches a config whose
`meta.version` is newer than its stored baseline, it diffs the two and
posts local notifications for what changed — a new festival, a lineup
published for a festival the user follows, artists added/removed or set
times changed on a followed festival, a new festival map, changed dates,
or a new remote show.

Every notification (and every set reminder) deep-links into the app:

- `encore://festival/<id>` — the festival's detail page
- `encore://festival/<id>/schedule` — the festival's Schedule tab
  (lineup-change notifications link here)
- `encore://artist/<festivalId>/<artistName>` — the artist page
- `encore://show/<id>` — the show

## v1 (legacy)

Older app builds fetch `v1/festivals.json` on launch, cache it on-device,
and fall back to their bundled copy when offline. The file keeps its
original shape (`{ "festivals": [...] }`, same festival objects as v2) and
stays live for those builds. Breaking schema changes go in a new top-level
folder (`v2/`, `v3/`, …); each app pins the version it understands.

## Artist photos from Apple Music (Nov 13, 2026)

`tools/enrich_artists.py` fills `imageUrl` from Apple Music artist
artwork (MusicKit catalog API, 600x600) for every artist that has an
`appleMusicUrl` and no photo. It needs a MusicKit developer token,
which this repo never holds:

1. developer.apple.com → Certificates, Identifiers & Profiles → Keys →
   "+" → enable MusicKit → download the `.p8` (Ezra keeps it).
2. Sign a developer token from that key (ES256 JWT, `kid` = key id,
   `iss` = team `4DS7X7GGR3`, up to 6 months).
3. Locally: `APPLE_MUSIC_TOKEN=… python3 tools/enrich_artists.py`.
   In the cloud routines: a network secret on the Default environment
   (Bearer, host `api.music.apple.com`, path `/v1/`), so the token
   never reaches a session.

Without a token the pass prints a note and is skipped.

**Followed artists join the pass** (Dec 6, 2026; Ezra: "Is our artist catalog as
good as it can be?", after "Fred again" found nothing). The catalog's artists
come from lineups, so an artist with no festival had no photo or links. Search
now finds any artist through Apple Music (encore-android `artistSearch`), and
people can follow them; the `artistDemand` function counts followers per artist
(names and counts only). Before an enrich run, `python3 tools/followed_artists.py`
writes `v2/followed-artists.json` (followed names, most followed first), and
`enrich_artists.py` treats those names like lineup billings: Apple Music link,
photo, Instagram/Reddit, then colours as for any new portrait. The apps never
read that file.

**Artists that make a scene by name** (Dec 19, 2026; "Classical & Cinematic",
the third scene beside Electronic and Rock; Ezra: "What if we officially
support another category. I love these artists"). `v2/scene-artists.json` is
`{scene: [names]}`, kept by hand: fifty composers and players (no crossover acts: Ezra, Dec 19, 2026, "keep all but crossover") whose
shows are that scene whatever a listing's genres say (Apple Music calls
Ludovico Einaudi "Instrumental"). `enrich_artists.py` treats the names like
followed artists and writes `scene` onto each one's entry in `artists`, which
the apps read; the server reads the file itself (encore-android
`functions/showScenes.js`). The validator fails when the file and the entries
disagree. To add or drop an artist: edit the file, run the enrich pass,
publish. The rule is encore-contract's `show-scenes.json`. Hand-kept show rows
of this scene always carry a genre that says so ("classical", "film score").
Each entry also carries `sceneOrder`, its place in the list (1 first): the order
the apps' first open suggests the scene's artists in, so the list's order is
who leads (written by `tools/enrich_artists.py`, checked by the validator).

**Latin, and artists of two scenes** (Dec 21, 2026; Ezra: "Let's support latino
music as another genre ... (some may fall under Rock)"). The file's `latin`
list is seventy-six acts, his eight first: Latin pop, urbano, regional
mexicano, bachata and salsa, rock en español. Apple files most Latin acts under
Latin genres already; the list is for those it calls plain "Pop", "Rock" or
"Hip-Hop/Rap" (ROSALÍA, Bunbury, Mägo de Oz, Bizarrap) and the ones that
matter. The seventeen that are rock too are named again under `rock`. An
artist's `scene` and `sceneOrder` come from the first list in the file that
names them, and `scenes` (`["latin", "rock"]`) is written only when there is
more than one; builds from before Latin ignore both. A name DJs share
("Camilo", "Zoé") is left out: a seed decides a show whatever its genres say.

**Related artists for the first open** (Dec 21, 2026; Ezra: "We should first
offer the most popular artists. Then it should be a grid/bubble UI where
selecting an artists creates bubbles next to them that are similar or
related"). `v2/related-artists.json` says who is like whom and who is popular,
from Apple Music's similar artists: every catalog artist with an Apple Music
link, the artists they are like that the catalog doesn't have (with a photo),
and those artists' own. The apps bundle a copy and refresh it like the
catalog; older builds never ask for it. `tools/related_artists.py` makes it
(its docstring has the file's shape and the popularity rule; the Latin acts
the crawl starts from, and the genres that make one, are at its top), about six
minutes for a full crawl:

```sh
APPLE_MUSIC_TOKEN=$(swift tools/musickit_token.swift <AuthKey.p8> <key id> 4DS7X7GGR3 1) \
  python3 tools/related_artists.py
```

Run it again when many new artists join the catalog; nothing breaks between
runs (an artist it doesn't know has no related artists to show). The
validator checks it with the config. Tests: `python3 tests/test_related_artists.py`.

When adding or replacing an artist portrait, calculate its card colors from
the same image before publishing. On a Mac use the Swift tool; elsewhere
install Pillow for the Python one (`python3 -m pip install Pillow`). Both
apply the same rule. Pass the affected catalog billing names:

```sh
swift tools/artist_colors.swift --only "John Summit" "Cassian" > /tmp/encore-colors.json
# or: python3 tools/artist_colors.py --only "John Summit" "Cassian" > /tmp/encore-colors.json
python3 tools/apply_artist_colors.py --no-copy /tmp/encore-colors.json
```

Each artist gets two colors (Nov 26, 2026; Ezra: "we should look into
improving our color matching algorithms for cards", and he chose this rule
from mocks, https://claude.ai/artifact/4sGUgPC8o6rTqFj7vwpp7B):

- `color`: the card's top, the portrait's most telling color at its own
  strength (skin and paper white count for little), darkened only as far as
  white text needs (4.6:1).
- `color2`: the card's bottom, the portrait's next telling color of another
  hue, made safe the same way; a deeper shade of `color` when there is none.
- A black-and-white portrait gets a deep neutral leaning the way its tones
  lean, never a color unrelated to the person.
- Never olive (Dec 18, 2026; Ezra: "the color we are using for Genesi is
  ugly"): a yellow or khaki dark enough for white text always turns olive,
  so the olive band (hue 42–80°) is passed over for the photo's next real
  color, and a photo with nothing else gets the deep neutral. Mocks:
  https://claude.ai/artifact/WHgfSfMkX1LEmtaWWGBaRk.

Both hold 4.5:1 with white text, and the validator refuses either below
that. The apps draw the pair as they are; builds before Nov 26, 2026 read
`color` alone and still darken it as before. A `color` without `color2` is
the older one-hue rule (HSL 62% / 52%): run the Swift tool without `--only`
to recompute every artist that has a photo and no `color2`
(`--force` recomputes all). The rule is written out at the top of
`tools/artist_colors.swift`; keep the Python tool in step with it.

### How long a run takes (Nov 21, 2026)

The Apple Music link search (iTunes Search API) allows about 20 calls a
minute, so the script waits 3 seconds between searches. To keep runs
short:

- A name the search answered with no match is written to
  `tools/enrich_misses.json` with the date, and is not searched again
  for 30 days. A run therefore only searches new names (`--force`
  ignores the file and searches everything).
- A billing that is the same artist as one already linked under another
  spelling ("Artbat" / "ARTBAT"), or a "A b2b B" billing whose first act
  is already linked, takes that entry's link and photo with no search.
- A search result is taken only when it is the same name as the
  billing (ignoring case, accents, punctuation, recognized performance
  labels such as "(DJ Set)", and a leading "The"). Other parenthetical
  qualifiers remain part of the name. A name that
  merely contains the other ("Jackson" / "Michael Jackson") is another
  artist: no link is better than a wrong one. Apple Books authors and
  old itunes.apple.com pages are ignored.
- The config is saved every 25 searches, so a run that is stopped keeps
  what it found.
- If Apple rate-limits the search (HTTP 429), or 10 searches in a row
  fail, the script stops searching for that run, still adds Spotify links
  and photos, and
  exits with status 1. Failed searches are never recorded as misses.

## Request outcomes (Nov 13, 2026; show requests Dec 2, 2026; artist requests Jan 1, 2027)

Requests come in three kinds, and the kind is part of the request: a
**festival** request, a **show** request and an **artist** request
("Answering an artist request", below). A show request always
carries a city — a show is a night in a place, so the city is required,
not a hint. `requestOutcomes` (optional, top level) tells the apps what
the request research decided for a request it did NOT simply add, so
"Your requests" (in You, and in Search when the request is searched
again) can say so instead of "we're looking into it". Publishing an
outcome is what notifies the person who asked: the apps match it to
their request on-device at the next catalog refresh, so an outcome
entry goes with the usual `meta.version` bump.

```json
"requestOutcomes": {
  "portola": {"outcome": "no-dates-yet", "note": "2027 dates aren't out yet · we'll keep checking"},
  "pretty lights": {"outcome": "not-a-festival", "note": "Pretty Lights plays the Fox Theater, Oakland, Nov 19–21"}
}
```

Keys are request keys (lowercase; years, anything after a dash and a
trailing weekend marker dropped), the same matching the apps use. A
festival request keys by name alone. A **show request keys as
`"<name key>: <city key>"`** — the name key, a colon and a space, the
city key, both lowercase and cleaned the same way
(`"test act: test city"`). `requests/handled.json` uses the same keys
for both kinds; it already had colon keys for place-specific festivals
(`"sick new world: texas"`).

Entries are `{outcome, note?}` and nothing else; `note` is an optional
public line of 2–120 characters. Never put who asked, how many or from
where here: this file is public. When a festival is later added,
remove its outcome (the apps show "Added" from the festival itself).

Festival-request outcomes:

- `no-dates-yet` — it is a festival, but no dates are announced yet.
  Shared with show requests: the act is real, but that night is not
  dated yet.
- `not-a-festival` — what was asked for is not a festival.
- `unclear` — the research could not tell. Also shared with show
  requests.

Show-request outcomes:

- `added-as-show` — a verified show was added to `shows/<city>.json`
  (the hand-kept lists, below). Adding there publishes silently — no
  version bump, nobody notified — so this outcome entry is what tells
  the person who asked.
- `already-listed` — the show is already in the listings the
  `cityShows` function serves. Check the feed before any web research
  (the procedure below): if the feed already has the night, this is
  the answer and nothing is added anywhere.
- `not-found` — no evidence of that show in that city.

**A festival request never turns into a show.** A festival request is
answered as a festival: added as one, or one of its outcomes above.
Show requests are a separate kind, asked for as shows (with a city),
and answered as shows. (Before Dec 2, 2026 every request was a festival
request and a note never suggested adding the request as a show; the
kind split replaces that rule.)

### Researching a show request

0. **Is the city one Encore lists shows for?** The supported cities are the
   `cityShows` function's `?locations=1` answer (and the files list under
   "Hand-kept show lists" below). If the requested city isn't one of them
   (and isn't inside one: Davis is Sacramento, Oakland is the Bay Area), the
   answer is **not** `not-found`, whether or not the show exists. Record
   `city-not-supported` in `requests/handled.json` only — **no
   `requestOutcomes` entry**, so nobody who asked is told anything — with a
   note that says so plainly and what you found, for example "Two Door Cinema
   Club plays Channel 24 on May 19, 2027. Sacramento isn't a supported city
   yet. Add it to list this show." Leave that pull request open for a
   curator, even though it is catalog-only: adding the city is the answer,
   and the request is researched again once it is (Dec 15, 2026: Two Door
   Cinema Club in Sacramento was answered "not found" for this reason, and
   Ezra added Sacramento).
1. **The feed first.** Read the `cityShows` function's live answer for
   the region —
   `https://us-central1-encore-ca65a.cloudfunctions.net/cityShows?locationId=<id>`,
   or `?q=<name>` to search across regions — and look for the act at a
   venue in the requested city. Each row carries its `source`. If the
   night is already there, the outcome is `already-listed` and the
   research is done; do not add a duplicate to the hand-kept list.
2. **Then the sources.** The venue's own calendar, the ticket page,
   the artist's own listings — the same evidence standard as a
   festival.
3. **Verified and missing:** add the night to `shows/<city>.json` (it
   must pass `python3 tools/validate_shows.py`) and publish the
   `added-as-show` outcome in `v2/config.json` with the `meta.version`
   bump. No evidence anywhere: `not-found`. The feed carries only the next
   60 days: a verified night further out is added to the list, never
   answered `not-found` or `already-listed`.

**Names and notes** (Dec 15, 2026). Requests keep what people typed ("Two
door cinema club"); the research writes the act's or festival's name as its
own pages spell it ("Two Door Cinema Club") in the ledger entry's `name`, in
the pull request's title and in the public `requestOutcomes` note. The
server uses `name` in the curators' push. Every `note` — the ledger's, which a
curator reads in the app before approving, and the public one — is written
for a person, plainly: what was found and what it means. Never name files,
fields or machinery: no "hand-kept list", "region", "requestOutcomes",
"handled.json", "feed" or "left unadded". Not "Sacramento has no hand-kept
list or region, so it can't be added as a show; answered with
requestOutcomes", but "Sacramento isn't a supported city yet. Add it to list
this show."

### Answering an artist request

An issue that says `Kind: artist` is answered under its own `Request-Key:`,
`"artist:<name key>"` with no space after the colon (`"artist:jamie xx"`), in
both `requests/handled.json` and `requestOutcomes`. Since Jan 1, 2027 the
server tells whoever asked. It reads only that key: an entry under the bare
name answers a festival request, and nobody who asked for the artist hears it.

- `already-listed`: the artist is in Encore, on a listed show or a festival
  lineup. Look them up in Search's own sources first (`cityShows?q=<name>`
  and the catalog's lineups).
- `no-dates-yet`: a real artist with no upcoming dates announced.
- `not-found`: no evidence of an artist by that name.
- `unclear`: the research could not tell which artist was meant.

Never `not-a-festival` or `added-as-show`: the server ignores both for an
artist. If the artist does have dates but Encore lists none of them, none of
these is true: publish no outcome, and leave the pull request open for a
curator with a note saying what you found.

Each outcome is pushed once to each person who asked, as "You asked for it ·
<note>", and correcting the note later does not tell them again. Always write
a `note`, and read it once more before publishing. Artist requests closed
earlier as `not-a-festival` stay closed; a new ask opens the research again.

### The research ledger (`requests/handled.json`)

Every researched request gets an entry under the same key as its
outcome, recording what the research found. Like everything here it is
public: never who asked, how many, or from where.

- A festival entry is `{"outcome", "date", "festivalIds", "sources",
  "note"}`: `festivalIds` lists the catalog festivals the answer rests
  on (the one added, or past editions), `[]` when there are none.
- A show entry replaces `festivalIds` with **`shows`**: for
  `added-as-show`, one string per night added, `"<file> <date>"`; for
  `already-listed`, the feed source the night came from, as the feed
  spells it; for `not-found` and `city-not-supported`, `[]`.
- An artist entry has the festival entry's shape (`festivalIds`: the catalog
  festivals the answer rests on, or `[]`) and always carries `name`: without
  it, the curator's preview searches for the key, `artist:` included.
- Every entry may carry **`name`**: what was asked for as its own pages
  spell it (above). `city-not-supported` is a ledger-only outcome: it is
  never published in `requestOutcomes` (the apps don't know it, and nobody
  who asked should hear "not found" for a show that exists).

```json
"test act: test city": {
  "outcome": "added-as-show",
  "name": "Test Act",
  "date": "2026-12-02",
  "shows": ["shows/test-city.json 2027-03-14"],
  "sources": ["https://…the page that confirms the night…"],
  "note": "What the research found, in one line."
}
```

## Approval, auto-merge and the requests log (Nov 27, 2026; approval Nov 30; show requests Dec 2, 2026)

Ezra, Nov 27, 2026: "if all we are doing is enriching the catalog then
auto merge. Just make sure we keep a log somewhere." Nov 30: a new
festival is researched on its own, and it stays unpublished until a
curator approves it in the app. Approving merges the pull request, which
is what makes the festival visible to everyone.

One request is one pull request, on branch `requests/<slug>` (the research
issue names the branch and a `Request-Key:` line). Do not merge it. The
app's Approve button does. For a show request the `Request-Key:` line
carries the show key, `"<name key>: <city key>"`, and the research reads
the `cityShows` feed before any web research (see "Researching a show
request").

`python3 tools/catalog_only_diff.py origin/main <branch>` decides what
may still merge on its own. It says `catalog-only` (exit 0) when the
branch changes nothing but `v2/config.json`, `requests/handled.json` and
`requests/log.md`, and the config adds no festival (no existing festival
edited or removed, `shows` and `artists` untouched, `meta` changing only
`version` and `publishedAt`; `requestOutcomes` may change). Adding a
festival, editing or removing one, a show, a lineup or any other file
stays an open pull request.

Show requests follow the same split (Dec 2, 2026; checker behaviour
verified that day, no code change needed). A pull request that only
*answers* a show request — the `requestOutcomes` entry, the
`requests/handled.json` entry and the log line, with the `meta` bump —
is catalog-only and may auto-merge, exactly like a festival outcome. A
`city-not-supported` answer is the exception: it stays open for a curator
(see "Researching a show request"). A
pull request that *adds* a show, touching `shows/<city>.json`, is
never catalog-only (that file is outside the checker's allowed set):
it always waits for curator approval, like a new festival. The outcome
entry for an `added-as-show` answer may ride in the adding pull
request (the approval publishes both) or follow in an outcome-only
one.

Before any merge the check allows: rebase on main, set `meta.version` to
main's + 1, run `python3 tools/validate_config.py`, run the check again,
push, then merge. After a curator approves, answer and close the research
issue as usual.

Every run that changes the branch appends one entry to `requests/log.md`
(newest first) in the same commit: the date, the pull request, whether it
was auto-merged or left for review (and the check's reasons when left),
what was added with dates and place, and the keys given an outcome. Like
the rest of this repository it is public: never who asked, how many, from
where or on which platform.

## Instagram watch (Nov 15, 2026)

`tools/watch_instagram.py --file-changes` runs every hour on Ezra's Mac
(LaunchAgent `dev.elopez.katla-instagram-watch`, plist in `tools/`, log
`~/Library/Logs/katla/instagram-watch.log`). For each festival from the
day before it starts through its last day it reads the latest 8 posts of
the festival's Instagram (Meta Business Discovery, through @getkatla;
token in `~/.config/katla/meta-token`, expires 2027-01-15). It reads the
live catalog, remembers the posts it has seen
(`~/.config/katla/instagram-seen.json`), and files each new post whose
caption uses change words (set times, cancel, weather…) as a festival
change report: Firestore `feedback`, kind `change`, platform `watcher`,
with the post's image. The Encore queue keeper turns reports into
proposed catalog changes; on Ezra's Approve it opens a pull request.
Nothing here edits the catalog. Stories can't be read this way; Report
a Change in the apps covers them. It only runs while the Mac is awake.

## Instagram link (Nov 15, 2026)

Every festival has `instagramUrl` (`https://instagram.com/<handle>`): the
About page links it, and the hourly Instagram watch can only follow a
festival that has one. Check a handle before adding it:
`python3 tools/check_instagram.py <handle>…` prints the account's name,
followers and website from Instagram itself (this Mac only: it uses the
watch's token). Editions of one series share a handle. An audit that day
found 44 of 58 festivals without one, Coachella included.

## Subreddit link (Nov 15, 2026)

`redditUrl` on a festival (optional, `https://www.reddit.com/r/<name>/`)
adds a Reddit link beside Website and Instagram in the apps (iOS 129 /
Android 97 and later). Use the festival's own community subreddit, and
only one you have opened and seen is about that festival: Reddit blocks
automated checks, so the validator can only check the link's shape.

## Artist Instagram and Reddit (Nov 29, 2026)

`tools/enrich_artists.py` also fills `instagramUrl`
(`https://instagram.com/<handle>`) and `redditUrl`
(`https://www.reddit.com/user/<handle>/`) on artist entries, from
Wikidata (Instagram username P2003, Reddit username P4265). The same
rule as Spotify: the artist's exact name, and only when every matching
item agrees on one handle. The item also has to be a musician (a
Spotify or MusicBrainz artist id), so a company that shares the name
is not linked. A name with two handles is skipped. A later
run replaces a link only when Wikidata states one new handle; an empty
answer keeps the link already published.

Artist accounts change rarely, so a check is remembered for 180 days in
`tools/enrich_social.json` and not asked again (`--force` ignores that).
`python3 tools/enrich_artists.py --social` runs only this pass. The apps
show Follow on the artist page when a link is present, and hide the
button when it is not. The catalog the phone already caches is the
cache: nothing on the phone asks Wikidata.

**Every festival added to the catalog gets this looked up**, like its
website and Instagram: search for the festival's own subreddit, link it
when it is public, active and about that festival (editions of one
series share one), and leave the field out when there is none. A genre
or city subreddit doesn't count, and a guess is worse than a blank.

## Cancellations and notices (Nov 15, 2026)

Three optional fields on a festival (apps from iOS 121 / Android 91;
older builds ignore them):

```json
"cancelledDays": ["2026-11-15"],
"notice": {
  "id": "seismic-2026-sunday-cancelled",
  "title": "Sunday is cancelled",
  "body": "The grounds are unsafe after heavy rain. Do not travel to the site.",
  "notify": true,
  "linkUrl": "https://www.instagram.com/seismicdanceevent/",
  "linkLabel": "Seismic's announcement",
  "notifyTitle": "🚨 Seismic: Sunday is cancelled 🚨",
  "notifyBody": "Don't travel to the site. Open for what happens next."
}
```

- `cancelledDays`: dates of days that are called off. `cancelled: true`
  calls off the whole festival. **Leave the day and its sets in `days`.**
  The apps show the day marked cancelled and keep people's hearts, and
  send no reminders for it. Deleting the sets makes every build drop
  those hearts.
- `notice`: any message, not only a cancellation (doors moved, a stage
  closed). It shows on Home and at the top of About. With `notify`
  (true unless set false), everyone following the festival gets it once
  as a notification, in these words, the next time their phone
  refreshes the catalog. There is no push, so that can take hours.
- `linkUrl` (https only) puts a link under the message, worded by
  `linkLabel` ("More details" when left out). Point it at the
  festival's own announcement. Apps from iOS 122 / Android 92.
- `notifyTitle` and `notifyBody` are the notification's own words, for
  when it should say what happened and give a reason to open it. Left
  out, the notification is "<festival>: <title>" over `body`.
- Give a new message a new `id`: a phone notifies once per id. Remove
  the notice when it no longer matters.
- A cancellation needs a notice saying why; the validator checks that,
  and that each cancelled day is one of the festival's days.
- Use the festival's own announcement as the source and put its link in
  the commit message.


**A notice that stops being true gets `until`** (Dec 6, 2026; Ezra: "We
should automatically remove notes like this when they are no longer
relevant", of Seismic 10.0's "Tickets go on sale December 1" still up a
week later). `"until": "2026-12-01T15:00:00-06:00"` (an instant with its
offset) or `"2026-12-01"` (through the end of that day where the festival
is). After it the apps hide the banner (iOS 366 / Android 233 on) and the
`catalogPush` function never pushes it. Give every time-bound notice one
(ticket sales, doors moved, a weather warning). The validator warns once it
has passed: then delete the notice, which older builds still show.

## Instagram feed watch (Nov 15, 2026)

`tools/watch_instagram.py` reads public feed posts for festivals that
are on, from the day before they start through their last day. It uses
Meta's Business Discovery API (the official route; nothing is scraped)
and prints JSON: each post's permalink, time and caption, or an
explicit failure. It does not edit the catalog and does not publish.
A proposed change still goes to the queue for Ezra.

The Katla Meta app is **Katla Festival Watch**, id `4546099592371580`.
Business Discovery needs a Facebook user token with `instagram_basic`,
`instagram_manage_insights` and `pages_read_engagement`, and the
numeric id of the `@getkatla` Instagram account that makes the query.
Neither is in this repo:

- token: `KATLA_IG_TOKEN`, or `~/.config/katla/meta-token` mode 600
- id: `KATLA_IG_USER_ID`, or `~/.config/katla/ig-user-id`

`python3 tools/watch_instagram.py --dry-run` lists who would be checked
and does not need either. A real run exits non-zero when a due festival
could not be read. Tests: `python3 tests/test_watch_instagram.py`.

Checked the evening of Nov 15, 2026: the Katla Page (id
`1436561812876094`) is linked to `@getkatla` (Instagram user id
`17841479841352396`). A long-lived user token for Katla Festival Watch
is in `~/.config/katla/meta-token` (mode 600). It expires 2027-01-15
03:25 UTC; data access expires 2027-02-14 03:25 UTC. Its scopes are
`instagram_basic`, `instagram_manage_insights`, `pages_read_engagement`
and `pages_show_list`, each limited to that Page or that Instagram
account. `instagram_content_publish` is not on the token.

`python3 tools/watch_instagram.py --date 2026-11-15` returned 8 posts
for `seismic-dance-event-2026` (`@seismicdanceevent`), and the same
check run from launchd did it again (exit 0, 8 posts, newest
`https://www.instagram.com/p/Dfx08Qgy4zn/`). The script reads the token
file itself. It does not see a cloud network secret unless something
sets `KATLA_IG_TOKEN`. `/me/accounts` is empty for this token; the Page
and `@getkatla` answer when requested by id. The app is still
unpublished, standard access only.

On this Mac the check repeats itself. The LaunchAgent
`dev.elopez.katla-instagram-watch` (plist in `tools/`, installed at
`~/Library/LaunchAgents/`) runs the script every hour while the Mac
is awake. It does not start at login and it is not kept alive. Outside
a festival window the run reads the catalog and makes no Instagram
call. Output is appended to `~/Library/Logs/katla/instagram-watch.log`.
No server is involved. A cloud routine is not wired.

## Where a festival is (Nov 19, 2026)

`latitude` and `longitude` (decimal degrees, both or neither) put a festival
on the map tab of profiles. In the cloud routines, or anywhere,
`python3 tools/add_coordinates.py --write` fills in any that are missing by
the festival's `location` (Open-Meteo's free geocoder); the validator warns
about a festival without them. On a Mac, Apple's geocoder by venue is more
precise:
`swiftc -O tools/geocode.swift -o /tmp/geocode`, then feed it
`id<TAB>venue, location` lines on stdin; it prints `id<TAB>lat<TAB>lon`
(`-` when nothing was found: try the location alone). Check the result on a
map before publishing; the geocoder sometimes picks a same-named place
elsewhere (Grant Park, IL for Chicago's Grant Park). Builds without the map
ignore the fields.

## Telling the apps a newer build is out

`meta.iosBuild` / `meta.androidBuild` (with `iosUpdateUrl` /
`androidUpdateUrl`) are the newest builds testers can install. An app on
an older build shows "A newer Encore is ready" on Home. Set them with
`tools/set_app_build.py ios 95` or `tools/set_app_build.py android 70`
once a build has reached the testers (the Friends TestFlight group, Play
internal testing), then commit and push.

## Hand-kept show lists (`shows/`)

Winter DJ and après-ski discovery sources are maintained in
[docs/winter-dj-sources.md](docs/winter-dj-sources.md). The daily show review
checks these alongside city venues, including announcements beyond 60 days.
Lake Tahoe (region 22) starts with curated resort shows; it has no configured
RA, Songkick or 19hz feed. Do not file Tahoe dates under San Francisco.

The `cityShows` function (encore-android `functions/`) reads most shows by
itself, for every region, every 6 hours. **What the server reads (keep this in
step with encore-android `functions/showSources.js`, `listingSites.js` and
`venueCalendars.js`):**

- **RA** (ra.co), regions with an RA area, the next 60 days (Ibiza: to the
  end of May when out of season): electronic nights. A bar's weekly nights
  with no act named are left out.
- **Songkick**, regions with a configured metro area, the next 60 days: concerts of every
  genre, kept when the headliner's Apple Music genres say electronic or rock.
- **19hz.info**, since Dec 22, 2026 only its Bay Area, Los Angeles and Texas
  files, and since Dec 24, 2026 Seattle's and the Pacific Northwest one, for
  Portland. Miami joins when its server update ships (San Diego's nights come from the Los Angeles one, Sacramento's from
  the Bay Area one, Dallas's from Texas): electronic nights. The other
  regions' saved 19hz rows run out by themselves.
- **Venues' own calendars.** New York: Good Room, H0L0, Elsewhere, Silo,
  Brooklyn Pacha (Pacha New York), Nebula, Signal, Superior Ingredients,
  Somewhere Nowhere, Bowery Palace, Market Hotel, Baby's All Right, The
  Broadway. San Francisco Bay Area: The Chapel, Great American Music Hall, The
  Independent, Brick & Mortar Music Hall, Neck of the Woods, Bottom of the
  Hill, Café du Nord, Ivy Room. Las Vegas (Dec 3, 2026): XS Nightclub, Zouk
  Nightclub, Omnia, Hakkasan, Marquee, TAO Nightclub — a night there is kept
  only once its headliner is labelled electronic or rock. Sacramento (Dec 15,
  2026): Channel 24, the same rule (it books comedy too). Not read: LIV, Jewel,
  Encore Beach Club (nothing listed in winter).
  Added Dec 19, 2026. Bay Area: Audio, The Foundry, Hawthorn, The Regency
  Ballroom, The Catalyst, 1015 Folsom, Bill Graham Civic Auditorium, Fox
  Theater, Greek Theatre, August Hall, The Warfield, Bimbo's 365 Club, The
  Stud (Public Works and Cow Palace don't answer the server). Los Angeles:
  Exchange LA, Academy LA, Avalon Hollywood, Sound Nightclub, 1720, The Regent
  Theater, Teragram Ballroom, The Vermont Hollywood. New York: Racket. Ibiza:
  Ushuaïa, Pacha. The halls among them are kept only once labelled, like the
  Strip's rooms.
  Added Dec 23, 2026. New York: Brooklyn Steel, Terminal 5, Bowery Ballroom,
  Marquee New York. San Diego: Belly Up, The Sound, SOMA, Nova SD, Spin
  Nightclub. Austin: ACL Live, 3TEN, Come and Take It Live, Kingdom. San
  Francisco Bay Area: The Guild Theatre, The Castro Theatre, Pure Nightclub.
  Los Angeles: Fonda Theatre. All but Spin and Kingdom are kept only once
  labelled.
  Google's machines get nothing from Spin Nightclub's page (checked Dec 23,
  2026), so its nights come only from the other sources.
  Seattle and Portland (Dec 24, 2026).
  Seattle: The Showbox, Showbox SoDo, WAMU Theater (only what Showbox Presents
  puts on), the Paramount, Moore and Neptune, Climate Pledge Arena, Tacoma
  Dome, Neumos, Barboza, The Crocodile, Substation, Level 1, Kremwerk, Ora, El
  Corazón, The Funhouse, Chop Suey, Clock-Out Lounge. Portland: The Get
  Down, Roseland, Crystal Ballroom (only Showbox Presents' nights), Wonder Ballroom, Stumptown Music Hall,
  Revolution Hall and its Show Bar, Mississippi Studios, Polaris Hall, Aladdin,
  Doug Fir, Holocene, Star Theater, Dante's, Hawthorne, Moda Center, Memorial
  Coliseum, Theater of the Clouds, the Schnitzer, Keller and Newmark. All but
  Substation, Level 1, Kremwerk and Ora are kept only once labelled, so
  a party that names nobody ("Emo Nite", a hall's own New Year's Eve) is left
  out there: add the big ones by hand.
- Ticketmaster is off: the developer account never came (Ezra, Dec 19, 2026:
  skip it).

`shows/<city>.json` is the short list kept by hand for what those miss
(Ezra, Nov 26, 2026; every region since Nov 28): announced shows past the
60-day window (stadium and arena tours), nights none of the sources carry, and
lineups the listings get wrong. The function reads the file from
`raw.githubusercontent.com` with every answer (a warm instance keeps it 10
minutes) and merges it: a night the sources already have at that venue keeps
the source's row, which takes the file's details it lacks. A city with no file
has an empty list. This is separate from `v2/config.json`: no version bump,
and nobody is notified — unless the night answers a show request, in
which case also publish its `added-as-show` outcome in `v2/config.json`
(see "Request outcomes"): that outcome entry is what notifies the
person who asked.

**To see what the server already has**, open its live answer for the region:
`https://us-central1-encore-ca65a.cloudfunctions.net/cityShows?locationId=<id>`
(rows, each with its `source`; the next 60 days). Add a night only when that
answer has nothing at that venue that night. Since Dec 23, 2026 a row also says
which venue it is at (`venueId`, "1-midway"), and the answer lists the city's
`venues`: write a venue the way one of them is spelled (`name`, `names`) and the
night is on that venue's page.

The files, by region id (`region` in the file; encore-android
`functions/curatedShows.js` `LISTS`): 1 san-francisco, 2 los-angeles,
3 seattle, 5 miami, 6 washington-dc, 9 austin, 10 denver, 11 chicago,
12 detroit, 13 boston, 14 phoenix, 15 portland, 17 dallas-fort-worth, 20 new-york,
21 las-vegas, 22 lake-tahoe, 23 san-diego, 24 hawaii (Dec 15, 2026; Ezra:
"Let's add Hawaii main cities and San Diego to the list of supported cities
for shows and festivals"), 25 sacramento (the same day; Ezra: "I'm open to
supporting Sacramento too"), 26 ibiza (Dec 19, 2026; Ezra: "maybe we should
add Ibiza as well"). Make a city's file only when there is something to put
in it.

**Retired regions** (Dec 19, 2026; Ezra: "Let's prioritize the cities where
we have users. I'm ok dropping other cities to help us focus"): 4 atlanta,
7 toronto, 8 iowa-nebraska, 16 vancouver, 18 houston, 19 san-antonio.
(15 portland was one until Dec 24, 2026: Ezra, "Get both ready, then open",
of Seattle and Portland. It is Portland, Oregon's own id again.) Their files are gone, the server no longer lists or reads
them, and their ids are never given to another region. Do not research or
add shows for them; a show request there is answered `city-not-supported`.
Festivals in those places are not affected.

**Tier 1: the big rooms, checked by name every day** (the same day; Ezra: "As
long as we get all the big events and well known venues across all supported
cities, I'll be happy"). Tier 1 is the San Francisco Bay Area (1), Los
Angeles (2), San Diego (23), New York (20), Austin (9), Las Vegas (21) and
Ibiza (26). The server reads the venues it can; the daily check looks at
these, which it cannot read or which announce past the 60-day window, and
adds what is in our scenes (electronic, rock, classical) and missing from the
live answer. The full checklist, with what each venue's own site gave, is in
encore-android `AGENTS.md`, "Show regions: tiers, retired regions, the Tier 1
venue checklist"; keep the two in step.

**Nights only a ticket page has** (Dec 22, 2026; Ezra wants to rely less on
19hz, and chose this over Eventbrite's API). In the San Francisco Bay Area, Los
Angeles, San Diego, New York and Austin, also look for the bigger club nights
whose tickets are on Eventbrite, DICE, Posh or Tixr and that the live answer
doesn't have: a headliner in the catalog, or an act that sells out rooms. Link
to the event's own page. Find them through the artist's, the venue's or the
promoter's own announcement and web search. A page that refuses you or asks for
a robot check is left alone. Skip open decks, weekly bar nights and nights that
name no act.

**Cities people can't pick** (Dec 22, 2026; Ezra: "Keep fetching all supported
cities but we would only show those other cities outside the city drop down"):
Check the live `cityShows?locations=1` response for `pickable: false`.
Washington, Denver, Chicago, Detroit, Boston, Phoenix and Dallas remain
search-only after Miami and Seattle open. Their shows still appear on
artist pages and in Search's other cities,
so keep the arena, stadium and big headliner nights there, and spend the rest
of the time on the cities people can pick.

- **Seattle**: Q Nightclub (its calendar is a
  Tixr page), WAMU Theater's nights by other promoters, the Gorge, White River,
  T-Mobile Park and Lumen Field (all summer), Benaroya Hall, The Sunset,
  Tractor Tavern, Nectar Lounge and Hidden Hall, Monkey Loft, The Shop.
- **Portland**: the Crystal Ballroom's own nights (its page sends our
  server nothing), Realm and 45 East (19hz has most of both), Barn Radio (use RA; its own site was
  serving someone else's pages on Dec 24, 2026), Process, The Den, Jack London
  Revue, Alberta Rose, Edgefield and the Ridgefield amphitheater (summer),
  Providence Park.
- **Bay Area:** SAP Center, Chase Center, Frost Amphitheater (summer),
  Temple (its calendar names no act: use its ticket pages), The Midway, The
  Fillmore.
- **Los Angeles:** Crypto.com Arena, Intuit Dome, Kia Forum, LA Coliseum,
  The Novo, El Rey, Shrine Expo Hall and Auditorium, Hollywood Palladium, NOS
  Events Center, LA State Historic Park, Time (Costa Mesa), Catch One.
- **San Diego:** Pechanga Arena, Cal Coast Credit Union Open Air Theatre and
  Rady Shell (both seasonal), Gallagher Square and Petco Park, Brick by
  Brick, Bang Bang, Hard Rock Hotel.
- **New York:** Madison Square Garden, Barclays Center, Brooklyn Storehouse,
  Hammerstein Ballroom, Music Hall of Williamsburg, Brooklyn Steel, Terminal
  5, Webster Hall, The Rooftop at Pier 17 (seasonal).
- **Austin:** Moody Center, H-E-B Center, Emo's, Empire Control Room and
  Garage, Parish, Paramount Theatre, Cedar Street Courtyard, Superstition,
  Stubb's, ACL Live.
- **Las Vegas:** T-Mobile Arena, Sphere, MGM Grand Garden Arena, plus LIV,
  Jewel and Encore Beach Club, which the server does not read.
- **Ibiza:** Hï, UNVRS, Amnesia, DC-10, Eden, Es Paradis, Club Chinois, Cova
  Santa, 528, Pikes, Blue Marlin (none lists anything on its site out of
  season; the server reads Ushuaïa and Pacha, RA carries Akasha and Ibiza
  Rocks). The season runs from late April to mid October: from March, add
  the opening parties and residencies as they are announced, however far
  out. Ibiza nights go in `ibiza.json` with `venueLocation` as the town
  ("Sant Antoni", "Platja d'en Bossa") or "Ibiza", 24-hour `startTime`, and
  the club's own ticket page as `link`.

San Diego (23) and Hawaii (24) joined on Dec 15, 2026. San Diego's 19hz rows
are the San Diego County towns of 19hz's Los Angeles page; file them under
san-diego, never los-angeles. Hawaii is one region, named Honolulu in the
picker, for every island: Maui, Big Island and Kauaʻi nights go in
hawaii.json too. Its feeds are thin (RA area 133 had 2 nights in the next 60
days, Songkick's Honolulu metro is mostly concerts), so the daily check looks
at Honolulu's big rooms by name: The Republik (its site answers 403 to us),
Blaisdell Center, Waikiki Shell, Hawaii Theatre, HB Social Club, Sky Waikiki,
plus the Maui Arts & Cultural Center.

Sacramento (25) joined the same day, after a show request for Two Door Cinema
Club at Channel 24 was answered "not found" only because Sacramento had no
list. Its 19hz rows are the Sacramento-area towns of 19hz's Bay Area page
(Sacramento, West Sacramento, Davis, Woodland, Roseville, Rocklin, Lincoln,
Folsom, El Dorado Hills, Elk Grove, Citrus Heights, Rancho Cordova, Carmichael,
Fair Oaks, Orangevale, Auburn): file those under sacramento, never
san-francisco. The feeds carry 60 days; the daily check looks further ahead at
the big rooms by name: Channel 24, Ace of Spades (its site is behind a bot
check: use its ticket pages), Harlow's and the Starlet Room, Goldfield Trading
Post, the Golden 1 Center, Sacramento Memorial Auditorium, the Crest Theatre.

```json
{
  "region": 20,
  "city": "New York",
  "updatedAt": "2026-11-26",
  "shows": [
    {
      "title": "MPH: New York, Forever",
      "date": "2026-11-28",
      "startTime": "22:00",
      "venue": "Knockdown Center",
      "venueLocation": "Queens, NY",
      "venueAddress": "52-19 Flushing Ave",
      "artists": ["MPH"],
      "ages": "21+",
      "genres": "uk garage",
      "link": "https://…the ticket page…",
      "found": "https://…where this was confirmed…"
    }
  ]
}
```

- Required: `title`, `date` (the night's local date), `venue`,
  `venueLocation` ("Brooklyn, NY"), `link` (https, the ticket or event page a
  person should open). Everything else is optional; leave out what isn't
  known rather than guessing (`startTime` is 24-hour local time).
- `genres`: always for a rock or metal row (at least "rock" or "metal"); the
  apps tell rock from electronic by it. A row with no genres counts as
  electronic.
- `found` is for reviewers: the page that confirms the row. The apps never
  see it.
- Remove nights that are over. Run `python3 tools/validate_shows.py` before
  pushing; the function drops a row it can't use without saying so.
- **`lineups`** (Nov 27, 2026; Ezra: "you forgot to include Sara Landry in
  fresh start"): a second list in the same file, for a night the server does
  read but whose acts the listing doesn't carry. 19hz writes a title once, so
  an act added later is missing, and some titles name nobody ("It's A New Day
  + Breakfast Of Champions 2027 Block Party"). Each entry is `date`, `venue`
  (as the listing spells it; letters and digits are compared), `artists` in
  billing order, an optional `event` (the name the apps show for a one-day
  festival, when the title's own reading should be replaced) and an optional
  `note` saying where the lineup came from. The row for that night at that
  venue takes the lineup's acts; shows people already saved take them the next
  time the app opens. Each night at a venue can have one lineup override.
- The weekly search (`tools/weekly_shows.py`, below) proposes manual
  additions in one pull request, with the rooms checked and any gaps. Ezra
  reviews and merges it.

### Show organizers

`organizerId` on a `shows` row or a `corrections` entry credits who puts the
night on (Dec 31, 2026): the show's page links to the organizer, whose page
lists it under Upcoming. Use an id of the apps' own directory (`dwp`,
`insomniac`, `brownies-lemonade`, `space-yacht`), and only for a night the
organizer's own page lists; a title is never enough. New nights aren't credited
by themselves. A new organizer is added to both apps first (encore-contract
`organizer-search`), then to `ORGANIZERS` in `tools/validate_shows.py`.

### A show with stages

One night at one venue with two or more rooms (Jan 1, 2027; Re:Fresh at The
Midway) stays a show. Put `stages` on its `corrections` entry, with `event` for
the night's name, and leave out `artists`, `setTimes` and any `lineups` entry:
the server makes them from the stages, so builds from before stages still get
one lineup and one list of times.

```json
"event": "Re:Fresh",
"stages": [
  {"name": "Main", "sets": [{"artist": "Madeon", "label": "DJ set"}, {"artist": "Two Shell", "start": "22:00", "end": "23:15"}]},
  {"name": "Gods & Monsters", "presentedBy": "Closesessions", "sets": [{"artists": ["Synova", "Orno"], "label": "B2B"}]}
]
```

`start` and `end` wait until the times are out. Hearts are kept by the listing's
ID and the set's artists: once published, adding times, moving a set or changing
the order keeps them; respelling or adding an act to a set loses them. A night
people plan across several venues or days is a festival instead.

### Show set times

In the region's `corrections` array, add `setTimes` to the entry with the
listing ID, date and official source URL (`found`). Keep `artists` in billing
order. These fields supplement the listing after server rollout.

```json
{
  "doorsTime": "20:00",
  "setTimes": [
    {"artist": "Opener", "start": "21:00", "end": "22:30"},
    {"artists": ["A", "B"], "start": "22:30", "end": "00:30", "label": "B2B"}
  ]
}
```

Use billed names and venue-local 24-hour times in performance order. End
and label are optional. Omit unknown slots. Use an empty array to withdraw
a schedule. Run `python3 tools/validate_shows.py` before publishing.

A saved show under an artist's own name keeps the acts it was saved with
(encore-contract `night-page`), so acts added later stay hidden from people
already going. If the night has a real name, put it in the title before a
colon ("Club Darc: Justice (DJ Set)", with `wasTitle`): then saved copies
show the whole bill (Dec 30, 2026).

## Catalog health and daily review

Run `python3 tools/catalog_health.py --github` against an up-to-date checkout.
Omit `--github` for a public-feed check without credentials. The script never
writes to the catalog. It checks each published region, including search-only
cities. A failed or empty region makes the command exit nonzero. Inspect the
other review flags even if it exits successfully.

- Prioritize unresolved requests and festivals already underway. Check for
  missing set times and maps within seven days and lineups within 30 days.
  Missing data is a research lead. An organizer may not have published it.
  Verify dates, edition, time zone, stages and cancellations against the
  organizer. Check a second independent source if the evidence conflicts.
- The six-hour region refresh reads venue calendars, RA, Songkick and other
  sources. Look into responses older than 12 hours, over 25% carried rows,
  or fewer than two active source labels. A carried row has a readAt stamp.
  A source label is the surviving credit after merging and does not prove
  independent corroboration. Lake Tahoe is curated by hand. Use Admin's
  feed health for individual reader failures and the Mac feed log for 19hz.
- Review Seattle and Miami daily, including the rooms below. In Miami check
  Club Space, Factory Town, LIV, The Ground, The Fillmore Miami Beach and
  Kaseya Center directly. Check South Florida listings against venue addresses.
  Review ticket links and duplicate nights before adding manual coverage.
- Review changes to followed artists, scenes and related artists separately.
  Git dates show changes, not successful refreshes. Related artists and much
  of the genre and photo enrichment depend on Apple Music. Keep the last
  validated snapshot during outages. Direct follows, lineup matches and
  hearts work without fetching related artists.
- The monitor checks open work directly. Silence from retired
  catalog jobs on issue #60 is expected. Do not restart them.
  Check for existing branches and PRs before starting. Do not duplicate
  changes, mark a routine healthy on its behalf, or merge conflicting data.
  Record primary source
  URLs, date checked and unresolved gaps. A model's output is never evidence.
  Validate with `python3 tools/validate_config.py` and
  `python3 tools/validate_shows.py`. Follow the approval rules above.

### Mac monitoring

The 08:30 local LaunchAgent dev.elopez.encore-monitor runs
`python3 -m tools.monitor --run` from the dedicated encore-content-monitor
worktree. Keep that worktree available. Omit --run for a preview. The old
Codex heartbeat is paused and Codex is no longer used (Dec 30, 2026). No changes to Firebase ingestion, retries or alerts.
The monitor fetches main and reads its config without checking out changes.
It uses gh, the sibling encore-android feedback reader and an optional private
~/.config/encore/sentry-token (0600, event:read, project:read, org:read).
Missing sources appear in status.json and exit nonzero. Check that file for
current availability even when the exception has already been triaged.

Reports and state stay in ~/Library/Application Support/EncoreMonitor.
Only new, changed or due findings trigger a read-only Claude report. No raw
feedback, screenshots or stack traces go into prompts. Review the original
report before acting. Feedback uses the last 30 days and issue body references.
Crash groups use occurrence doublings. Artist snapshots flag after 14 days.
Unresolved imminent gaps recur daily and distant gaps weekly. A failed
review leaves the previous checkpoint in place. Local reports are leads,
never automatic fixes or proof of a successful source refresh.

### Weekly show search

After the daily scan, once seven days have passed since the last one, the
monitor runs `tools/weekly_shows.py`: a few cities at a time, Claude compares
the big rooms' calendars with the live answer for each city people can pick,
and looks for new festival editions. It works in a temporary worktree of
main. The script, not Claude, checks that rows were only added, runs both
validators, and opens a `shows/weekly-<date>` pull request. New editions and
wrong listings are listed there, not changed. It never merges. While last
week's pull request is open it waits. A failed run is tried again the next
day. By hand: `python3 -m tools.weekly_shows --cities "Seattle,Portland"`
(`--dry-run` keeps the result local).

The monitor runs from its own worktree on a detached `main`. After changing
its code: `git -C ~/Development/encore-content-monitor fetch origin` and
`git -C ~/Development/encore-content-monitor checkout --detach origin/main`.
