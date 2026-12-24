#!/usr/bin/env python3
"""Each edition's lineup poster: the flier with the names on it (Dec 23, 2026).

Ezra, on Coachella 2027's Lineup: "I thought we had the poster for this?" The
festival's `posterUrl` is its key art, which the apps crop to fill cards, and
most accounts lead with a share card that has no names. The lineup poster is
another picture with another use, opened whole, so it has its own fields:
`lineupPosterUrl`, `lineupPosterWidth` and `lineupPosterHeight`. Apps that
don't know them ignore them. It belongs to one edition, never to an account:
v2/posters/lineups/<name>.jpg, with its source and the festivals it is for in
v2/posters/lineups/sources.json (two weekends may share one).

Only the festival's own poster, from its site or accounts; a press copy when it
is plainly that poster. Look at it before adding it: the names are readable, and
the year and the weekend are this edition's. A single artist's announcement is
not a lineup. When a new wave comes out, add the new poster over the old one.

  tools/lineup_posters.py --add <name> <url or file> --for <id>[,<id>]
                                    [--from <page>] [--note <words>]
  tools/lineup_posters.py           links festivals to the posters stored
  tools/lineup_posters.py --missing upcoming festivals with names out and no
                                    lineup poster (the validator lists them too)

Needs macOS `sips` for --add. Never works around a bot check.
"""
import datetime, json, pathlib, sys, tempfile, urllib.error, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import festival_posters as art

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "v2" / "config.json"
STORED = ROOT / "v2" / "posters" / "lineups"
MANIFEST = STORED / "sources.json"
BASE = art.BASE + "lineups/"
KEYS = ("lineupPosterUrl", "lineupPosterWidth", "lineupPosterHeight")
# Names are small print: larger than the key art, and never under this on the long side.
MIN_LONG, MAX_LONG, MAX_BYTES = 1200, 2500, 1_900_000


def names_out(festival: dict) -> bool:
    return bool(festival.get("lineup")) or any(st.get("sets") for d in festival.get("days") or [] for st in d.get("stages") or [])


def missing(festivals: list, today: str) -> list[str]:
    """Upcoming festivals with a lineup and no lineup poster: neither its own nor key art that is one."""
    return [f["id"] for f in festivals if f.get("endDate", "") >= today and names_out(f)
            and not f.get("lineupPosterUrl") and f.get("posterKind") != "lineup"]


def link(festivals: list, manifest: dict, stored: pathlib.Path) -> int:
    """Writes each festival's fields from the manifest; how many changed."""
    want = {}
    for name, entry in manifest.items():
        if (stored / f"{name}.jpg").exists():
            for fid in entry["festivals"]:
                want[fid] = dict(zip(KEYS, (BASE + f"{name}.jpg", entry["width"], entry["height"])))
    changed = 0
    for festival in festivals:
        new, old = want.get(festival.get("id"), {}), {k: festival[k] for k in KEYS if k in festival}
        if new != old:
            for key in KEYS:
                festival.pop(key, None)
            festival.update(new)
            changed += 1
    return changed


def store(source: str, dest: pathlib.Path) -> tuple[int, int] | str:
    with tempfile.TemporaryDirectory() as scratch:
        raw, out = f"{scratch}/raw", f"{scratch}/out.jpg"
        try:
            data = art.get(source, 60_000_000) if source.startswith("http") else pathlib.Path(source).read_bytes()
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            return f"not read ({error})"
        pathlib.Path(raw).write_bytes(data)
        size = art.size_of(raw)
        if not size:
            return "not a picture sips can read"
        if max(size) < MIN_LONG:
            return f"too small to read ({size[0]}x{size[1]})"
        for longest, quality in ((MAX_LONG, 85), (MAX_LONG, 75), (2200, 75), (2000, 72)):
            if not art.sips(raw, out, longest if max(size) > longest else None, quality):
                return "sips could not convert it"
            if pathlib.Path(out).stat().st_size <= MAX_BYTES:
                break
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(pathlib.Path(out).read_bytes())
        return art.size_of(out)


def main() -> int:
    argv = sys.argv[1:]
    config = json.loads(CONFIG.read_text())
    festivals = config["festivals"]
    today = datetime.date.today().isoformat()
    if argv[:1] == ["--missing"]:
        print("\n".join(missing(festivals, today)) or "every upcoming lineup has its poster")
        return 0
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    if argv[:1] == ["--add"]:
        option = lambda name: argv[argv.index(name) + 1] if name in argv else None
        ids = (option("--for") or "").split(",")
        unknown = [i for i in ids if i not in {f["id"] for f in festivals}]
        if len(argv) < 5 or unknown:
            print(f"--add <name> <url or file> --for <festival ids>; unknown: {unknown}", file=sys.stderr)
            return 2
        size = store(argv[2], STORED / f"{argv[1]}.jpg")
        if isinstance(size, str):
            print(f"{argv[1]}: {size}", file=sys.stderr)
            return 1
        for entry in manifest.values():
            entry["festivals"] = [i for i in entry["festivals"] if i not in ids]
        manifest = {name: entry for name, entry in manifest.items() if entry["festivals"]}
        manifest[argv[1]] = {"source": option("--from") or argv[2], "width": size[0], "height": size[1], "festivals": ids, "seen": today,
                             **({"note": option("--note")} if option("--note") else {})}
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        print(f"{argv[1]}: {size[0]}x{size[1]} for {', '.join(ids)}")
    changed = link(festivals, manifest, STORED)
    if changed:
        CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n")
    print(f"{changed} festivals changed; no lineup poster: {', '.join(missing(festivals, today)) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
