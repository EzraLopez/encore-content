#!/usr/bin/env python3
"""Validate an Encore v2 remote-config file (v2/config.json).

Dependency-free (Python 3 standard library only).

Usage:
    python3 tools/validate_config.py [path]

With no argument it validates the v2/config.json in this repo. Exit code 0
means the file is safe to publish; any problem is printed to stderr and the
exit code is 1. Publishing a config that fails validation can break the
apps' content diffing and notifications, so always run this before pushing.
"""

import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artist_spellings  # noqa: E402
import related_artists  # noqa: E402

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACCENT_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
# A show's scenes (encore-contract show-scenes.json).
SCENES = ("electronic", "rock", "classical", "latin")


def load_scene_artists(config_path):
    """{name: [scenes]} from the scene-artists.json beside the config; {} without
    the file. A list that is malformed, names an unknown scene or names an
    artist twice is an error; an artist may be in two scenes' lists."""
    path = Path(config_path).parent / "scene-artists.json"
    if not path.exists():
        return {}
    try:
        lists = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        err(f"scene-artists.json: {exc}")
        return {}
    out = {}
    if not isinstance(lists, dict):
        err("scene-artists.json: must be an object of {scene: [names]}")
        return {}
    for scene, names in lists.items():
        if scene not in SCENES:
            err(f"scene-artists.json: scene {scene!r} must be one of {', '.join(SCENES)}")
            continue
        if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() == n and n for n in names):
            err(f"scene-artists.json: {scene!r} must be a list of names")
            continue
        for name in names:
            if scene in out.get(name, []):
                err(f"scene-artists.json: {name!r} is listed twice under {scene!r}")
                continue
            out.setdefault(name, []).append(scene)
    return out


def load_scene_orders(config_path):
    """{name: place in the first list that names it, 1 first}; {} without the file."""
    path = Path(config_path).parent / "scene-artists.json"
    try:
        lists = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(lists, dict):
        return {}
    out = {}
    for names in lists.values():
        for place, name in enumerate(names, 1) if isinstance(names, list) else ():
            if isinstance(name, str):
                out.setdefault(name, place)
    return out
# A festival wears its own brand color even when another festival's is
# similar (Ezra, Nov 15, 2026: "True brand colours"; the old minimum of
# 30 refused 15 real ones, since so many festivals are blue or red).
# Only the same color twice (CIE76 delta E under this) is refused: that
# is a copy-paste slip, not branding.
MIN_ACCENT_DISTANCE = 3.0
# Two accents both this close to grey (L*a*b* chroma under this) are not held
# to the rule above (Dec 7, 2026): tools/festival_colors.swift gives every
# black and white logo the same deep neutral, which is no brand colour and no
# copy-paste slip. Two editions sharing one logo file (Reading and Leeds,
# Decadence Colorado and Arizona) share colours like a shared host does.
NEUTRAL_CHROMA = 10.0

errors = []


def err(msg):
    errors.append(msg)


def parse_iso_datetime(value):
    """Parse an ISO-8601 datetime, tolerating a trailing 'Z'. None on failure."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def parse_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def tz_database_available():
    try:
        from zoneinfo import ZoneInfo

        ZoneInfo("UTC")
        return True
    except Exception:
        return False


TZ_CHECK = tz_database_available()


def check_timezone(value, where):
    if not isinstance(value, str) or not value.strip():
        err(f"{where}: missing or empty 'timezone' (an IANA name like 'America/Chicago' is required)")
        return
    if TZ_CHECK:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            err(f"{where}: timezone {value!r} is not a known IANA timezone")


def require_str(obj, field, where):
    value = obj.get(field)
    if not isinstance(value, str) or not value.strip():
        err(f"{where}: missing or empty required field {field!r}")
        return None
    return value


def contrast_with_white(hex_color):
    """WCAG contrast of white text on '#RRGGBB'."""
    def linear(channel):
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(int(hex_color[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)


def lab(hex_color):
    """'#RRGGBB' -> CIE L*a*b* (D65), for a perceptual distance."""
    def linear(channel):
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(int(hex_color[i:i + 2], 16) / 255) for i in (1, 3, 5))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    return (116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z)))


def lab_chroma(lab_color):
    """How far a L*a*b* colour is from grey."""
    _, a, b = lab_color
    return (a * a + b * b) ** 0.5


def logo_file(fest):
    """The festival's logo file name (the last part of `logoUrl`)."""
    url = fest.get("logoUrl")
    if not isinstance(url, str) or not url.strip():
        return None
    return url.strip().rsplit("/", 1)[-1]


def site_host(fest):
    """The festival's website host, lowercased, without a leading 'www.'."""
    url = fest.get("websiteUrl")
    if not isinstance(url, str):
        return None
    match = re.match(r"^https?://([^/]+)", url.strip().lower())
    if not match:
        return None
    host = match.group(1)
    return host[4:] if host.startswith("www.") else host


def validate_ticket_links(festivals, today=None):
    """ticketUrl is optional (Dec 22, 2026): the festival's official ticket page when that is another page than
    websiteUrl. https, never websiteUrl again, no tracking or affiliate parameters. A festival that is over only
    warns, for good: the apps hide its link, and it must never stop another publish. The lineups routine removes it."""
    today = today or date.today().isoformat()
    for fest in festivals:
        if not isinstance(fest, dict) or "ticketUrl" not in fest:
            continue
        url, where = fest["ticketUrl"], f"festival {fest.get('id')!r}"
        if not isinstance(url, str) or not re.match(r"^https://[^/\s]+\.[^/\s]+(/\S*)?$", url):
            err(f"{where}: ticketUrl must be an https link, got {url!r}")
            continue
        plain = lambda link: re.sub(r"^https?://(www\.)?", "", str(link or "").strip().lower()).split("#")[0].rstrip("/")
        if plain(url) == plain(fest.get("websiteUrl")):
            err(f"{where}: ticketUrl is websiteUrl again; leave it out")
        if re.search(r"[?&](utm_\w+|aff\w*|ref|gclid|fbclid|_gl|tc)=", url, re.I):
            err(f"{where}: ticketUrl carries a tracking or affiliate parameter: {url}")
        end = fest.get("endDate") or fest.get("startDate") or ""
        if end < today:
            print(f"WARNING: {where} is over ({end}): the apps hide its ticketUrl; remove it from the catalog")


def validate_requested_as(festivals):
    """requestedAs is optional; when present it is a list of non-empty
    strings (the names people asked for the festival by). Android reads
    it strictly: a wrong type there would cost the whole catalog."""
    for fest in festivals:
        if not isinstance(fest, dict) or "requestedAs" not in fest:
            continue
        value = fest["requestedAs"]
        where = f"festival {fest.get('id')!r}"
        if not isinstance(value, list) or not all(
            isinstance(name, str) and name.strip() for name in value
        ):
            err(f"{where}: requestedAs must be a list of non-empty strings")


def validate_map_names(festivals):
    """mapNames is optional; when present it is a list of non-empty strings,
    one per map in mapImageUrls and in the same order (the Maps tab's
    dropdown). Android reads it strictly."""
    for fest in festivals:
        if not isinstance(fest, dict) or "mapNames" not in fest:
            continue
        value = fest["mapNames"]
        where = f"festival {fest.get('id')!r}"
        if not isinstance(value, list) or not all(isinstance(n, str) and n.strip() for n in value):
            err(f"{where}: mapNames must be a list of non-empty strings")
        elif len(value) != len(fest.get("mapImageUrls") or []):
            err(f"{where}: mapNames has {len(value)} name(s) for {len(fest.get('mapImageUrls') or [])} map(s) in mapImageUrls")


LOGO_BASE = "https://raw.githubusercontent.com/EzraLopez/encore-content/main/v2/logos/"


def validate_logos(festivals, logos_dir):
    """A festival's logo is its Instagram account's stored picture (README,
    "Festival logos"). A stored logo left unlinked is an error the offline
    tool fixes; an account with no stored logo yet is only a warning, since
    fetching one needs the Mac's Meta token."""
    needed = set()
    for fest in festivals:
        if not isinstance(fest, dict):
            continue
        where = f"festival {fest.get('id')!r}"
        match = re.search(r"instagram\.com/([A-Za-z0-9._]+)", fest.get("instagramUrl") or "")
        logo = fest.get("logoUrl")
        if not match:
            if logo is not None:
                err(f"{where}: logoUrl needs an instagramUrl (the logo is that account's picture)")
            continue
        name = match.group(1).lower() + ".jpg"
        stored = (logos_dir / name).exists()
        if logo is not None and (logo != LOGO_BASE + name or not stored):
            err(f"{where}: logoUrl must be {LOGO_BASE + name} with that file in v2/logos")
        elif logo is None and stored:
            err(f"{where}: has a stored logo but no logoUrl: run python3 tools/festival_logos.py --offline")
        elif not stored:
            needed.add("@" + name[:-4])
    for handle in sorted(needed):
        print(f"WARNING: no logo yet for {handle}: run tools/festival_logos.py on the Mac "
              "(say so in the pull request)")


POSTER_BASE = "https://raw.githubusercontent.com/EzraLopez/encore-content/main/v2/posters/"
# What a poster shows: a lineup flier (artist names on it) or key art / a photo.
POSTER_KINDS = ("lineup", "art")


def jpeg_size(path):
    """(width, height) from a JPEG's frame header, or None; no image library."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
            i += 1 if marker == 0xFF else 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def validate_posters(festivals, posters_dir):
    """posterUrl, posterWidth, posterHeight and posterKind are optional and go
    together (README, "Festival posters"): an https address of a JPEG stored in
    v2/posters, its size in pixels as positive ints, and what it shows:
    "lineup" (artist names on it) or "art" (key art or a photo). The apps open
    the poster as the flier only when it is a lineup (Dec 21, 2026)."""
    for fest in festivals:
        if not isinstance(fest, dict):
            continue
        where = f"festival {fest.get('id')!r}"
        schedule = fest.get("schedulePosterUrl")
        if schedule is not None:
            name = f"{fest.get('id')}.jpg"
            if schedule != POSTER_BASE + "schedules/" + name or not (posters_dir / "schedules" / name).is_file():
                err(f"{where}: schedulePosterUrl needs its own stored schedule image")
            if schedule in (fest.get("posterUrl"), fest.get("logoUrl"), fest.get("lineupPosterUrl")):
                err(f"{where}: schedule images cannot be used as festival artwork")
        url = fest.get("posterUrl")
        dims = [fest.get(k) for k in ("posterWidth", "posterHeight")]
        if url is None:
            if any(k in fest for k in ("posterUrl", "posterWidth", "posterHeight", "posterKind")):
                err(f"{where}: posterWidth, posterHeight and posterKind need a posterUrl")
            continue
        if fest.get("posterKind") not in POSTER_KINDS:
            err(f"{where}: posterKind must be one of {', '.join(POSTER_KINDS)} beside posterUrl "
                f"(got {fest.get('posterKind')!r}); set \"kind\" in v2/posters/sources.json")
        if not isinstance(url, str) or not url.startswith("https://"):
            err(f"{where}: posterUrl {url!r} is not an https URL")
            continue
        name = url.rsplit("/", 1)[-1]
        if url != POSTER_BASE + name or not name.endswith(".jpg") or not (posters_dir / name).is_file():
            err(f"{where}: posterUrl must be {POSTER_BASE}<file>.jpg with that file in v2/posters")
            continue
        if not all(isinstance(d, int) and not isinstance(d, bool) and d > 0 for d in dims):
            err(f"{where}: posterWidth and posterHeight must be positive integers beside posterUrl")
            continue
        actual = jpeg_size(posters_dir / name)
        if actual is not None and actual != tuple(dims):
            err(f"{where}: posterWidth x posterHeight is {dims[0]}x{dims[1]} but {name} is {actual[0]}x{actual[1]}")


def validate_lineup_posters(festivals, posters_dir, today=None):
    """lineupPosterUrl, lineupPosterWidth and lineupPosterHeight are optional
    and go together (README, "Lineup posters"; Dec 23, 2026): the edition's
    flier with the names on it, in v2/posters/lineups. An upcoming festival
    with names out and no lineup poster is listed, never an error: there may
    be none yet."""
    from datetime import date
    import lineup_posters
    folder = posters_dir / "lineups"
    for fest in festivals:
        if not isinstance(fest, dict) or not any(k in fest for k in lineup_posters.KEYS):
            continue
        where = f"festival {fest.get('id')!r}"
        url, *dims = (fest.get(k) for k in lineup_posters.KEYS)
        name = url.rsplit("/", 1)[-1] if isinstance(url, str) else ""
        if url != lineup_posters.BASE + name or not name.endswith(".jpg") or not (folder / name).is_file():
            err(f"{where}: lineupPosterUrl must be {lineup_posters.BASE}<file>.jpg with that file in v2/posters/lineups")
            continue
        if not all(isinstance(d, int) and not isinstance(d, bool) and d > 0 for d in dims):
            err(f"{where}: lineupPosterWidth and lineupPosterHeight must be positive integers beside lineupPosterUrl")
            continue
        actual = jpeg_size(folder / name)
        if actual is not None and actual != tuple(dims):
            err(f"{where}: lineupPosterWidth x lineupPosterHeight is {dims[0]}x{dims[1]} but {name} is {actual[0]}x{actual[1]}")
    without = lineup_posters.missing([f for f in festivals if isinstance(f, dict)], (today or date.today()).isoformat())
    if without:
        print(f"WARNING: lineup but no lineup poster ({len(without)}): {', '.join(without)}. Find the official one and add it "
              "with tools/lineup_posters.py --add")


def validate_notices(festivals, now=None):
    """A notice's `until` (Dec 6, 2026; README, "Cancellations and
    notices"): a day (YYYY-MM-DD) or an instant with its offset. One that
    can't be read is an error; one that has passed is a warning to remove
    the notice, which the apps already hide."""
    from datetime import datetime, timezone, date
    now = now or datetime.now(timezone.utc)
    for fest in festivals:
        notice = fest.get("notice") if isinstance(fest, dict) else None
        if not isinstance(notice, dict) or notice.get("until") is None:
            continue
        where = f"festival {fest.get('id')!r} notice"
        until = notice["until"]
        ended = None
        if isinstance(until, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", until):
            try:
                ended = date.fromisoformat(until) < now.date()
            except ValueError:
                pass
        elif isinstance(until, str):
            try:
                instant = datetime.fromisoformat(until.replace("Z", "+00:00"))
                ended = instant.tzinfo is not None and instant <= now
                if instant.tzinfo is None:
                    err(f"{where}: until {until!r} needs its offset (e.g. -06:00)")
                    continue
            except ValueError:
                pass
        if ended is None:
            err(f"{where}: until {until!r} is not a YYYY-MM-DD day or an ISO instant with offset")
        elif ended:
            print(f"WARNING: {where} ended {until}: the apps hide it; remove it from the catalog")


def validate_accents(festivals):
    """accentColor is optional; when present it is '#RRGGBB', and two
    festivals share (or nearly share) one only when they are the same
    event brand, which is read off the website host or the logo file (two
    weekends of one festival), or when both are a neutral grey.

    accentColor2 (Dec 7, 2026: the logo's second colour, from
    tools/festival_colors.swift) is optional too: '#RRGGBB', and only beside
    an accentColor. It is not held to the duplicate rule: a second colour
    may repeat another festival's."""
    valid = []
    for fest in festivals:
        if isinstance(fest, dict) and "accentColor2" in fest:
            where = f"festival {fest.get('id')!r}"
            second = fest["accentColor2"]
            if not isinstance(second, str) or not ACCENT_RE.match(second):
                err(f"{where}: accentColor2 {second!r} is not a '#RRGGBB' color")
            if "accentColor" not in fest:
                err(f"{where}: accentColor2 needs an accentColor beside it")
        if not isinstance(fest, dict) or "accentColor" not in fest:
            continue
        where = f"festival {fest.get('id')!r}"
        value = fest["accentColor"]
        if not isinstance(value, str) or not ACCENT_RE.match(value):
            err(f"{where}: accentColor {value!r} is not a '#RRGGBB' color")
            continue
        valid.append(fest)
    for i, first in enumerate(valid):
        for second in valid[i + 1:]:
            host = site_host(first)
            if host is not None and host == site_host(second):
                continue
            logo = logo_file(first)
            if logo is not None and logo == logo_file(second):
                continue
            a, b = lab(first["accentColor"]), lab(second["accentColor"])
            if lab_chroma(a) < NEUTRAL_CHROMA and lab_chroma(b) < NEUTRAL_CHROMA:
                continue
            distance = sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5
            if distance < MIN_ACCENT_DISTANCE:
                err(f"festival {first.get('id')!r} and {second.get('id')!r}: accentColor "
                    f"{first['accentColor']} and {second['accentColor']} are too close to tell "
                    f"apart (delta E {distance:.1f}, need {MIN_ACCENT_DISTANCE:.0f}); "
                    "pick another color from one festival's branding")


def validate_artist_spellings(config, holds=None, today=None):
    """One spelling per artist (Dec 16, 2026; tools/artist_spellings.py): two
    billings whose names differ only by case, punctuation or accents are one
    artist to the apps, so the catalog spells them one way. A new lineup that
    brings "Oskar Med K" when the catalog says "oskar med k" fails here. The
    spellings tools/spelling_holds.json keeps for an upcoming festival with
    no set times are left alone while it is held."""
    holds = artist_spellings.load_holds() if holds is None else holds
    today = today or date.today().isoformat()
    map_keys = set(config.get("artists", {}) or {}) if isinstance(config.get("artists"), dict) else set()
    found = artist_spellings.spellings(config)
    for fest, entry in artist_spellings.entries(config):
        counts = found.get(artist_spellings.artist_key(entry["artist"]))
        if not counts or len(counts) < 2:
            continue
        name = artist_spellings.core(entry["artist"])
        win = artist_spellings.canonical(counts, map_keys)
        if name == win:
            continue
        if name in holds.get(fest.get("id"), set()) and artist_spellings.held(fest, today):
            continue
        err(f"festival {fest.get('id')!r}: {entry['artist']!r} is spelled {win!r} elsewhere in the catalog; "
            "one artist is one spelling (run python3 tools/artist_spellings.py --write)")


def validate_set(s, where):
    if not isinstance(s, dict):
        err(f"{where}: set is not an object")
        return
    require_str(s, "id", where)
    require_str(s, "artist", where)
    start, end = s.get("start"), s.get("end")
    for label, value in (("start", start), ("end", end)):
        if not isinstance(value, str) or not TIME_RE.match(value):
            err(f"{where}: set {label} time {value!r} is not 24h 'HH:mm'")
    if isinstance(start, str) and isinstance(end, str) and start == end:
        err(f"{where}: set has start == end ({start}); zero-length sets are invalid "
            "(an overnight set must end after midnight, e.g. start '23:30', end '01:00')")


def validate_festival(fest, index, seen_ids, seen_set_ids):
    where = f"festivals[{index}]"
    if not isinstance(fest, dict):
        err(f"{where}: festival is not an object")
        return
    fid = require_str(fest, "id", where)
    if fid:
        where = f"festival {fid!r}"
        if fid in seen_ids:
            err(f"{where}: duplicate festival id {fid!r} — ids must be unique; "
                "favorites and RSVPs are keyed off them")
        seen_ids.add(fid)
    require_str(fest, "name", where)
    check_timezone(fest.get("timezone"), where)
    # Where it is, for the profile map (Nov 19, 2026): optional, both or
    # neither, in range. tools/geocode.swift finds them.
    has_lat, has_lon = "latitude" in fest, "longitude" in fest
    if not has_lat and not has_lon:
        # Not an error (older entries and requests may lack them), but the
        # festival won't be on profile maps: tools/add_coordinates.py fills it.
        print(f"warning: {where}: no latitude/longitude, so it isn't on profile maps "
              "(python3 tools/add_coordinates.py --write)", file=sys.stderr)
    if has_lat != has_lon:
        err(f"{where}: latitude and longitude go together")
    elif has_lat:
        lat, lon = fest["latitude"], fest["longitude"]
        if not isinstance(lat, (int, float)) or isinstance(lat, bool) or not -90 <= lat <= 90:
            err(f"{where}: latitude {lat!r} is not between -90 and 90")
        if not isinstance(lon, (int, float)) or isinstance(lon, bool) or not -180 <= lon <= 180:
            err(f"{where}: longitude {lon!r} is not between -180 and 180")

    start = fest.get("startDate")
    end = fest.get("endDate")
    start_d, end_d = parse_date(start), parse_date(end)
    if start_d is None:
        err(f"{where}: startDate {start!r} is not a valid 'YYYY-MM-DD' date")
    if end_d is None:
        err(f"{where}: endDate {end!r} is not a valid 'YYYY-MM-DD' date")
    if start_d and end_d and end_d < start_d:
        err(f"{where}: endDate {end} is before startDate {start}")

    days = fest.get("days")
    if not isinstance(days, list):
        err(f"{where}: 'days' must be an array (use [] when the lineup is TBA)")
        return
    for di, day in enumerate(days):
        dwhere = f"{where} days[{di}]"
        if not isinstance(day, dict):
            err(f"{dwhere}: day is not an object")
            continue
        if parse_date(day.get("date")) is None:
            err(f"{dwhere}: date {day.get('date')!r} is not a valid 'YYYY-MM-DD' date")
        stages = day.get("stages")
        if not isinstance(stages, list):
            err(f"{dwhere}: 'stages' must be an array")
            continue
        # A second part of the night (an official afterparty) keeps its
        # stages beside `stages`, and they are checked the same way.
        part = day.get("afterparty")
        part_stages = []
        if part is not None:
            if not isinstance(part, dict):
                err(f"{dwhere}: 'afterparty' must be an object")
            else:
                require_str(part, "name", f"{dwhere} afterparty")
                if part.get("note") is not None and not isinstance(part.get("note"), str):
                    err(f"{dwhere} afterparty: 'note' must be a string")
                if not isinstance(part.get("stages"), list) or not part["stages"]:
                    err(f"{dwhere} afterparty: 'stages' must be a non-empty array")
                else:
                    part_stages = part["stages"]
                    names = {st.get("name") for st in stages if isinstance(st, dict)}
                    for st in part_stages:
                        if isinstance(st, dict) and st.get("name") in names:
                            err(f"{dwhere} afterparty: stage {st.get('name')!r} has the name of "
                                "one of the day's own stages")
        for si, stage in enumerate(list(stages) + list(part_stages)):
            swhere = f"{dwhere} stages[{si}]"
            if not isinstance(stage, dict):
                err(f"{swhere}: stage is not an object")
                continue
            sname = require_str(stage, "name", swhere)
            if sname:
                swhere = f"{dwhere} stage {sname!r}"
            sets = stage.get("sets")
            if not isinstance(sets, list):
                err(f"{swhere}: 'sets' must be an array")
                continue
            for ti, s in enumerate(sets):
                validate_set(s, f"{swhere} sets[{ti}]")
                if isinstance(s, dict) and isinstance(s.get("id"), str):
                    if s["id"] in seen_set_ids:
                        err(f"{swhere}: duplicate set id {s['id']!r} — set ids must be "
                            "unique; favorites are keyed off them")
                    seen_set_ids.add(s["id"])
    validate_lineup(fest, where, start_d, end_d, seen_set_ids)
    validate_cancellations(fest, where)
    reddit = fest.get("redditUrl")
    if reddit is not None and not (
        isinstance(reddit, str) and re.fullmatch(r"https://www\.reddit\.com/r/[A-Za-z0-9_]{2,21}/", reddit)
    ):
        err(f"{where}: redditUrl must look like https://www.reddit.com/r/<name>/")


def validate_cancellations(fest, where):
    """`cancelled`, `cancelledDays` and `notice` are optional (README,
    "Cancellations and notices"). A cancelled day must be one of the
    festival's days and keeps its sets; a cancellation needs a notice
    that says why."""
    cancelled = fest.get("cancelled", False)
    if not isinstance(cancelled, bool):
        err(f"{where}: 'cancelled' must be true or false")
    days = fest.get("cancelledDays", [])
    if not isinstance(days, list) or not all(isinstance(d, str) for d in days):
        err(f"{where}: 'cancelledDays' must be a list of dates (YYYY-MM-DD)")
        days = []
    known = {d.get("date") for d in fest.get("days", []) if isinstance(d, dict)}
    for d in days:
        if d not in known:
            err(f"{where}: cancelledDays has {d!r}, which is not one of its days")
    notice = fest.get("notice")
    if notice is not None:
        if not isinstance(notice, dict):
            err(f"{where}: 'notice' must be an object {{id, title, body?, notify?}}")
        else:
            for field in ("id", "title"):
                if not isinstance(notice.get(field), str) or not notice[field].strip():
                    err(f"{where}: notice.{field} must be a non-empty string")
            if not isinstance(notice.get("body", ""), str):
                err(f"{where}: notice.body must be a string")
            if not isinstance(notice.get("notify", True), bool):
                err(f"{where}: notice.notify must be true or false")
            for field in ("linkLabel", "notifyTitle", "notifyBody"):
                if field in notice and not isinstance(notice[field], str):
                    err(f"{where}: notice.{field} must be a string")
            if "linkUrl" in notice and not (
                isinstance(notice["linkUrl"], str) and notice["linkUrl"].startswith("https://")
            ):
                err(f"{where}: notice.linkUrl must be an https:// link")
    if (cancelled is True or days) and not isinstance(notice, dict):
        err(f"{where}: a cancellation needs a 'notice' that says why")


def validate_lineup(fest, where, start_d, end_d, seen_set_ids):
    """`lineup` is optional: artists announced before their set times.
    Each entry is {id, artist, day?, stage?}; ids share the set-id
    namespace (a favourite keys off them) and an entry keeps its id
    when it moves into `days` with a time, so it must not ALSO appear
    as a set; `day` falls within the festival's dates."""
    lineup = fest.get("lineup")
    if lineup is None:
        return
    if not isinstance(lineup, list):
        err(f"{where}: 'lineup' must be an array of {{id, artist, day?, stage?}}")
        return
    for li, entry in enumerate(lineup):
        lwhere = f"{where} lineup[{li}]"
        if not isinstance(entry, dict):
            err(f"{lwhere}: entry is not an object")
            continue
        lid = require_str(entry, "id", lwhere)
        require_str(entry, "artist", lwhere)
        if lid:
            if lid in seen_set_ids:
                err(f"{lwhere}: id {lid!r} is already a set id; when an artist gets a "
                    "time, move the entry into 'days' (same id) and remove it here")
            seen_set_ids.add(lid)
        day = entry.get("day")
        if day is not None:
            d = parse_date(day)
            if d is None:
                err(f"{lwhere}: day {day!r} is not a valid 'YYYY-MM-DD' date")
            elif start_d and end_d and not (start_d <= d <= end_d):
                err(f"{lwhere}: day {day} is outside the festival's dates")
        stage = entry.get("stage")
        if stage is not None and (not isinstance(stage, str) or not stage.strip()):
            err(f"{lwhere}: stage must be a non-empty string when present")


def validate_show(show, index, seen_ids):
    where = f"shows[{index}]"
    if not isinstance(show, dict):
        err(f"{where}: show is not an object")
        return
    sid = require_str(show, "id", where)
    if sid:
        where = f"show {sid!r}"
        if sid in seen_ids:
            err(f"{where}: duplicate id {sid!r} — ids must be unique across festivals and shows")
        seen_ids.add(sid)
    require_str(show, "artist", where)
    require_str(show, "venue", where)
    require_str(show, "city", where)
    check_timezone(show.get("timezone"), where)
    start = show.get("start")
    parsed = parse_iso_datetime(start)
    if parsed is None or "T" not in str(start):
        err(f"{where}: start {start!r} is not an ISO local datetime (e.g. '2026-11-28T23:00:00')")


def validate(path):
    try:
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as e:
        print(f"ERROR: {path} is not valid JSON: {e}", file=sys.stderr)
        return 1

    if not isinstance(config, dict):
        err("top level: config must be a JSON object with 'meta', 'festivals', and 'shows'")
        config = {}

    meta = config.get("meta")
    if not isinstance(meta, dict):
        err("meta: missing or not an object — the envelope requires meta.version and meta.publishedAt")
        meta = {}
    version = meta.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        err(f"meta.version: must be a positive integer, got {version!r}")
    if parse_iso_datetime(meta.get("publishedAt")) is None:
        err(f"meta.publishedAt: {meta.get('publishedAt')!r} does not parse as an ISO-8601 datetime")
    # The server pushes every followed festival's news (encore-android functions/catalogPush.js). Without this flag a
    # phone posts its own notice as well: two for one change.
    if meta.get("updatesPushed") is not True:
        err("meta.updatesPushed: must be true, or phones notify a second time beside the server's push")

    festivals = config.get("festivals")
    if not isinstance(festivals, list):
        err("festivals: missing or not an array")
        festivals = []
    shows = config.get("shows")
    if not isinstance(shows, list):
        err("shows: missing or not an array (use [] when there are no remote shows)")
        shows = []

    seen_ids = set()
    seen_set_ids = set()
    for i, fest in enumerate(festivals):
        validate_festival(fest, i, seen_ids, seen_set_ids)
    for i, show in enumerate(shows):
        validate_show(show, i, seen_ids)
    validate_accents(festivals)
    validate_logos(festivals, Path(path).resolve().parent / "logos")
    validate_posters(festivals, Path(path).resolve().parent / "posters")
    validate_lineup_posters(festivals, Path(path).resolve().parent / "posters")
    validate_notices(festivals)
    validate_requested_as(festivals)
    validate_ticket_links(festivals)
    validate_map_names(festivals)
    if isinstance(config.get("festivals"), list):
        validate_artist_spellings(config)

    # Optional per-artist enrichment (Apple Music artist pages and
    # profile photos). Apps ignore it when absent, and ignore
    # entries they don't recognise; only the value shapes are
    # checked so a malformed URL can never reach a tap handler.
    artists = config.get("artists", {})
    if not isinstance(artists, dict):
        err("artists: must be an object keyed by artist billing when present")
        artists = {}
    seeded_scenes = load_scene_artists(path)
    seeded_orders = load_scene_orders(path)
    for name in sorted(set(seeded_scenes) - set(artists)):
        err(f"v2/scene-artists.json names {name!r}, which has no entry in artists "
            "(run python3 tools/enrich_artists.py)")
    for name, entry in artists.items():
        where = f"artists[{name!r}]"
        if not isinstance(entry, dict) or not entry:
            err(f"{where}: entry must be a non-empty object")
            continue
        for field in ("appleMusicUrl", "imageUrl", "spotifyUrl", "instagramUrl", "redditUrl"):
            value = entry.get(field)
            if value is None:
                continue
            if not isinstance(value, str) or not value.startswith("https://"):
                err(f"{where}: {field} {value!r} is not an https URL")
        if "appleMusicUrl" in entry and not str(
                entry["appleMusicUrl"]).startswith("https://music.apple.com/"):
            err(f"{where}: appleMusicUrl must be a music.apple.com artist page")
        if "spotifyUrl" in entry and not str(entry["spotifyUrl"]).startswith("https://open.spotify.com/"):
            err(f"{where}: spotifyUrl must be an open.spotify.com page")
        instagram = entry.get("instagramUrl")
        if instagram is not None and not (
            isinstance(instagram, str) and re.fullmatch(r"https://instagram\.com/[A-Za-z0-9._]{1,30}", instagram)
        ):
            err(f"{where}: instagramUrl must look like https://instagram.com/<handle>")
        reddit = entry.get("redditUrl")
        if reddit is not None and not (
            isinstance(reddit, str) and re.fullmatch(
                r"https://www\.reddit\.com/(?:r|user)/[A-Za-z0-9_-]{2,21}/", reddit)
        ):
            err(f"{where}: redditUrl must be a reddit.com user or subreddit")
        # The scene an artist makes by name (Dec 19, 2026; v2/scene-artists.json,
        # written onto the entry by tools/enrich_artists.py).
        if "scene" in entry and entry["scene"] not in SCENES:
            err(f"{where}: scene {entry['scene']!r} must be one of {', '.join(SCENES)}")
        listed = seeded_scenes.get(name, [])
        if entry.get("scene") != (listed[0] if listed else None):
            err(f"{where}: scene {entry.get('scene')!r} but v2/scene-artists.json says "
                f"{listed[0] if listed else None!r} (run python3 tools/enrich_artists.py, which writes it)")
        # All its scenes, when it has more than one (Dec 21, 2026: Maná is Latin and rock).
        if entry.get("scenes") != (listed if len(listed) > 1 else None):
            err(f"{where}: scenes {entry.get('scenes')!r} but v2/scene-artists.json says {listed!r} "
                "(run python3 tools/enrich_artists.py, which writes it)")
        # Its place in the scene's list (Dec 19, 2026): the order the apps'
        # first open suggests the scene's artists in.
        if entry.get("sceneOrder") != seeded_orders.get(name) or isinstance(entry.get("sceneOrder"), bool):
            err(f"{where}: sceneOrder {entry.get('sceneOrder')!r} but v2/scene-artists.json puts it at "
                f"{seeded_orders.get(name)!r} (run python3 tools/enrich_artists.py, which writes it)")
        # Card colours (tools/artist_colors.swift). `color` alone is the older
        # one-colour rule, which the apps darken for text. With `color2` the
        # two are the card's ends exactly as drawn (Nov 26, 2026), so both
        # must already hold 4.5:1 with white text.
        for field in ("color", "color2"):
            value = entry.get(field)
            if value is not None and not (isinstance(value, str) and ACCENT_RE.match(value)):
                err(f"{where}: {field} {value!r} is not a '#RRGGBB' color")
        if "color2" in entry:
            if "color" not in entry:
                err(f"{where}: color2 needs color (the card's top)")
            for field in ("color", "color2"):
                value = entry.get(field)
                if isinstance(value, str) and ACCENT_RE.match(value):
                    ratio = contrast_with_white(value)
                    if ratio < 4.5:
                        err(f"{where}: {field} {value} holds {ratio:.2f}:1 with white text; it needs 4.5:1")

    # Optional: what the daily request research decided for requests it
    # didn't add (Nov 13, 2026). Keyed by request key (lowercase, no
    # years, no weekend markers, as the apps match). Show requests
    # (Dec 2, 2026) key as "<name key>: <city key>" and add three
    # outcomes of their own: added-as-show, already-listed, not-found;
    # no-dates-yet and unclear are shared with festival requests.
    # Public text only: never who asked, how many, or from where.
    outcomes = config.get("requestOutcomes", {})
    if not isinstance(outcomes, dict):
        err("requestOutcomes: must be an object keyed by request key when present")
        outcomes = {}
    for key, entry in outcomes.items():
        where = f"requestOutcomes[{key!r}]"
        if not isinstance(key, str) or key != key.strip().lower() or not key:
            err(f"{where}: key must be a lowercase request key")
        if not isinstance(entry, dict) or set(entry) - {"outcome", "note"}:
            err(f"{where}: must be an object with outcome and optional note only")
            continue
        if entry.get("outcome") not in (
            "no-dates-yet", "not-a-festival", "unclear",
            "added-as-show", "already-listed", "not-found",
        ):
            err(f"{where}: outcome must be no-dates-yet, not-a-festival, unclear, "
                "added-as-show, already-listed or not-found")
        note = entry.get("note")
        if note is not None and (not isinstance(note, str) or not 2 <= len(note) <= 120):
            err(f"{where}: note must be 2-120 characters when present")

    # The first open's related artists (Dec 21, 2026), when it is beside the config.
    related = Path(path).parent / "related-artists.json"
    if related.exists():
        try:
            for problem in related_artists.problems(json.loads(related.read_text(encoding="utf-8"))):
                err(f"related-artists.json: {problem}")
        except ValueError as exc:
            err(f"related-artists.json: {exc}")

    if errors:
        print(f"INVALID: {path} failed validation with {len(errors)} error(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    n_sets = sum(
        len(stage.get("sets", []))
        for fest in festivals
        for day in fest.get("days", [])
        for stage in day.get("stages", []) + (day.get("afterparty") or {}).get("stages", [])
    )
    print(f"OK: {path} is valid — meta.version {version}, "
          f"{len(festivals)} festival(s), {n_sets} set(s), {len(shows)} show(s).")
    return 0


def main():
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = Path(__file__).resolve().parent.parent / "v2" / "config.json"
    return validate(path)


if __name__ == "__main__":
    sys.exit(main())
