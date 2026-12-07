#!/usr/bin/env python3
"""Festival colours from their logos, the same rule as
tools/festival_colors.swift (read its header for the rule; keep the two in
step, and both in step with tools/artist_colors.swift, whose grouping and
scoring they share). This one runs where AppKit doesn't (the cloud routines)
and needs Pillow (`python3 -m pip install Pillow`).

    python3 tools/festival_colors.py [--only ID ...] > /tmp/festival-colours.json
    python3 tools/apply_festival_colors.py /tmp/festival-colours.json

Output: {"id": {"accentColor": "#RRGGBB" (absent when kept), "accentColor2":
"#RRGGBB", "source": "logo" | "kept" | "neutral", "sharedWith": "id"?,
"yieldedTo": "id"?}, ...}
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
        """The telling group furthest in hue from `away_from`, at least 25
        degrees away (ties to the better score), skipping `except_`."""
        best, best_distance = None, 25.0
        for j in self.ranked:
            if j == except_ or not (chroma(self.centers[j]) > 0.06 and self.share[j] > 0.04):
                continue
            d = hue_distance(hsl(self.centers[j])[0], away_from)
            if d > best_distance:
                best, best_distance = j, d
        return best

    @property
    def coloured(self):
        """Groups with colour enough to be an accent, best first."""
        return [j for j in self.ranked if chroma(self.centers[j]) > 0.05 and self.share[j] > 0.03]

    def neutral(self):
        by_size = sorted(range(K), key=lambda j: (-self.share[j], j))
        darkest = min(by_size[:3], key=lambda j: luminance(self.centers[j]))
        h, _, _ = hsl(self.centers[darkest])
        # Pure black has no hue (hsl says 0, red): it leans nowhere.
        lean = 0.0 if chroma(self.centers[darkest]) < 0.02 else 1.0
        return from_hsl(h, 0.08 * lean, 0.24), from_hsl(h, 0.06 * lean, 0.12)


def lab(c):
    """CIE L*a*b* (D65), as tools/validate_config.py measures the duplicate rule."""
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(v) for v in c)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def clashes(p, q):
    """True when the validator would refuse the two as one colour on two
    events (measured on the '#RRGGBB' written out)."""
    a, b = lab(parse_hex(hex_color(p))), lab(parse_hex(hex_color(q)))
    distance = sum((m - n) ** 2 for m, n in zip(a, b)) ** 0.5
    neutral = (a[1] ** 2 + a[2] ** 2) ** 0.5 < 10 and (b[1] ** 2 + b[2] ** 2) ** 0.5 < 10
    return distance < 3 and not neutral


def colours(pixels, kept, clashing=lambda c: None):
    """-> (accentColor or None when kept, accentColor2, source, gave way to)"""
    groups = Groups(pixels)
    if kept is not None:
        other = groups.second(hsl(kept)[0]) if groups.has_colour else None
        second = as_brand(groups.centers[other], 0.3) if other is not None else scaled(kept, 0.62)
        return None, second, "kept", None
    gave_way = None
    if groups.has_colour:
        for j in groups.coloured:
            accent = as_brand(groups.centers[j], 0.35)
            other_id = clashing(accent)
            if other_id is not None:
                gave_way = gave_way or other_id
                continue
            other = groups.second(hsl(groups.centers[j])[0], j)
            second = as_brand(groups.centers[other], 0.3) if other is not None else scaled(accent, 0.62)
            return accent, second, "logo", gave_way
    a, b = groups.neutral()
    return a, b, "neutral", gave_way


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
    groups = sorted((sorted(m) for m in families(festivals)), key=lambda m: m[0])
    family_of = {fid: members[0] for members in groups for fid in members}
    # Every accent placed so far, with its family (rule step 8).
    placed = [(fid, family_of[fid], parse_hex(by_id[fid]["accentColor"]))
              for fid in sorted(by_id) if parse_hex(by_id[fid].get("accentColor")) is not None]

    def clashing(family):
        return lambda c: next((pid for pid, fam, colour in placed if fam != family and clashes(colour, c)), None)

    out, counts = {}, {}
    for members in groups:
        family = members[0]
        lead = next((m for m in members if by_id[m].get("accentColor")), members[0])
        lead_result = None
        for fid in members:
            own = parse_hex(by_id[fid].get("accentColor"))
            decider = fid if own is not None else lead
            kept = parse_hex(by_id[decider].get("accentColor"))
            pixels = logo_pixels(by_id[decider]) or logo_pixels(by_id[fid])
            if pixels is None:
                print(f"could not read the logo for {fid}", file=sys.stderr)
                continue
            if decider == lead and lead_result is not None:
                result = lead_result
            else:
                result = colours(pixels, kept, clashing(family))
                if decider == lead:
                    lead_result = result
                if result[0] is not None:
                    placed.append((fid, family, result[0]))
            accent, second, source, gave_way = result
            if args.only and fid not in args.only:
                continue
            entry = {"accentColor2": hex_color(second), "source": source}
            if own is None:
                entry["accentColor"] = hex_color(accent if accent is not None else kept)
            if decider != fid:
                entry["sharedWith"] = decider
            if gave_way:
                entry["yieldedTo"] = gave_way
            out[fid] = dict(sorted(entry.items()))
            counts[source] = counts.get(source, 0) + 1
    print(json.dumps(dict(sorted(out.items())), indent=2, ensure_ascii=False))
    print(f"logo {counts.get('logo', 0)} · kept {counts.get('kept', 0)} · neutral {counts.get('neutral', 0)}", file=sys.stderr)


if __name__ == "__main__":
    main()
