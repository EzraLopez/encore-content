#!/usr/bin/env python3
"""Refresh v2/followed-artists.json: the artists people follow in Encore that
the catalog's lineups don't name (Dec 6, 2026; Ezra asked "Is our artist
catalog as good as it can be?" after "Fred again" found nothing).

The `artistDemand` Cloud Function keeps, per followed artist, the name and how
many people follow them, never who (encore-android functions/index.js). This
reads that collection and writes the names with at least one follower, most
followed first, so `tools/enrich_artists.py` gives them a photo, links and
colours like any festival artist and their pages fill in for everyone.

Reads Firestore with the Firebase CLI's sign-in on this Mac, or a bearer token
in FIRESTORE_TOKEN (the cloud routines' read-only service account). Writes
nothing else.

Usage: python3 tools/followed_artists.py
"""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "v2" / "followed-artists.json"
URL = "https://firestore.googleapis.com/v1/projects/encore-ca65a/databases/(default)/documents/artistDemand?pageSize=300"


def token() -> str:
    if os.environ.get("FIRESTORE_TOKEN"):
        return os.environ["FIRESTORE_TOKEN"]
    subprocess.run(["npx", "--yes", "firebase-tools@15", "projects:list"], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    path = os.path.expanduser("~/.config/configstore/firebase-tools.json")
    with open(path) as f:
        return json.load(f)["tokens"]["access_token"]


def followed(documents):
    """[name] with at least one follower, most followed first, then A to Z."""
    out = []
    for doc in documents:
        fields = doc.get("fields", {})
        name = fields.get("name", {}).get("stringValue", "").strip()
        count = int(fields.get("followers", {}).get("integerValue", "0") or 0)
        if name and count > 0:
            out.append((count, name))
    return [name for _, name in sorted(out, key=lambda x: (-x[0], x[1].lower()))]


def main() -> int:
    docs, page = [], None
    auth = {"Authorization": f"Bearer {token()}"}
    while True:
        url = URL + (f"&pageToken={page}" if page else "")
        with urllib.request.urlopen(urllib.request.Request(url, headers=auth)) as r:
            body = json.load(r)
        docs += body.get("documents", [])
        page = body.get("nextPageToken")
        if not page:
            break
    names = followed(docs)
    OUT.write_text(json.dumps(names, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(names)} followed artists -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
