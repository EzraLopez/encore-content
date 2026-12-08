#!/usr/bin/env python3
"""Write the colours tools/festival_colors.swift (or festival_colors.py) found
into v2/config.json's `festivals`, keeping the catalog's format. Each value is
{"accentColor": "#RRGGBB"?, "accentColor2": "#RRGGBB", "source": ...}: a
missing `accentColor` means the festival's hand-picked one stays, and only
`accentColor2` is written. `accentColor2` sits right after `accentColor`.

    swift tools/festival_colors.swift > /tmp/festival-colours.json
    python3 tools/apply_festival_colors.py /tmp/festival-colours.json
    python3 tools/validate_config.py v2/config.json

Use --config to write somewhere else (a copy, for a dry run).
"""
import argparse
import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "v2" / "config.json"


def with_colours(fest, accent, accent2):
    """The festival's object with the colours set, `accentColor` where it
    was (or after the links when new) and `accentColor2` right after it."""
    out = {}
    anchors = ("redditUrl", "instagramUrl", "websiteUrl", "venue", "location", "name")
    anchor = None if "accentColor" in fest else next((k for k in anchors if k in fest), None)
    for key, value in fest.items():
        if key == "accentColor2":
            continue
        out[key] = value
        if key == "accentColor":
            if accent:
                out[key] = accent
            out["accentColor2"] = accent2
        elif key == anchor:
            out["accentColor"] = accent
            out["accentColor2"] = accent2
    if "accentColor2" not in out:
        if accent:
            out["accentColor"] = accent
        out["accentColor2"] = accent2
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("colors", type=Path)
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args()
    colours = json.loads(args.colors.read_text(encoding="utf-8"))
    config = json.loads(args.config.read_text(encoding="utf-8"))
    changed = 0
    festivals = config.get("festivals", [])
    for i, fest in enumerate(festivals):
        colour = colours.get(fest.get("id"))
        if not colour or not colour.get("accentColor2"):
            continue
        updated = with_colours(fest, colour.get("accentColor"), colour["accentColor2"])
        if updated != fest:
            festivals[i] = updated
            changed += 1
    args.config.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"festival colours changed: {changed}")


if __name__ == "__main__":
    main()
