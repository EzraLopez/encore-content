#!/usr/bin/env python3
"""Each festival's logo: its Instagram profile picture (Dec 5, 2026).

Ezra chose "Logo replaces date": a festival's card leads with its logo the
way a show's card leads with the artist's face. The picture comes from
Meta's official Business Discovery API (the same token and Instagram account
as tools/watch_instagram.py: ~/.config/katla/meta-token and ig-user-id); it
is never scraped. Each logo is stored once per Instagram account as a 256 px
JPEG in v2/logos/<username>.jpg (JPEG, never HEIC), and every festival whose
instagramUrl names that account gets `logoUrl` pointing at it.

  tools/festival_logos.py            add logos only for festivals without one
  tools/festival_logos.py --refresh  fetch every logo again
  tools/festival_logos.py --offline  no token, no network: link festivals to
                                     logos already stored for their account and
                                     list accounts still missing one (the cloud
                                     routines run this; Dec 6, 2026)

Each account also gets a 1024 px copy in v2/logos/large/<username>.jpg (Dec 19,
2026: a festival's page leads with its logo, large, and 256 px went soft; the
Instagram source is 1080 px). The apps derive its address from logoUrl
(encore-contract festival-hero.json) and fall back to the 256 px one.

  tools/festival_logos.py --large    fetch the large copy for accounts that
                                     have a logo but no large one yet

A festival with no instagramUrl, or an account Business Discovery can't read
(a personal account), keeps no logoUrl and its card keeps the date badge.
The token is read from the file and never printed.
"""
import json, pathlib, re, subprocess, sys, tempfile, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "v2" / "config.json"
LOGOS = ROOT / "v2" / "logos"
LARGE = LOGOS / "large"
BASE = "https://raw.githubusercontent.com/EzraLopez/encore-content/main/v2/logos/"
GRAPH = "https://graph.facebook.com/v21.0"


# Made by hand (Dec 22, 2026), because the account's picture is a photo, a flier or a circle on white and the apps now
# fill a whole square with it: the festival's own logo from its own site, on its own colour. --refresh leaves them.
# themidwaysf (Dec 31, 2026) is Fresh Start x Teletech's flier, not the venue's picture: Ezra wants the poster in My Sets, and
# Android up to 440 draws a logo or the date there, never posterUrl. Another Midway festival needs its own picture first.
BY_HAND = {"breakaway", "coachella", "decadencenye", "dkmntl", "portolafestival", "themidwaysf", "zhu"}


def picture(username: str, token: str, me: str) -> str | None:
    q = urllib.parse.urlencode({"fields": f"business_discovery.username({username}){{profile_picture_url}}",
                                "access_token": token})
    try:
        payload = json.load(urllib.request.urlopen(f"{GRAPH}/{me}?{q}", timeout=20))
    except urllib.error.HTTPError as error:
        print(f"{username}: Instagram said {error.code}", file=sys.stderr)
        return None
    return payload.get("business_discovery", {}).get("profile_picture_url")


def main() -> int:
    refresh = "--refresh" in sys.argv
    large_only = "--large" in sys.argv
    offline = "--offline" in sys.argv
    token = me = ""
    if not offline:
        home = pathlib.Path.home() / ".config" / "katla"
        token, me = (home / "meta-token").read_text().strip(), (home / "ig-user-id").read_text().strip()
    config = json.loads(CONFIG.read_text())
    LOGOS.mkdir(parents=True, exist_ok=True)
    LARGE.mkdir(parents=True, exist_ok=True)
    fetched: dict[str, bool] = {}
    changed = 0
    for festival in config["festivals"]:
        match = re.search(r"instagram\.com/([A-Za-z0-9._]+)", festival.get("instagramUrl") or "")
        if not match:
            continue
        user = match.group(1).lower()
        path = LOGOS / f"{user}.jpg"
        if user not in fetched:
            large = LARGE / path.name
            keep = not refresh or user in BY_HAND
            fetched[user] = path.exists() and keep
            wants_large = not large.exists() or not keep
            if (not fetched[user] or (large_only and wants_large)) and not offline:
                url = picture(user, token, me)
                if url:
                    with tempfile.NamedTemporaryFile(suffix=".img") as raw:
                        raw.write(urllib.request.urlopen(url, timeout=30).read())
                        raw.flush()
                        done = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85",
                                               "-Z", "256", raw.name, "--out", str(path)], capture_output=True)
                        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85",
                                        "-Z", "1024", raw.name, "--out", str(large)], capture_output=True)
                    fetched[user] = done.returncode == 0
        if fetched[user] and festival.get("logoUrl") != BASE + path.name:
            festival["logoUrl"] = BASE + path.name
            changed += 1
    if changed:
        CONFIG.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n")
    print(f"{changed} festivals gained or changed a logo; {sum(fetched.values())} accounts have one")
    missing = sorted(user for user, has in fetched.items() if not has)
    if missing:
        print("No logo yet (run tools/festival_logos.py on the Mac): " + ", ".join("@" + u for u in missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
