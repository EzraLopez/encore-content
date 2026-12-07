#!/usr/bin/env python3
"""Festival colours from their logos, the same rule as
tools/festival_colors.swift (read its header for the rule; keep the two in
step, and both in step with tools/artist_colors.swift, whose grouping and
scoring they share). This one runs where AppKit doesn't (the cloud routines)
and needs Pillow (`python3 -m pip install Pillow`).

    python3 tools/festival_colors.py [--only ID ...] > /tmp/festival-colours.json
    python3 tools/apply_festival_colors.py /tmp/festival-colours.json

Output: {"id": {"accentColor": "#RRGGBB" (absent when kept), "accentColor2":
"#RRGGBB", "source": "logo" | "kept" | "neutral", "sharedWith": "id"?}, ...}
"""

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

from artist_colors import chroma, from_hsl, hex_color, hsl, luminance, scaled

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "v2" / "config.json"
LOGOS = ROOT / "v2" / "logos"
SIDE = 48
K = 6


def parse_hex(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return None
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


def hue_distance(a, b):
    return min(abs(a - b), 360 - abs(a - b))


def as_brand(c, sat_floor):
    """The brand colour as it is: saturation held in [floor, 0.9], lightness
    in [0.25, 0.7]. Not darkened for white text: the apps do that."""
    h, s, l = hsl(c)
    return from_hsl(h, min(max(s, sat_floor), 0.9), min(max(l, 0.25), 0.7))


class Groups:
    """artist_colors' grouping and scoring, unchanged."""

    def __init__(self, pixels):
        n = len(pixels)
        centers = [pixels[(j * n) // K + n // (2 * K)] for j in range(K)]
        assign = [0] * n
        for _ in range(12):
            for i, p in enumerate(pixels):
                best, best_d = 0, float("inf")
                for j, c in enumerate(centers):
                    d = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2
                    if d < best_d:
                        best, best_d = j, d
                assign[i] = best
            for j in range(K):
                members = [pixels[i] for i in range(n) if assign[i] == j]
                if members:
                    m = len(members)
                    centers[j] = tuple(sum(p[ch] for p in members) / m for ch in range(3))
        share = [assign.count(j) / n for j in range(K)]

        def score(j):
            h, s, l = hsl(centers[j])
            c = s * (1 - abs(2 * l - 1))
            if 5 <= h <= 45 and s < 0.75:
                c *= 0.25
            if l > 0.85 or l < 0.08:
                c *= 0.2
            return share[j] ** 0.6 * c

        self.centers, self.share = centers, share
        self.ranked = sorted(range(K), key=lambda j: (-score(j), j))

    @property
    def has_colour(self):
        first = self.ranked[0]
        return chroma(self.centers[first]) > 0.05 and self.share[first] > 0.03

    def second(self, away_from, except_=None):
        for j in self.ranked:
            if j == except_:
                continue
            if hue_distance(hsl(self.centers[j])[0], away_from) > 25 and chroma(self.centers[j]) > 0.06 and self.share[j] > 0.04:
                return j
        return None

    def neutral(self):
        by_size = sorted(range(K), key=lambda j: (-self.share[j], j))
        darkest = min(by_size[:3], key=lambda j: luminance(self.centers[j]))
        h, _, _ = hsl(self.centers[darkest])
        # Pure black has no hue (hsl says 0, red): it leans nowhere.
        lean = 0.0 if chroma(self.centers[darkest]) < 0.02 else 1.0
        return from_hsl(h, 0.08 * lean, 0.24), from_hsl(h, 0.06 * lean, 0.12)


def colours(pixels, kept):
    """-> (accentColor or None when kept, accentColor2, source)"""
    groups = Groups(pixels)
    if kept is not None:
        other = groups.second(hsl(kept)[0]) if groups.has_colour else None
        second = as_brand(groups.centers[other], 0.3) if other is not None else scaled(kept, 0.62)
        return None, second, "kept"
    if not groups.has_colour:
        a, b = groups.neutral()
        return a, b, "neutral"
    first = groups.ranked[0]
    accent = as_brand(groups.centers[first], 0.35)
    other = groups.second(hsl(groups.centers[first])[0], first)
    second = as_brand(groups.centers[other], 0.3) if other is not None else scaled(accent, 0.62)
    return accent, second, "logo"


def area_weights(n, side):
    """Source indices and weights for each of `side` output cells over `n`."""
    out = []
    for o in range(side):
        a, b = o * n / side, (o + 1) * n / side
        cells = []
        for i in range(int(a), min(n, -int(-b // 1))):
            f = min(b, i + 1) - max(a, i)
            if f > 0:
                cells.append((i, f))
        out.append(cells)
    return out


def area_average(full, width, height, side):
    """The image averaged down to side x side by area, as the Swift tool does
    (logos are flat colour with hard edges, where resamplers disagree)."""
    xs, ys = area_weights(width, side), area_weights(height, side)
    out = []
    for wy in ys:
        for wx in xs:
            r = g = b = total = 0.0
            for y, fy in wy:
                row = y * width
                for x, fx in wx:
                    p, f = full[row + x], fx * fy
                    r += p[0] * f
                    g += p[1] * f
                    b += p[2] * f
                    total += f
            out.append((r / total, g / total, b / total))
    return out


def logo_pixels(fest, cache={}):
    from PIL import Image, ImageOps

    url = fest.get("logoUrl")
    if not url:
        return None
    name = url.rsplit("/", 1)[-1]
    if name in cache:
        return cache[name]
    local = LOGOS / name
    data = local.read_bytes() if local.exists() else urlopen(url, timeout=15).read()
    with Image.open(BytesIO(data)) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
        backdrop = Image.new("RGBA", image.size, (0, 0, 0, 255))
        backdrop.alpha_composite(image)
        rgb = backdrop.convert("RGB")
        width, height = rgb.size
        raw = rgb.tobytes()
    full = [tuple(raw[i + ch] / 255 for ch in range(3)) for i in range(0, len(raw), 3)]
    cache[name] = area_average(full, width, height, SIDE)
    return cache[name]


def site_host(fest):
    match = re.match(r"^https?://([^/]+)", (fest.get("websiteUrl") or "").strip().lower())
    if not match:
        return None
    host = match.group(1)
    return host[4:] if host.startswith("www.") else host


def families(festivals):
    """Festivals sharing a website host or a logo file are one family."""
    ids = [f["id"] for f in festivals]
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    first_with = {}
    for f in festivals:
        logo = (f.get("logoUrl") or "").rsplit("/", 1)[-1] or None
        for key in ("host:" + h if (h := site_host(f)) else None, "logo:" + logo if logo else None):
            if key is None:
                continue
            if key in first_with:
                parent[find(f["id"])] = find(first_with[key])
            else:
                first_with[key] = f["id"]
    out = {}
    for i in ids:
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", metavar="ID")
    args = parser.parse_args()
    festivals = [f for f in json.loads(CONFIG.read_text(encoding="utf-8"))["festivals"] if f.get("id")]
    by_id = {f["id"]: f for f in festivals}
    out, counts = {}, {}
    for members in families(festivals):
        members = sorted(members)
        lead = next((m for m in members if by_id[m].get("accentColor")), members[0])
        for fid in members:
            if args.only and fid not in args.only:
                continue
            own = parse_hex(by_id[fid].get("accentColor"))
            decider = fid if own is not None else lead
            kept = parse_hex(by_id[decider].get("accentColor"))
            pixels = logo_pixels(by_id[decider]) or logo_pixels(by_id[fid])
            if pixels is None:
                print(f"could not read the logo for {fid}", file=sys.stderr)
                continue
            accent, second, source = colours(pixels, kept)
            entry = {"accentColor2": hex_color(second), "source": source}
            if own is None:
                entry["accentColor"] = hex_color(accent if accent is not None else kept)
            if decider != fid:
                entry["sharedWith"] = decider
            out[fid] = dict(sorted(entry.items()))
            counts[source] = counts.get(source, 0) + 1
    print(json.dumps(dict(sorted(out.items())), indent=2, ensure_ascii=False))
    print(f"logo {counts.get('logo', 0)} · kept {counts.get('kept', 0)} · neutral {counts.get('neutral', 0)}", file=sys.stderr)


if __name__ == "__main__":
    main()
