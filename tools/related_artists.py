#!/usr/bin/env python3
"""Make v2/related-artists.json: who is like whom, and who is popular.

The apps' first open (Dec 21, 2026; Ezra: "We should first offer the most
popular artists. Then ... selecting an artists creates bubbles next to them
that are similar or related") reads this file. The apps bundle a copy, so it
works at once and with no signal, and refresh it like the catalog.

Usage:
    APPLE_MUSIC_TOKEN=... python3 tools/related_artists.py [--crawl FILE]

It asks Apple Music for each catalog artist's similar artists, then the same
for the ones the catalog doesn't have (the second hop, so a related artist
has related artists too). About two minutes. `--crawl FILE` keeps Apple's
answers in FILE and reuses the ones already there. The token is only read
from the environment (README, "Artist photos from Apple Music").

The file:
    {"version": 1,
     "photo": "https://is1-ssl.mzstatic.com/image/thumb/",
     "artists": [[name, kind, [related, ...], photo?], ...],
     "popular": {"popular": [...], "electronic": [...], "rock": [...],
                 "pop": [...], "latin": [...], "classical": [...]}}

- Artists are referred to by their place in `artists`.
- kind: e electronic, r rock, p pop and hip-hop, l Latin, c classical and
  film; two letters for an artist who is both, the first the main one ("lr",
  Maná).
- photo is there when the catalog has none for the artist, and for everyone a
  first open shows first (the popular ones and those one tap away): it opens
  before the catalog has been fetched, and the one bundled with the apps is
  old and has few. "a/b/UUID/f"
  is short for "a/v4/U0/U1/U2/UUID/f" (Apple's folders repeat the UUID's
  first six digits); one starting with "/" is used as it is, without the
  slash. "/600x600bb.jpg" goes on the end, as in the catalog's photos.
- popular lists are most popular first: (times other artists list them as
  similar + 1) x (festivals that bill them + 1,
  8 at most). Latin acts are ranked by the first part alone: few festivals
  here bill them, which says nothing about how known they are.
"""

import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from enrich_artists import norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "v2" / "related-artists.json"
PHOTO_BASE = "https://is1-ssl.mzstatic.com/image/thumb/"
API = "https://api.music.apple.com/v1/catalog/us/"
RELATED = 8          # related artists kept for each
FEW = 4              # what a pick shows, so what everyone should have
MANY = 8             # festivals past this say no more about how known someone is
POPULAR = 60         # artists in each kind's popular list
KINDS = {"e": "electronic", "r": "rock", "p": "pop", "l": "latin", "c": "classical"}

# People everyone looks for that no festival in the catalog bills.
ALSO = ["Fred again.."]

# Latin (Dec 21, 2026, Ezra's fourth genre). The catalog has few Latin acts,
# so these start the crawl: the ones he named, then the big names around them.
LATIN = [
    "Ricardo Arjona", "Maná", "Romeo Santos", "Peso Pluma", "ROSALÍA", "Rauw Alejandro", "Rata Blanca", "Bunbury",
    "Bad Bunny", "KAROL G", "Shakira", "Juanes", "Café Tacvba", "Fuerza Regida", "Aventura", "J Balvin", "Ozuna",
    "Daddy Yankee", "Feid", "Maluma", "Anuel AA", "Rels B", "Myke Towers", "Luis Miguel", "Marc Anthony", "Carlos Vives",
    "Juan Gabriel", "Enrique Iglesias", "Ricky Martin", "Alejandro Sanz", "Natalia Lafourcade", "Mon Laferte",
    "Soda Stereo", "Gustavo Cerati", "Caifanes", "Molotov", "Zoé", "Los Fabulosos Cadillacs", "Héroes del Silencio",
    "Los Enanitos Verdes", "Junior H", "Natanael Cano", "Grupo Frontera", "Christian Nodal", "Carin Leon", "Vicente Fernández",
    "Los Tigres del Norte", "Grupo Firme", "Prince Royce", "Juan Luis Guerra 4.40", "Héctor Lavoe", "Celia Cruz",
    "Selena", "Bomba Estéreo", "Calle 13", "Residente", "Tainy", "Jhayco", "Eladio Carrión", "Becky G", "Camilo",
    "Sebastián Yatra", "Reik", "Jesse & Joy", "Sin Bandera", "Eslabon Armado", "Ivan Cornejo", "Xavi",
]
# Apple's genres for them, and the ones Apple's store calls "Pop".
LATIN_GENRES = {"Latin", "Latino", "Pop Latino", "Urbano latino", "Música Mexicana", "Música tropical"}
LATIN_ROCK = {"Rock y Alternativo", "Latin Alternative & Rock"}
LATIN_KINDS = {"ROSALÍA": "l", "Bunbury": "lr", "Maná": "lr", "Héroes del Silencio": "lr", "Shakira": "l", "Rata Blanca": "lr"}

ELECTRONIC = {"Dance", "Electronic", "House", "Techno", "Trance", "Dubstep",
              "Jungle/Drum'n'bass", "Bass", "Garage", "Electronica", "Afro House", "Ambient",
              "Downtempo", "Breakbeat"}
ROCK = {"Rock", "Alternative", "Metal", "Hard Rock", "Punk", "Hardcore",
        "Indie Rock", "Death Metal/Black Metal", "Pop Punk"}
CLASSICAL = {"Soundtrack", "Classical", "Classical Crossover", "Modern Era",
             "Piano", "Minimalism", "Contemporary Era"}


def kind(genres):
    first = (genres or [""])[0]
    if first in LATIN_GENRES or first in LATIN_ROCK:
        return "lr" if first in LATIN_ROCK else "l"
    return "e" if first in ELECTRONIC else "r" if first in ROCK else "c" if first in CLASSICAL else "p"


def photo_tail(url):
    """The part of an Apple photo's address that varies; None for no photo."""
    if not url or not url.startswith(PHOTO_BASE):
        return None
    path = re.sub(r"/[^/]*$", "", url[len(PHOTO_BASE):])
    short = re.fullmatch(r"([^/]+)/v4/(..)/(..)/(..)/([0-9a-f-]{36})/(.+)", path)
    if short and short[5].startswith(short[2] + short[3] + short[4]):
        return f"{short[1]}/{short[5]}/{short[6]}"
    return "/" + path


def photo_url(tail):
    """The address `photo_tail` came from, as the apps put it back together."""
    if tail.startswith("/"):
        return f"{PHOTO_BASE}{tail[1:]}/600x600bb.jpg"
    folder, uuid, name = tail.split("/", 2)
    return f"{PHOTO_BASE}{folder}/v4/{uuid[:2]}/{uuid[2:4]}/{uuid[4:6]}/{uuid}/{name}/600x600bb.jpg"


def ask(path, token):
    request = urllib.request.Request(API + path, headers={"Authorization": "Bearer " + token})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=25) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code in (401, 403):
                raise SystemExit("Apple Music refused the token.")
            time.sleep(3 * (attempt + 1))
        except OSError:
            time.sleep(1 + attempt)
    return None


def artist(apple_id, token):
    answer = ask(f"artists/{apple_id}?views=similar-artists", token)
    if not answer or not answer.get("data"):
        return None
    data = answer["data"][0]

    def art(attributes):
        return (attributes.get("artwork") or {}).get("url", "").replace("{w}x{h}", "300x300")
    return {"name": data["attributes"]["name"], "genres": data["attributes"].get("genreNames", []),
            "art": art(data["attributes"]),
            "similar": [[r["id"], r["attributes"]["name"], art(r["attributes"])]
                        for r in data.get("views", {}).get("similar-artists", {}).get("data", [])
                        if "attributes" in r]}


def crawl(ids, known, token):
    need = [i for i in ids if i not in known]
    if need and not token:
        raise SystemExit(f"{len(need)} artists to ask for: set APPLE_MUSIC_TOKEN.")
    with ThreadPoolExecutor(12) as pool:
        for i, answer in zip(need, pool.map(lambda i: artist(i, token), need)):
            if answer:
                known[i] = answer


def plain(name):
    return re.sub(r"^the(?=.)", "", norm(name))


def billed(config):
    """{norm name: how many festivals bill them}, a b2b counting for each."""
    out = collections.Counter()
    for festival in config["festivals"]:
        names = {e["artist"] for e in festival.get("lineup") or []}
        names |= {s["artist"] for d in festival.get("days") or [] for st in d.get("stages", []) for s in st.get("sets", [])}
        out.update({norm(part) for name in names for part in re.split(r"(?i) b[234]b | vs\.? ", name)})
    return out


def build(config, crawled, scene_names, extra_ids=(), latin_ids=()):
    """The file's contents from the catalog and Apple's answers."""
    latin_ids = set(latin_ids)
    entries = config["artists"]
    spellings = collections.defaultdict(list)
    for name, entry in entries.items():
        found = re.search(r"/(\d+)(?:\?|$)", entry.get("appleMusicUrl") or "")
        if found and found[1] in crawled:
            spellings[found[1]].append(name)

    # Who is in: the catalog's artists by their own name (a billing linked to
    # one of its artists, "AOY B2B AVY", is that artist), and `extra_ids`.
    names, in_catalog, pictured = {}, set(), set()
    for i, spelled in spellings.items():
        apple = crawled[i]["name"]
        same = [s for s in spelled if plain(s) == plain(apple)]
        # Apple writes "Twenty One Pilots" where one lineup shouted it.
        names[i] = apple if not same or norm(same[0]) == norm(apple) else same[0]
        if same:
            in_catalog.add(i)
            if any(entries[s].get("imageUrl") for s in same):
                pictured.add(i)
    for i in [*extra_ids, *sorted(latin_ids)]:
        names.setdefault(i, crawled[i]["name"])

    listed = collections.Counter(s[0] for answer in crawled.values() for s in answer["similar"])
    festivals = billed(config)
    score = {i: (listed[i] + 1) * min(festivals[norm(names[i])] + 1, MANY) for i in names}

    kept = {norm(n): at for at, n in enumerate(scene_names)}

    said = {norm(n): k for n, k in LATIN_KINDS.items()}

    def sort(i):
        if norm(names[i]) in said:
            return said[norm(names[i])]
        # The hand-kept list decides (Apple calls Ludovico Einaudi "New Age").
        return "c" if norm(names[i]) in kept else kind(crawled[i]["genres"] if i in crawled else genres[i])

    # Related artists the catalog doesn't have, with a photo; one that only a
    # single artist few people know points to is left out.
    for i in list(names):
        for other, name, art in crawled[i]["similar"][:RELATED]:
            if other in names or other not in crawled or not photo_tail(art):
                continue
            if listed[other] < 2 and score[i] < 4 and i not in latin_ids:
                continue
            names[other] = name
    # The second hop: an artist others point to (or the catalog's own) left
    # with under FEW gets the rest of Apple's list, whose artists have no
    # list of their own here.
    photos, genres = {}, {}
    for i in sorted(i for i in names if i in in_catalog or listed[i] >= 3):
        short = FEW - sum(s[0] in names for s in crawled[i]["similar"][:RELATED])
        for other, name, art in crawled[i]["similar"]:
            if short > 0 and other not in names and photo_tail(art):
                names[other], photos[other], genres[other] = name, art, crawled[i]["genres"]
                short -= 1

    # One entry a name; the better known keeps it.
    order, taken = [], set()
    for i in sorted(names, key=lambda i: (i not in in_catalog, -score.get(i, 0), names[i])):
        key = plain(names[i])
        if len(key) >= 2 or i in in_catalog:
            if key not in taken:
                taken.add(key)
                order.append(i)
    place = {i: n for n, i in enumerate(order)}

    artists = []
    for i in order:
        answer = crawled.get(i, {"similar": [], "art": photos.get(i)})
        row = [names[i], sort(i), [place[s[0]] for s in answer["similar"] if s[0] in place and s[0] != i][:RELATED]]
        tail = photo_tail(answer["art"])
        if i not in pictured and tail:
            row.append(tail)
        artists.append(row)

    ranked = sorted((i for i in order if i in score), key=lambda i: (-score[i], names[i]))
    ranked = [i for i in ranked if (i in pictured or photo_tail(crawled[i]["art"])) and len(artists[place[i]][2]) >= FEW]
    # Fred again.. is among the first anyone asks for; no festival here bills him yet.
    lists = {k: [i for i in ranked if k in sort(i) and i not in extra_ids] for k in KINDS}
    lists["l"] = sorted((i for i in order if "l" in sort(i) and len(artists[place[i]][2]) >= FEW
                         and (i in pictured or photo_tail(crawled[i]["art"] if i in crawled else ""))),
                        key=lambda i: (-listed[i], i not in latin_ids, names[i]))
    for i in extra_ids:
        lists[sort(i)].insert(min(3, len(lists[sort(i)])), i)
    # Classical leads with the hand-kept list's order (scene-artists.json).
    lists["c"].sort(key=lambda i: kept.get(norm(names[i]), len(kept)))
    lists = {k: v[:POPULAR] for k, v in lists.items()}
    # Popular takes from each in turn, a Latin act every other round.
    mixed = [lists[k][n // 2 if k == "l" else n] for n in range(POPULAR) for k in ("eprl" if n % 2 else "epr")
             if (n // 2 if k == "l" else n) < len(lists[k])]
    mixed = list(dict.fromkeys(mixed))
    popular = {"popular": [place[i] for i in mixed]}
    popular.update({KINDS[k]: [place[i] for i in v] for k, v in lists.items()})
    first = {n for found in popular.values() for n in found}
    for n in sorted(first | {m for n in first for m in artists[n][2]}):
        answer = crawled.get(order[n])
        if len(artists[n]) == 3 and answer and photo_tail(answer["art"]):
            artists[n].append(photo_tail(answer["art"]))
    return {"version": 1, "photo": PHOTO_BASE, "artists": artists, "popular": popular}


def problems(data):
    """What is wrong with a related-artists file; [] when it is safe to publish."""
    if not isinstance(data, dict) or set(data) != {"version", "photo", "artists", "popular"}:
        return ["must be an object of version, photo, artists and popular"]
    out = []
    if data["version"] != 1:
        out.append("version must be 1")
    if data["photo"] != PHOTO_BASE:
        out.append(f"photo must be {PHOTO_BASE}")
    artists, seen = data["artists"], set()

    def places(where, found):
        if not isinstance(found, list) or not all(type(n) is int and 0 <= n < len(artists) for n in found):
            out.append(f"{where}: every place must be one in artists")
        elif len(set(found)) != len(found):
            out.append(f"{where}: lists an artist twice")
    if not isinstance(artists, list):
        return out + ["artists must be a list"]
    for at, row in enumerate(artists):
        if not isinstance(row, list) or len(row) not in (3, 4):
            out.append(f"artists[{at}]: must be [name, kind, related, photo?]")
            continue
        name = row[0]
        if not isinstance(name, str) or not name.strip():
            out.append(f"artists[{at}]: no name")
            continue
        if plain(name) in seen:
            out.append(f"{name!r} is listed twice")
        seen.add(plain(name))
        if re.search(r"(?i) b[234]b ", name):
            out.append(f"{name!r} is a billing, not an artist")
        if not isinstance(row[1], str) or not row[1] or set(row[1]) - set(KINDS) or len(set(row[1])) != len(row[1]):
            out.append(f"{name!r}: kind {row[1]!r}")
        places(repr(name), row[2])
        if isinstance(row[2], list) and (at in row[2] or len(row[2]) > RELATED):
            out.append(f"{name!r}: related to itself, or to more than {RELATED}")
        if len(row) == 4 and (not isinstance(row[3], str) or row[3].count("/") < 1):
            out.append(f"{name!r}: photo {row[3]!r}")
    if set(data["popular"]) != {"popular", *KINDS.values()}:
        out.append("popular must have popular, electronic, rock, pop, latin and classical")
    for key, found in data["popular"].items():
        places(f"popular.{key}", found)
        if isinstance(found, list) and len(found) < 20:
            out.append(f"popular.{key}: under 20 artists")
    return out


def main():
    parser = argparse.ArgumentParser(description="Make v2/related-artists.json from Apple Music.")
    parser.add_argument("--crawl", type=Path, help="keep Apple's answers here, and reuse them")
    options = parser.parse_args()
    token = os.environ.get("APPLE_MUSIC_TOKEN", "")
    config = json.loads((ROOT / "v2" / "config.json").read_text(encoding="utf-8"))
    scenes = json.loads((ROOT / "v2" / "scene-artists.json").read_text(encoding="utf-8"))
    kept = {"artists": {}, "also": {}}
    if options.crawl and options.crawl.exists():
        kept.update(json.loads(options.crawl.read_text(encoding="utf-8")))
    crawled, also = kept["artists"], kept["also"]
    ids = [m[1] for e in config["artists"].values() if (m := re.search(r"/(\d+)(?:\?|$)", e.get("appleMusicUrl") or ""))]
    for name in ALSO + LATIN:
        if name not in also:
            answer = ask("search?types=artists&limit=5&term=" + urllib.parse.quote(name), token) or {}
            hits = answer.get("results", {}).get("artists", {}).get("data", [])
            also.update({name: h["id"] for h in hits[::-1] if norm(h["attributes"]["name"]) == norm(name)})
    ids += also.values()
    crawl(ids, crawled, token)
    crawl(sorted({s[0] for i in ids if i in crawled for s in crawled[i]["similar"][:RELATED]}), crawled, token)
    if options.crawl:
        options.crawl.write_text(json.dumps({"artists": crawled, "also": also}, ensure_ascii=False), encoding="utf-8")
    data = build(config, crawled, scenes.get("classical", []), [also[n] for n in ALSO if also.get(n) in crawled],
                 [also[n] for n in LATIN if also.get(n) in crawled])
    missing = [n for n in LATIN if n not in also]
    if missing:
        print("not found on Apple Music:", ", ".join(missing))
    wrong = problems(data)
    if wrong:
        raise SystemExit("related-artists.json would be wrong:\n  " + "\n  ".join(wrong[:20]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    few = sum(1 for row in data["artists"] if len(row[2]) < 4)
    print(f"{len(data['artists'])} artists, {few} with under four related, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
