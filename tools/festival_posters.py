#!/usr/bin/env python3
"""Each festival's poster or key art (Dec 19, 2026).

Ezra: "I would actually prefer if we use festivals logos or posters
everywhere". The logo (tools/festival_logos.py) is the square Instagram
picture; the poster is the festival's own key art, the picture its website
leads with. It is stored once per Instagram account, the same id scheme as the
logos: v2/posters/<username>.jpg (JPEG, sRGB, 1200-2000 px on the long side,
quality about 85, under about 600 KB; never HEIC or WebP). Every festival
whose instagramUrl names that account gets `posterUrl`, `posterWidth` and
`posterHeight`.

Where a poster comes from, in order, first one that passes:
  1. the festival website's og:image, og:image:secure_url, twitter:image and
     image_src (each of the account's websiteUrls);
  2. hero pictures on that page whose address names a poster, line-up, key art,
     hero or banner (img src/srcset/data-src and CSS background-image);
  3. the account's own Instagram posts whose caption names a poster or line-up,
     read through Meta's official Business Discovery API with the watcher's
     token (~/.config/katla/meta-token); never scraped.
A candidate passes when it is at least 1200 px on its long side, is no
thinner than 1:2.5 (a web banner strip) and is not a plain logo (a flat picture that compresses to almost nothing). A page behind a
bot check is skipped, never worked around. Pictures a person looked at and
turned down (a logo the test missed, someone else's brand) are listed under
"rejected" in v2/posters/sources.json so no run picks them again; the same
file records each stored poster's source address.

A poster that shows one edition's dates or year carries that year in its
sources.json entry ("year": 2027, added by hand after looking at it); only
festivals starting that year get it, the others keep the logo. A poster with
no dates on it has no year and goes on every edition. A run that stores a new
picture for the account drops the year: look at the new one and set it again.

What a poster shows (Dec 21, 2026; Ezra on Coachella's: "the flier doesn't
look right. It doesn't have the lineup"): its sources.json entry carries
"kind": "lineup" when artist names are on it (a lineup flier) and "art" when
it is key art or a photo with no lineup, set by hand after looking at it, like
the year. Festivals get it as `posterKind`; the apps open the poster as the
flier from the festival's logo only when it is "lineup". A run that stores a
new picture drops the kind; until someone looks, the picture counts as "art"
and the run names the account.

  tools/festival_posters.py              fetch posters for accounts without one
  tools/festival_posters.py --refresh    fetch every poster again
  tools/festival_posters.py --offline    no network: link festivals to posters
                                         already stored (cloud routines)
  tools/festival_posters.py --only a,b   only these accounts
  tools/festival_posters.py --reject <username> <url>
                                         turn a picture down; then run again
                                         with --only <username> --refresh

Needs macOS `sips` for converting and resizing (no Python image library).
Requests carry a generic User-Agent and nothing else about who is asking.
"""
import html, json, pathlib, re, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "v2" / "config.json"
POSTERS = ROOT / "v2" / "posters"
MANIFEST = POSTERS / "sources.json"
BASE = "https://raw.githubusercontent.com/EzraLopez/encore-content/main/v2/posters/"
GRAPH = "https://graph.facebook.com/v21.0"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
SRGB = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"
MIN_LONG, MAX_LONG, MAX_BYTES = 1200, 2000, 600_000
# A 400 px JPEG of a flat logo on a plain ground is a few KB; key art is tens.
FLAT_BYTES = 14_000
HERO = re.compile(r"poster|line-?up|key-?art|keyvisual|key-visual|hero|banner|header|artwork|admat", re.I)
POSTER_KEYS = ("posterUrl", "posterWidth", "posterHeight", "posterKind")
CAPTION = re.compile(r"\bposter\b|\bline-?up\b|\bphase\b|\bkey art\b", re.I)
BOT_CHECK = re.compile(r"cf-chl|just a moment|captcha|attention required|access denied|verify you are human", re.I)


def get(url: str, limit: int = 30_000_000) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read(limit)


def page_candidates(site: str) -> list[str]:
    """Picture addresses on a festival's home page, best first."""
    try:
        text = get(site, 5_000_000).decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
        print(f"  {site}: {error}", file=sys.stderr)
        return []
    if BOT_CHECK.search(text[:20_000]) and len(text) < 60_000:
        print(f"  {site}: behind a bot check, skipped", file=sys.stderr)
        return []
    found: list[str] = []
    for tag in re.findall(r"<meta\b[^>]*>", text, re.I):
        key = re.search(r"(?:property|name)\s*=\s*[\"']([^\"']+)", tag, re.I)
        value = re.search(r"content\s*=\s*[\"']([^\"']+)", tag, re.I)
        if key and value and key.group(1).lower() in ("og:image", "og:image:url", "og:image:secure_url",
                                                        "twitter:image", "twitter:image:src"):
            found.append(value.group(1))
    found += re.findall(r"<link\b[^>]*rel\s*=\s*[\"']image_src[\"'][^>]*href\s*=\s*[\"']([^\"']+)", text, re.I)
    heroes: list[str] = []
    for attr in re.findall(r"(?:src|data-src|data-lazy-src|srcset|data-srcset)\s*=\s*[\"']([^\"']+)", text, re.I):
        # The widest entry of a srcset.
        parts = [p.strip().split(" ")[0] for p in attr.split(",") if p.strip()]
        if parts:
            heroes.append(parts[-1])
    heroes += re.findall(r"background(?:-image)?\s*:\s*url\(\s*[\"']?([^\"')]+)", text, re.I)
    found += [h for h in heroes if HERO.search(h) and re.search(r"\.(jpe?g|png|webp|avif)(\?|$)", h, re.I)]
    seen, out = set(), []
    for url in found:
        url = urllib.parse.urljoin(site, html.unescape(url.strip()))
        if url.startswith("http") and url not in seen and not url.lower().endswith((".svg", ".gif")):
            seen.add(url)
            out.append(url)
    return out


def instagram_candidates(user: str, token: str, me: str) -> list[str]:
    fields = f"business_discovery.username({user}){{media.limit(60){{media_type,media_url,caption,children{{media_type,media_url}}}}}}"
    query = urllib.parse.urlencode({"fields": fields, "access_token": token})
    try:
        payload = json.load(urllib.request.urlopen(f"{GRAPH}/{me}?{query}", timeout=25))
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f"  @{user}: Instagram said {getattr(error, 'code', error)}", file=sys.stderr)
        return []
    out = []
    for post in payload.get("business_discovery", {}).get("media", {}).get("data", []):
        if not CAPTION.search(post.get("caption") or ""):
            continue
        if post.get("media_type") == "IMAGE" and post.get("media_url"):
            out.append(post["media_url"])
        for child in (post.get("children") or {}).get("data", [])[:1]:
            if child.get("media_type") == "IMAGE" and child.get("media_url"):
                out.append(child["media_url"])
    return out


def size_of(path: str) -> tuple[int, int] | None:
    done = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], capture_output=True, text=True)
    w = re.search(r"pixelWidth: (\d+)", done.stdout)
    h = re.search(r"pixelHeight: (\d+)", done.stdout)
    return (int(w.group(1)), int(h.group(1))) if w and h else None


def sips(source: str, out: str, longest: int | None, quality: int) -> bool:
    args = ["sips", "-m", SRGB, "-s", "format", "jpeg", "-s", "formatOptions", str(quality)]
    if longest:
        args += ["-Z", str(longest)]
    return subprocess.run(args + [source, "--out", out], capture_output=True).returncode == 0


def flat(path: str, scratch: str) -> bool:
    """A plain logo or a single colour: tiny once made a 400 px JPEG."""
    small = f"{scratch}/flat.jpg"
    return not sips(path, small, 400, 85) or pathlib.Path(small).stat().st_size < FLAT_BYTES


def store(url: str, dest: pathlib.Path, scratch: str) -> tuple[int, int] | str:
    """Download, check and store one candidate; its size, or why it failed."""
    try:
        data = get(url)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
        return f"download failed ({error})"
    raw = f"{scratch}/raw"
    pathlib.Path(raw).write_bytes(data)
    dims = size_of(raw)
    if not dims:
        return "not a picture sips can read"
    if max(dims) < MIN_LONG:
        return f"too small ({dims[0]}x{dims[1]})"
    if max(dims) > 2.5 * min(dims):
        return f"a strip, not a poster ({dims[0]}x{dims[1]})"
    if flat(raw, scratch):
        return "a plain logo or flat graphic"
    out = f"{scratch}/out.jpg"
    for longest, quality in ((MAX_LONG, 85), (MAX_LONG, 78), (1600, 80), (1400, 75), (MIN_LONG, 72)):
        if not sips(raw, out, longest if max(dims) > longest else None, quality):
            return "sips could not convert it"
        if pathlib.Path(out).stat().st_size <= MAX_BYTES:
            break
    final = size_of(out)
    if not final or max(final) < MIN_LONG:
        return "too small after conversion"
    dest.write_bytes(pathlib.Path(out).read_bytes())
    return final


def poster_fields(festival: dict, manifest: dict, posters_dir: pathlib.Path) -> dict:
    """The poster fields a festival should carry: its account's stored poster,
    unless that poster names a year (`"year"` in its sources.json entry) and
    the festival is another year's edition. A dated poster on another edition
    shows the wrong dates (Dec 20, 2026: every 2026 edition carried its
    account's 2027 poster); an undated one is the brand's and fits them all."""
    match = re.search(r"instagram\.com/([A-Za-z0-9._]+)", festival.get("instagramUrl") or "")
    # A promoted listing belongs to one edition, even if its venue hosts several events.
    if festival.get("id") in manifest["posters"]:
        user = festival["id"]
    elif match:
        user = match.group(1).lower()
    else:
        return {}
    entry = manifest["posters"].get(user)
    if not entry or not (posters_dir / f"{user}.jpg").exists():
        return {}
    if entry.get("year") and str(festival.get("startDate", ""))[:4] != str(entry["year"]):
        return {}
    return {"posterUrl": BASE + f"{user}.jpg", "posterWidth": entry["width"], "posterHeight": entry["height"],
            "posterKind": entry.get("kind", "art")}


def main() -> int:
    argv = sys.argv[1:]
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"posters": {}, "rejected": {}}
    if argv[:1] == ["--reject"] and len(argv) == 3:
        manifest["rejected"].setdefault(argv[1].lower(), [])
        if argv[2] not in manifest["rejected"][argv[1].lower()]:
            manifest["rejected"][argv[1].lower()].append(argv[2])
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        return 0
    refresh, offline = "--refresh" in argv, "--offline" in argv
    only = set(argv[argv.index("--only") + 1].lower().split(",")) if "--only" in argv else None
    token = me = ""
    home = pathlib.Path.home() / ".config" / "katla"
    if not offline and (home / "meta-token").exists():
        token, me = (home / "meta-token").read_text().strip(), (home / "ig-user-id").read_text().strip()
    config = json.loads(CONFIG.read_text())
    POSTERS.mkdir(parents=True, exist_ok=True)

    sites: dict[str, list[str]] = {}
    for festival in config["festivals"]:
        match = re.search(r"instagram\.com/([A-Za-z0-9._]+)", festival.get("instagramUrl") or "")
        if match:
            site = festival.get("websiteUrl")
            sites.setdefault(match.group(1).lower(), [])
            if site and site.rstrip("/") not in [s.rstrip("/") for s in sites[match.group(1).lower()]]:
                sites[match.group(1).lower()].append(site)

    with tempfile.TemporaryDirectory() as scratch:
        for user, urls in sites.items():
            dest = POSTERS / f"{user}.jpg"
            if offline or (only is not None and user not in only) or (dest.exists() and not refresh):
                continue
            print(f"@{user}")
            rejected = set(manifest["rejected"].get(user, []))
            candidates = [c for site in urls for c in page_candidates(site)]
            if token:
                candidates += instagram_candidates(user, token, me)
            for url in dict.fromkeys(candidates):
                if url in rejected:
                    continue
                result = store(url, dest, scratch)
                if isinstance(result, tuple):
                    manifest["posters"][user] = {"source": url, "width": result[0], "height": result[1]}
                    print(f"  stored {result[0]}x{result[1]} from {url}")
                    break
                print(f"  {url[:110]}: {result}")
            else:
                if dest.exists() and refresh:
                    dest.unlink()
                manifest["posters"].pop(user, None)
                print("  nothing good found")

    changed = 0
    for festival in config["festivals"]:
        want = poster_fields(festival, manifest, POSTERS)
        have = {k: festival[k] for k in POSTER_KEYS if k in festival}
        if want != have:
            for key in POSTER_KEYS:
                festival.pop(key, None)
            festival.update(want)
            changed += 1
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    if changed:
        CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n")
    stored = sum(1 for user in sites if user in manifest["posters"])
    print(f"{changed} festivals gained, changed or lost a poster; {stored} of {len(sites)} accounts have one")
    missing = sorted(user for user in sites if user not in manifest["posters"])
    if missing:
        print("No poster: " + ", ".join("@" + u for u in missing))
    unseen = sorted(user for user in sites if user in manifest["posters"] and "kind" not in manifest["posters"][user])
    if unseen:
        print("Look at these and set \"kind\" (lineup or art) in sources.json: " + ", ".join("@" + u for u in unseen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
