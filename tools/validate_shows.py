#!/usr/bin/env python3
"""Validate the hand-kept show lists (shows/*.json).

Dependency-free. Usage: python3 tools/validate_shows.py [path ...]
With no argument it checks every file in shows/. Exit code 0 means the files
are safe to publish; problems are printed to stderr and the exit code is 1.
The cityShows function (encore-android functions/curatedShows.js) reads these
files and drops any row it can't use, so a mistake here loses a show quietly:
run this before pushing.
"""

import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
ALLOWED = {"title", "date", "startTime", "venue", "venueLocation", "venueAddress", "artists", "genres", "ages", "link", "found", "organizerId"}
REQUIRED = ("title", "date", "venue", "venueLocation", "link")
MAX_SHOWS = 300
# Who puts a night on (Dec 31, 2026): an id of the apps' own directory (Core/Organizers.swift, Organizers.kt), credited only where the
# organizer's own page lists the night. An id the apps don't know shows nothing, so a misspelled one would fail silently.
ORGANIZERS = {"dwp", "insomniac", "brownies-lemonade", "space-yacht"}
# A lineup for a night at a venue (Nov 27, 2026): the acts a listing doesn't
# carry (one added after the listing was written, or a title that names none).
LINEUP_ALLOWED = {"date", "venue", "event", "artists", "note"}
MAX_LINEUP = 120
# What a source has wrong about one of its listings (Dec 24, 2026; encore-android functions/curatedShows.js parseCorrections): the
# listing's id and night, the page it was read on, and one of `notHappening` ("Cancelled": out of the lists, still opened by who
# saved it), `sameAs` (the id of the same night's right listing), `festival` (the catalog's id of the festival it is a listing of) or what it says instead.
CORRECTION_SAYS = {"setTimes", "doorsTime", "title", "startTime", "venue", "venueLocation", "venueAddress", "artists", "event", "link", "organizerId", "genres", "stages"}
# A correction of the venue or the title also says what it was (`wasVenue`, `wasTitle`): a lineup finds its night by those, and one
# written for the old words would silently stop matching (Golden Glow at "W", Dec 24, 2026: its bill was gone for an hour).
CORRECTION_WAS = {"venue": "wasVenue", "title": "wasTitle"}
CORRECTION_ALLOWED = {"id", "date", "found", "note", "notHappening", "sameAs", "festival"} | CORRECTION_SAYS | set(CORRECTION_WAS.values())

errors = []


# The file each region's list lives in (encore-android functions/curatedShows.js
# LISTS, Nov 28, 2026): the server reads shows/<name>.json for that region only,
# so a file under another name, or with another region's id, is never read.
LIST_FILES = {
    1: "san-francisco", 2: "los-angeles", 3: "seattle", 5: "miami", 6: "washington-dc",
    9: "austin", 10: "denver", 11: "chicago", 12: "detroit", 13: "boston", 14: "phoenix",
    15: "portland",
    17: "dallas-fort-worth", 20: "new-york",
    21: "las-vegas", 22: "lake-tahoe", 23: "san-diego", 24: "hawaii", 25: "sacramento", 26: "ibiza",
    # Retired Dec 19, 2026 (ids never reused): 4 atlanta, 7 toronto, 8 iowa-nebraska,
    # 16 vancouver, 18 houston, 19 san-antonio.
}


def err(path, msg):
    errors.append(f"{path}: {msg}")


def check(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        err(path, f"not readable JSON: {e}")
        return
    if not isinstance(data, dict) or not isinstance(data.get("region"), int):
        err(path, "needs an integer `region` (the city's id in showSources.js)")
        return
    if LIST_FILES.get(data["region"]) != Path(path).stem:
        err(path, f"region {data['region']} is read from shows/{LIST_FILES.get(data['region'], '(no file)')}.json, not {Path(path).name}")
    if not DATE_RE.match(str(data.get("updatedAt", ""))):
        err(path, "`updatedAt` must be YYYY-MM-DD")
    shows = data.get("shows")
    if not isinstance(shows, list):
        err(path, "`shows` must be a list")
        return
    if len(shows) > MAX_SHOWS:
        err(path, f"more than {MAX_SHOWS} shows")
    seen = set()
    for i, s in enumerate(shows):
        where = f"shows[{i}]" + (f" ({s.get('title')})" if isinstance(s, dict) else "")
        if not isinstance(s, dict):
            err(path, f"{where}: not an object")
            continue
        for k in set(s) - ALLOWED:
            err(path, f"{where}: unknown field `{k}`")
        for k in REQUIRED:
            if not isinstance(s.get(k), str) or not s[k].strip():
                err(path, f"{where}: `{k}` is required")
        d = s.get("date")
        if isinstance(d, str):
            if not DATE_RE.match(d):
                err(path, f"{where}: `date` must be YYYY-MM-DD")
            else:
                try:
                    date.fromisoformat(d)
                except ValueError:
                    err(path, f"{where}: `date` is not a real day")
        if "startTime" in s and not (isinstance(s["startTime"], str) and TIME_RE.match(s["startTime"])):
            err(path, f"{where}: `startTime` must be HH:MM (24 hour), or left out")
        for k in ("link", "found"):
            if k in s and not (isinstance(s[k], str) and s[k].startswith("https://")):
                err(path, f"{where}: `{k}` must be an https link")
        if "artists" in s and not (isinstance(s["artists"], list) and all(isinstance(a, str) and a.strip() for a in s["artists"])):
            err(path, f"{where}: `artists` must be a list of names")
        for k in ("genres", "ages", "venueAddress"):
            if k in s and not (isinstance(s[k], str) and s[k].strip()):
                err(path, f"{where}: `{k}` must be text, or left out")
        check_organizer(path, where, s)
        key = (s.get("date"), str(s.get("venue", "")).lower(), str(s.get("title", "")).lower())
        if key in seen:
            err(path, f"{where}: listed twice")
        seen.add(key)
    check_lineups(path, data.get("lineups", []))
    check_corrections(path, data.get("corrections", []))
    check_corrected_lineups(path, data.get("lineups", []), data.get("corrections", []))


def check_organizer(path, where, entry):
    if "organizerId" in entry and entry["organizerId"] not in sorted(ORGANIZERS):
        err(path, f"{where}: `organizerId` must be one of {', '.join(sorted(ORGANIZERS))}")


def check_lineups(path, lineups):
    if not isinstance(lineups, list):
        err(path, "`lineups` must be a list, or left out")
        return
    seen = set()
    for i, l in enumerate(lineups):
        where = f"lineups[{i}]" + (f" ({l.get('event') or l.get('venue')})" if isinstance(l, dict) else "")
        if not isinstance(l, dict):
            err(path, f"{where}: not an object")
            continue
        for k in set(l) - LINEUP_ALLOWED:
            err(path, f"{where}: unknown field `{k}`")
        d = l.get("date")
        if not (isinstance(d, str) and DATE_RE.match(d)):
            err(path, f"{where}: `date` must be YYYY-MM-DD")
        else:
            try:
                date.fromisoformat(d)
            except ValueError:
                err(path, f"{where}: `date` is not a real day")
        if not isinstance(l.get("venue"), str) or not l["venue"].strip():
            err(path, f"{where}: `venue` is required (as the listing spells it)")
        artists = l.get("artists")
        if not (isinstance(artists, list) and artists and all(isinstance(a, str) and a.strip() for a in artists)):
            err(path, f"{where}: `artists` must be a list of names, at least one")
        else:
            if len(artists) > MAX_LINEUP:
                err(path, f"{where}: more than {MAX_LINEUP} acts")
            folded = [a.strip().lower() for a in artists]
            for a in sorted({a for a in folded if folded.count(a) > 1}):
                err(path, f"{where}: `{a}` is listed twice")
        for k in ("event", "note"):
            if k in l and not (isinstance(l[k], str) and l[k].strip()):
                err(path, f"{where}: `{k}` must be text, or left out")
        key = (d, str(l.get("venue", "")).lower())
        if key in seen:
            err(path, f"{where}: two lineups for one night at one venue")
        seen.add(key)


def clock(value):
    return isinstance(value, str) and TIME_RE.fullmatch(value)


def valid_slot(slot):
    if not isinstance(slot, dict) or set(slot) - {"artist", "artists", "start", "end", "label"}:
        return False
    if not clock(slot.get("start")) or ("end" in slot and not clock(slot["end"])):
        return False
    if "label" in slot and not (isinstance(slot["label"], str) and slot["label"].strip()):
        return False
    if ("artist" in slot) == ("artists" in slot):
        return False
    names = slot.get("artists", [slot.get("artist")])
    return isinstance(names, list) and names and all(isinstance(n, str) and n.strip() for n in names)


def stage_problem(stages):
    """What is wrong with a correction's `stages`, or None (encore-android functions/curatedShows.js readStages, which drops them whole)."""
    if not (isinstance(stages, list) and 1 <= len(stages) <= 12):
        return "must be a list of 1 to 12 stages"
    names = set()
    for stage in stages:
        if not isinstance(stage, dict) or set(stage) - {"name", "presentedBy", "sets"}:
            return "a stage has `name`, `sets` and optional `presentedBy` only"
        name = stage.get("name")
        if not (isinstance(name, str) and name.strip()) or name.strip().lower() in names:
            return "each stage needs a name of its own"
        names.add(name.strip().lower())
        if "presentedBy" in stage and not (isinstance(stage["presentedBy"], str) and stage["presentedBy"].strip()):
            return f"`{name}`: `presentedBy` must be text, or left out"
        sets = stage.get("sets")
        if not (isinstance(sets, list) and sets):
            return f"`{name}` needs at least one set"
        for slot in sets:
            if not isinstance(slot, dict) or ("end" in slot and "start" not in slot) or not valid_slot({"start": "20:00", **slot}):
                return f"`{name}`: a set needs artist or artists, and optional start, end (HH:MM) and label"
    return None


def check_corrections(path, corrections):
    if not isinstance(corrections, list):
        err(path, "`corrections` must be a list, or left out")
        return
    seen = set()
    for i, c in enumerate(corrections):
        where = f"corrections[{i}]" + (f" ({c.get('id')})" if isinstance(c, dict) else "")
        if not isinstance(c, dict):
            err(path, f"{where}: not an object")
            continue
        for k in set(c) - CORRECTION_ALLOWED:
            err(path, f"{where}: unknown field `{k}`")
        for k in ("id", "sameAs"):
            if (k == "id" or k in c) and (not isinstance(c.get(k), int) or isinstance(c.get(k), bool)):
                err(path, f"{where}: `{k}` must be a listing's number")
        try:
            if not DATE_RE.match(str(c.get("date", ""))):
                raise ValueError
            date.fromisoformat(c["date"])
        except ValueError:
            err(path, f"{where}: `date` must be a real day, YYYY-MM-DD")
        for k in ("found", "link"):
            if (k == "found" or k in c) and not (isinstance(c.get(k), str) and c[k].startswith("https://")):
                err(path, f"{where}: `{k}` must be an https link" + (" to the page that says so" if k == "found" else ""))
        if "doorsTime" in c and not clock(c["doorsTime"]):
            err(path, f"{where}: doorsTime must be HH:MM (24 hour)")
        if "setTimes" in c:
            slots = c["setTimes"]
            if not isinstance(slots, list) or not all(valid_slot(slot) for slot in slots):
                err(path, f"{where}: setTimes needs artist or artists, start and optional end (HH:MM) and label")
        if "stages" in c:
            problem = stage_problem(c["stages"])
            if problem:
                err(path, f"{where}: `stages`: {problem}")
            for k in ("artists", "setTimes"):
                if k in c:
                    err(path, f"{where}: `{k}` comes from `stages`; leave it out")
        if "startTime" in c and not (isinstance(c["startTime"], str) and TIME_RE.match(c["startTime"])):
            err(path, f"{where}: `startTime` must be HH:MM (24 hour)")
        for k in ("notHappening", "festival", "note", "title", "venue", "venueLocation", "venueAddress", "event", "genres"):
            if k in c and not (isinstance(c[k], str) and c[k].strip()):
                err(path, f"{where}: `{k}` must be text, or left out")
        if "artists" in c and not (isinstance(c["artists"], list) and all(isinstance(a, str) and a.strip() for a in c["artists"])):
            err(path, f"{where}: `artists` must be a list of names (empty when nobody is named)")
        check_organizer(path, where, c)
        kinds = ("notHappening" in c) + ("sameAs" in c) + ("festival" in c) + bool(set(c) & CORRECTION_SAYS)
        if kinds != 1:
            err(path, f"{where}: needs one of `notHappening`, `sameAs`, `festival` or what is right instead")
        if c.get("sameAs") is not None and c.get("sameAs") == c.get("id"):
            err(path, f"{where}: `sameAs` is itself")
        key = (c.get("id"), c.get("date"))
        if key in seen:
            err(path, f"{where}: corrected twice")
        seen.add(key)


def words(text):
    """Letters and digits alone, as the server's venueKey compares a venue."""
    plain = unicodedata.normalize("NFKD", str(text or ""))
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in plain if not unicodedata.combining(c)).lower())


def check_corrected_lineups(path, lineups, corrections):
    """No lineup may be written for the words a correction takes away."""
    for i, c in enumerate(corrections if isinstance(corrections, list) else []):
        if not isinstance(c, dict):
            continue
        where = f"corrections[{i}] ({c.get('id')})"
        for field, was in CORRECTION_WAS.items():
            if field not in c:
                if was in c:
                    err(path, f"{where}: `{was}` without a corrected `{field}`")
                continue
            if not isinstance(c.get(was), str) or not c[was].strip():
                err(path, f"{where}: a corrected `{field}` needs `{was}`, as the listing says it, to check the lineups against")
                continue
            old, new = words(c[was]), words(c[field])
            for n, l in enumerate(lineups if isinstance(lineups, list) else []):
                if not isinstance(l, dict) or l.get("date") != c.get("date"):
                    continue
                said = words(l.get("venue" if field == "venue" else "event"))
                if said and said == old and said != new:
                    err(path, f"{where}: lineups[{n}] is written for `{l.get('venue' if field == 'venue' else 'event')}`, which this makes `{c[field]}`; change it too")


def main():
    root = Path(__file__).resolve().parent.parent
    paths = sys.argv[1:] or sorted(str(p) for p in (root / "shows").glob("*.json"))
    if not paths:
        print("no show lists found", file=sys.stderr)
        return 1
    for p in paths:
        check(p)
    for e in errors:
        print(e, file=sys.stderr)
    if not errors:
        print(f"ok: {len(paths)} list(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
