"""Build the web derivatives for the portfolio from the 300 DPI poster masters.

The masters are print files (20-28 MB, ~9000 px long edge) and are never
published. This script writes reduced copies into img/ and the grid data into
data/posters.json.

Run with the pinned Pillow version (another version damaged JPEG corners in
this catalog before):

    uv run --no-project --with pillow==11.3.0 python scripts/build_derivatives.py \
        --masters /Volumes/MacEx/mapmotion-posters

The masters folder is only read, never written.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import PIL
from PIL import Image

PILLOW_VERSION = "11.3.0"

REPO = Path(__file__).resolve().parent.parent
OUT_IMG = REPO / "img"
OUT_DATA = REPO / "data" / "posters.json"

# Long-edge sizes in px. 480/960 feed the grid srcset, 1600 is the enlarged
# view. 1600 px is roughly 18% of the master's long edge: enough to look at,
# not enough to print.
SIZES = (480, 960, 1600)

# File key -> the style's name on the site. Places don't all carry the same
# styles: each place shows the styles its folder holds.
STYLES = {
    "01_Watercolor": "Venice Jewel",
    "02_VanGogh": "Van Gogh",
    "03_SumiE": "Japanese Sumi-e",
    "04_ArtDeco": "Art Deco",
    "05_Bauhaus": "Bauhaus",
    "06_WatercolorVintage": "Vintage Atlas",
    "07_Funkis": "Funkis",
    "08_StockholmDesignLab": "Stockholm Design Lab",
}

# Places that _scripts/places-catalog.json does not list yet.
EXTRA_PLACES = [
    {
        "slug": "11-stockholm",
        "title": "Stockholm",
        "subtitle": "Sverige",
        "orientation": "portrait",
        "titlePos": "bottom-left",
        # Both Stockholm posters set the title in a full-width block at the
        # foot, about a fifth of the poster tall.
        "titlePlate": True,
        "plateZoom": 1.26,
    },
]

# One ratio per place: 7x5 for landscape places, 5x7 for portrait ones.
RATIO = {"landscape": "7x5", "portrait": "5x7"}

QUALITY = {"avif": 55, "webp": 78, "jpg": 80}

# "Rio_de_Janeiro_7x5_02_VanGogh.jpg" -> prefix, ratio, style key
MASTER_RE = re.compile(r"^(?P<prefix>.+)_(?P<ratio>\d+x\d+)_(?P<key>\d\d_[A-Za-z]+)\.jpg$")


def masters_for(folder: Path, ratio: str) -> list[tuple[str, Path]]:
    """(style key, file) for every master of this ratio, in style order.
    Variants such as *_01_Watercolor_LargeIsland.jpg and the contact sheets
    don't match the pattern and are left out."""
    found = []
    for f in folder.glob(f"*_{ratio}_*.jpg"):
        m = MASTER_RE.match(f.name)
        if not m or m["ratio"] != ratio:
            continue
        if m["key"] not in STYLES:
            sys.exit(f"unknown style {m['key']!r} in {f}; add it to STYLES")
        found.append((m["key"], f))
    if not found:
        sys.exit(f"no {ratio} masters in {folder}")
    return sorted(found)


def build_one(job: tuple[str, str, str, bool]) -> dict:
    src, dest_dir, stem, force = job
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    targets = [dest / f"{stem}-{s}.{ext}" for s in SIZES for ext in QUALITY]
    with Image.open(src) as im:
        w, h = im.size
        if not force and all(t.exists() for t in targets):
            return {"stem": stem, "w": w, "h": h, "skipped": True}
        im.load()
        icc = im.info.get("icc_profile")
        rgb = im.convert("RGB")
    for size in SIZES:
        scale = size / max(w, h)
        tw, th = round(w * scale), round(h * scale)
        small = rgb.resize((tw, th), Image.Resampling.LANCZOS, reducing_gap=3.0)
        base = dest / f"{stem}-{size}"
        small.save(f"{base}.jpg", "JPEG", quality=QUALITY["jpg"], optimize=True,
                   progressive=True, icc_profile=icc)
        small.save(f"{base}.webp", "WEBP", quality=QUALITY["webp"], method=6,
                   icc_profile=icc)
        small.save(f"{base}.avif", "AVIF", quality=QUALITY["avif"], speed=6,
                   icc_profile=icc)
    return {"stem": stem, "w": w, "h": h, "skipped": False}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--masters", required=True, type=Path)
    ap.add_argument("--force", action="store_true", help="rebuild existing files")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()

    if PIL.__version__ != PILLOW_VERSION:
        sys.exit(f"Pillow {PIL.__version__} found, {PILLOW_VERSION} required")

    masters: Path = args.masters
    places = json.loads((masters / "_scripts" / "places-catalog.json").read_text())
    listed = {p["slug"] for p in places}
    places += [p for p in EXTRA_PLACES if p["slug"] not in listed]

    jobs, entries = [], []
    for place in places:
        folder = masters / place["slug"]
        slug = place["slug"].split("-", 1)[1]  # "04-lofoten" -> "lofoten"
        for style_key, src in masters_for(folder, RATIO[place["orientation"]]):
            style_name = STYLES[style_key]
            stem = style_key.split("_", 1)[1].lower()  # "05_Bauhaus" -> "bauhaus"
            jobs.append((str(src), str(OUT_IMG / slug), stem, args.force))
            entries.append({
                "place": slug,
                "title": place["title"],
                "subtitle": place["subtitle"],
                "orientation": place["orientation"],
                # Corner where the poster prints its title; the grid crops
                # away from it.
                "titlePos": place["titlePos"],
                # Title set on a full-width band at the foot of the poster.
                "titlePlate": bool(place.get("titlePlate")),
                # How far a tile zooms from the top to push that band out.
                "plateZoom": place.get("plateZoom", 1.13),
                "style": style_name,
                "styleKey": stem,
                "src": f"img/{slug}/{stem}",
            })

    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(build_one, jobs))

    for entry, res in zip(entries, results):
        entry["ratio"] = round(res["w"] / res["h"], 4)
        print(f"{'skip' if res['skipped'] else 'done'}  {entry['src']}")

    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(json.dumps({"sizes": list(SIZES), "posters": entries},
                                   ensure_ascii=False, indent=1) + "\n")
    print(f"{len(entries)} posters -> {OUT_DATA.relative_to(REPO)}")


if __name__ == "__main__":
    main()
