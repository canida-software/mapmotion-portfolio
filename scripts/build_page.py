"""Write index.html from data/posters.json (standard library only).

    python3 scripts/build_page.py

Run it after scripts/build_derivatives.py whenever the catalog changes.
"""

from __future__ import annotations

import json
from html import escape
from itertools import product
from pathlib import Path

from build_favicon import mark_svg


REPO = Path(__file__).resolve().parent.parent
DATA = json.loads((REPO / "data" / "posters.json").read_text())
SIZES: list[int] = DATA["sizes"]
POSTERS: list[dict] = DATA["posters"]

YEAR = 2026
HERO = ("lofoten", "watercolorvintage")  # place, styleKey: Lofoten in Vintage Atlas

# One mosaic for the whole catalog, places mixed. The tile shapes follow the
# reference portfolio's mosaic, its first 20 tiles in order (big = 2x2,
# wide = 2x1, single = 1x1), repeated; the grid packs them densely on 4
# columns, so the large tiles interlock across rows.
SEQUENCE = [
    "big", "single", "single", "wide", "single",
    "single", "big", "big", "single", "single",
    "single", "big", "single", "single", "wide",
    "big", "single", "wide", "single", "single",
]
SPAN = {"big": (2, 2), "wide": (2, 1), "single": (1, 1)}
COLUMNS = 4
# "wide" tiles only take landscape posters: a 5:7 poster in a 2:1 tile would
# lose most of its height. "big" and "single" take either.
NO_REPEAT = 4  # a place does not come back within this many tiles

# Crop toward the corner opposite the printed title, so a cut tile drops the
# title cleanly instead of slicing through it.
CROP = {
    "bottom-right": "0% 0%",
    "bottom-left": "100% 0%",
    "top-left": "100% 100%",
    "top-right": "0% 100%",
}
# The mosaic tiles crop to fixed shapes, so the grid uses the two smaller
# sizes; the enlarged view loads the largest one.
GRID_SIZES = SIZES[:2]

def srcset(base: str, ext: str, sizes: list[int]) -> str:
    return ", ".join(f"{base}-{s}.{ext} {s}w" for s in sizes)


def picture(p: dict, sizes_attr: str, sizes: list[int], *, eager: bool = False) -> str:
    base = p["src"]
    long_edge = sizes[-1]
    if p["ratio"] >= 1:
        w, h = long_edge, round(long_edge / p["ratio"])
    else:
        w, h = round(long_edge * p["ratio"]), long_edge
    loading = 'fetchpriority="high"' if eager else 'loading="lazy"'
    alt = escape(f"{p['title']} map poster, {p['style']} style")
    return (
        "<picture>"
        f'<source type="image/avif" srcset="{srcset(base, "avif", sizes)}" sizes="{sizes_attr}">'
        f'<source type="image/webp" srcset="{srcset(base, "webp", sizes)}" sizes="{sizes_attr}">'
        f'<img src="{base}-{sizes[0]}.jpg" srcset="{srcset(base, "jpg", sizes)}" '
        f'sizes="{sizes_attr}" width="{w}" height="{h}" alt="{alt}" decoding="async" '
        f"{loading}>"
        "</picture>"
    )


def by_place() -> dict[str, list[dict]]:
    places: dict[str, list[dict]] = {}
    for p in POSTERS:
        places.setdefault(p["place"], []).append(p)
    return places


def interleaved() -> list[dict]:
    """Round-robin over the places, each round starting the places on a
    different style, so neighbours differ in both place and style."""
    places = list(by_place().values())
    out, round_ = [], 0
    while any(places):
        for i, styles in enumerate(places):
            if styles:
                out.append(styles.pop((round_ + i) % len(styles)))
        round_ += 1
    return out


def holes(shapes: list[str]) -> int:
    """Empty cells left when CSS grid packs these tiles densely
    (grid-auto-flow: dense) on the desktop grid."""
    taken: set[tuple[int, int]] = set()
    for s in shapes:
        w, h = SPAN[s]
        r = 0
        while True:
            c = next((c for c in range(COLUMNS - w + 1)
                      if all((r + dr, c + dc) not in taken
                             for dr in range(h) for dc in range(w))), None)
            if c is not None:
                break
            r += 1
        taken |= {(r + dr, c + dc) for dr in range(h) for dc in range(w)}
    rows = max(r for r, _ in taken) + 1
    return rows * COLUMNS - len(taken)


def shapes_for(n: int) -> list[str]:
    """The sequence repeated for n tiles, with the last tiles adjusted so the
    grid ends on a full row."""
    shapes = [SEQUENCE[i % len(SEQUENCE)] for i in range(n)]
    if holes(shapes) == 0:
        return shapes
    for k in range(1, 4):  # change as few of the last tiles as possible
        for tail in product(SPAN, repeat=k):
            trial = shapes[:-k] + list(tail)
            if holes(trial) == 0:
                return trial
    return shapes


def layout() -> list[tuple[str, dict]]:
    """Give every poster a tile shape and a position in the mosaic."""
    queue = interleaved()
    placed: list[tuple[str, dict]] = []
    for shape in shapes_for(len(queue)):
        recent = {p["place"] for _, p in placed[-NO_REPEAT:]}
        fits = [p for p in queue
                if shape != "wide" or p["orientation"] == "landscape"]
        if not fits:  # no landscape poster left for a wide tile
            shape, fits = "single", queue
        pick = next((p for p in fits if p["place"] not in recent), fits[0])
        queue.remove(pick)
        placed.append((shape, pick))
    return placed


def mosaic() -> tuple[str, list[dict]]:
    """The tiles, plus the posters in display order for the enlarged view."""
    items, order = [], []
    for idx, (shape, p) in enumerate(layout()):
        order.append(p)
        sizes_attr = ("(max-width: 720px) 100vw, (max-width: 1024px) 50vw, 50vw"
                      if shape != "single" else
                      "(max-width: 720px) 100vw, (max-width: 1024px) 50vw, 25vw")
        items.append(
            f'<li class="tile" data-shape="{shape}" data-title="{p["titlePos"]}"'
            f'{" data-plate" if p["titlePlate"] else ""} '
            f'style="--ratio: {p["ratio"]}; --crop: {CROP[p["titlePos"]]}; --zoom: {p["plateZoom"]}">'
            f'<button type="button" data-index="{idx}" '
            f'aria-label="Enlarge {escape(p["title"])}, {escape(p["style"])}">'
            f"{picture(p, sizes_attr, GRID_SIZES, eager=idx < 2)}"
            '<span class="cap">'
            f'<span class="cap-style">{escape(p["style"])}</span>'
            f'<span class="cap-place">{escape(p["title"])}</span>'
            "</span></button></li>"
        )
    return "\n      ".join(items), order


def and_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def lede() -> str:
    """Name the styles most places share, then the ones only some places have."""
    places = by_place()
    counts: dict[str, int] = {}
    for p in POSTERS:
        counts[p["style"]] = counts.get(p["style"], 0) + 1
    shared = [s for s in dict.fromkeys(p["style"] for p in POSTERS) if counts[s] > 1]
    text = (f"Map art of cities, coasts and islands, "
            f"drawn in {and_list(shared)}")
    for styles in places.values():
        own = [p["style"] for p in styles if counts[p["style"]] == 1]
        if own:
            text += f", with {styles[0]['title']} in {and_list(own)}"
    return text + "."


def main() -> None:
    hero = next(p for p in POSTERS if (p["place"], p["styleKey"]) == HERO)
    tiles, order = mosaic()
    viewer_data = [
        {"src": p["src"], "title": p["title"], "subtitle": p["subtitle"],
         "style": p["style"], "ratio": p["ratio"]}
        for p in order
    ]
    # No counts in the headline: it should not change when a place or style
    # is added. The lede lists the current styles from the data.
    headline = "Fine art maps of the world"

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>MapMotion Portfolio</title>
<meta name="description" content="{escape(lede())}">
<meta name="theme-color" content="#f5f0e6">
<meta property="og:title" content="MapMotion Portfolio">
<meta property="og:description" content="{escape(headline)}.">
<meta property="og:image" content="https://portfolio.mapmotion.io/{hero['src']}-1600.jpg">
<meta property="og:url" content="https://portfolio.mapmotion.io/">
<link rel="canonical" href="https://portfolio.mapmotion.io/">
<link rel="icon" href="assets/favicon.ico" sizes="48x48">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="preload" href="assets/fonts/cormorant-garamond-500.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/site.css">
</head>
<body>
<main>
  <section class="hero">
    <div class="hero-text">
      <h1>{escape(headline)}</h1>
      <div class="rule" aria-hidden="true"></div>
      <p class="lede">{escape(lede())}</p>
    </div>
    <div class="hero-media">
      {picture(hero, "(max-width: 720px) 100vw, 62vw", SIZES, eager=True)}
    </div>
  </section>

  <section class="collection" aria-labelledby="collection-title">
    <div class="section-title"><span aria-hidden="true"></span><h2 id="collection-title">Explore the collection</h2><span aria-hidden="true"></span></div>
    <ul class="mosaic">
      {tiles}
    </ul>
  </section>
</main>

<footer class="foot">
  <p class="foot-legal"><span>© {YEAR} MapMotion</span><span class="sep" aria-hidden="true"> · </span><span>Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors</span></p>
  {mark_svg("#000", "#000", label="MapMotion")}
  <nav class="foot-links" aria-label="Legal">
    <a href="https://canida.io/impressum" hreflang="de">Imprint</a>
    <a href="https://canida.io/datenschutz" hreflang="de">Privacy</a>
  </nav>
</footer>

<dialog class="viewer" aria-label="Enlarged poster">
  <div class="viewer-stage"><picture><source type="image/avif"><source type="image/webp"><img alt=""></picture></div>
  <div class="viewer-cap">
    <div><p class="kicker viewer-style"></p><h2 class="viewer-title"></h2><p class="sub viewer-sub"></p></div>
    <p class="viewer-count" aria-live="polite"></p>
  </div>
  <button class="viewer-btn viewer-prev" type="button" aria-label="Previous poster"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></button>
  <button class="viewer-btn viewer-next" type="button" aria-label="Next poster"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></button>
  <button class="viewer-btn viewer-close" type="button" aria-label="Close" autofocus><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
</dialog>

<script id="posters" type="application/json">{json.dumps({"size": SIZES[-1], "posters": viewer_data}, ensure_ascii=False)}</script>
<script src="assets/site.js" defer></script>
</body>
</html>
"""
    (REPO / "index.html").write_text(html)
    shapes = {}
    for s, _ in layout():
        shapes[s] = shapes.get(s, 0) + 1
    print(f"index.html: {len(order)} tiles {shapes}")


if __name__ == "__main__":
    main()
