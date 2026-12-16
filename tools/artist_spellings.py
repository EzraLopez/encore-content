#!/usr/bin/env python3
"""One spelling per artist across the catalog (Dec 16, 2026).

Ezra searched "Oskar" and Search listed "Oskar Med K" (Electric Forest's
lineup) and "oskar med k" (Portola's) as two artists. The apps now treat
names that differ only by case, punctuation or accents as one artist
(encore-contract artist-identity: artistFollowKey), and the catalog keeps one
spelling for each so every screen shows the same name.

The rule: the spelling the catalog's lineups and sets use most wins; on a
tie, the one that is a key of the `artists` map; then one that isn't all
capitals; then the first seen. A billing's extra in brackets ("(DJ Set)") is
kept as it was; only the name before it changes.

Holds: an upcoming festival with no set times yet keeps the spellings listed
in tools/spelling_holds.json. Respelling its lineup would make the app
versions on testers' phones say "Lineup updated" to everyone going (they
compare the lineup letter for letter; the apps and the server that ignore
spelling, encore-contract untimed-lineup-changed, came the same day). A
held festival is respelled once it has set times (that publish notifies
anyway) or has ended, by `--write`; drop the holds file once the apps with
untimedLineupChanged are on every tester's phone.

  python3 tools/artist_spellings.py            what would change
  python3 tools/artist_spellings.py --write    change v2/config.json and the holds

tools/validate_config.py fails on two spellings of one artist (outside the
holds), naming this tool.
"""
import collections
import datetime
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "v2" / "config.json"
HOLDS = Path(__file__).resolve().parent / "spelling_holds.json"


def core(billing):
    """The name before a billing's extra in brackets ("Disclosure (DJ Set)" → "Disclosure")."""
    return billing.split(" (")[0].strip()


def artist_key(billing):
    """The apps' artistFollowKey: brackets, accents, case and anything but letters and digits go."""
    text = unicodedata.normalize("NFKD", core(billing))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return "".join(ch for ch in text if ch.isalnum())


def entries(config):
    """Every lineup entry and set, with its festival: (festival, entry)."""
    for fest in config.get("festivals", []):
        if not isinstance(fest, dict):
            continue
        for entry in fest.get("lineup", []) or []:
            if isinstance(entry, dict) and isinstance(entry.get("artist"), str):
                yield fest, entry
        for day in fest.get("days", []) or []:
            stages = (day.get("stages", []) or []) + ((day.get("afterparty") or {}).get("stages", []) or [])
            for stage in stages:
                for s in stage.get("sets", []) or []:
                    if isinstance(s, dict) and isinstance(s.get("artist"), str):
                        yield fest, s


def spellings(config):
    """{key: Counter of spellings}, in catalog order."""
    found = collections.defaultdict(collections.Counter)
    for _, entry in entries(config):
        key = artist_key(entry["artist"])
        if key:
            found[key][core(entry["artist"])] += 1
    return found


def canonical(counts, map_keys):
    """The spelling that wins (the module's rule)."""
    best = max(counts.values())
    tied = [name for name, n in counts.items() if n == best]
    if len(tied) > 1:
        keyed = [name for name in tied if name in map_keys]
        tied = keyed if keyed else tied
    if len(tied) > 1:
        mixed = [name for name in tied if name != name.upper()]
        tied = mixed if mixed else tied
    return tied[0]


def load_holds():
    if not HOLDS.exists():
        return {}
    return {fid: set(names) for fid, names in json.loads(HOLDS.read_text(encoding="utf-8")).get("holds", {}).items()}


def held(fest, today):
    """An upcoming festival with no set times: respelling it would notify."""
    return not fest.get("days") and str(fest.get("endDate", "")) >= today


def plan(config, holds, today):
    """(changes, holds left): changes are (festival id, entry, new billing)."""
    map_keys = set(config.get("artists", {}) or {})
    winners = {key: canonical(counts, map_keys) for key, counts in spellings(config).items() if len(counts) > 1}
    changes, left = [], collections.defaultdict(set)
    for fest, entry in entries(config):
        name = core(entry["artist"])
        win = winners.get(artist_key(entry["artist"]))
        if not win or name == win:
            continue
        if name in holds.get(fest.get("id"), set()) and held(fest, today):
            left[fest["id"]].add(name)
            continue
        changes.append((fest.get("id"), entry, win + entry["artist"][len(entry["artist"].split(" (")[0]):]))
    return changes, left


def main(argv):
    write = "--write" in argv
    today = datetime.date.today().isoformat()
    raw = CONFIG.read_text(encoding="utf-8")
    config = json.loads(raw)
    changes, left = plan(config, load_holds(), today)
    for fid, entry, new in changes:
        print(f"{fid}: {entry['artist']!r} -> {new!r}")
    print(f"{len(changes)} billing(s) to respell; {sum(len(v) for v in left.values())} held in {len(left)} festival(s).")
    if not write:
        return 0
    for _, entry, new in changes:
        entry["artist"] = new
    CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if HOLDS.exists():
        data = json.loads(HOLDS.read_text(encoding="utf-8"))
        data["holds"] = {fid: sorted(names) for fid, names in sorted(left.items())}
        HOLDS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Written. Bump meta.version and run tools/validate_config.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
