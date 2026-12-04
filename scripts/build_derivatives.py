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

# File key -> the style's product name, shown on the site (names from the
# catalog production notes in map-motion-posters).
STYLES = [
    ("01_Watercolor", "Venice Jewel"),
    ("02_VanGogh", "Van Gogh Impasto"),
    ("03_SumiE", "Japanese Sumi-e"),
    ("04_ArtDeco", "Art Deco"),
    ("05_Bauhaus", "Bauhaus Risograph"),
    ("06_WatercolorVintage", "Vintage Atlas"),
]

# One ratio per place: 7x5 for landscape places, 5x7 for portrait ones.
RATIO = {"landscape": "7x5", "portrait": "5x7"}

QUALITY = {"avif": 55, "webp": 78, "jpg": 80}


def master_name(place: dict, style_key: str) -> str:
    # Folder "06-rio-de-janeiro" -> file prefix "Rio_de_Janeiro"; read the
    # prefix off the files instead of guessing it from the title.
    return f"{place['_prefix']}_{RATIO[place['orientation']]}_{style_key}.jpg"


def find_prefix(folder: Path) -> str:
    for f in sorted(folder.glob("*_01_Watercolor.jpg")):
        # "Rio_de_Janeiro_3x2_01_Watercolor.jpg" -> "Rio_de_Janeiro"
        return f.name.removesuffix("_01_Watercolor.jpg").rsplit("_", 1)[0]
    raise SystemExit(f"no *_01_Watercolor.jpg in {folder}")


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

    jobs, entries = [], []
    for place in places:
        folder = masters / place["slug"]
        place["_prefix"] = find_prefix(folder)
        slug = place["slug"].split("-", 1)[1]  # "04-lofoten" -> "lofoten"
        for style_key, style_name in STYLES:
            src = folder / master_name(place, style_key)
            if not src.is_file():
                sys.exit(f"missing master: {src}")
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
