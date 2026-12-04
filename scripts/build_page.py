"""Write index.html from data/posters.json (standard library only).

    python3 scripts/build_page.py

Run it after scripts/build_derivatives.py whenever the catalog changes.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = json.loads((REPO / "data" / "posters.json").read_text())
SIZES: list[int] = DATA["sizes"]
POSTERS: list[dict] = DATA["posters"]

HERO = ("lofoten", "watercolorvintage")  # place, styleKey: Lofoten in Vintage Atlas

# Each place fills a block of 4 columns x 3 rows on the desktop grid.
# Landscape places:  B B A A on mirrored blocks, else  A A B B
#                    C D A A                           A A C D
#                    E E F F                           E E F F
# Portrait places get only near-square tiles (a 5:7 poster in a wide tile
# would lose most of its height):  A A G G / A A G G / C D E F
LANDSCAPE = ["big", "wide", "single", "single", "wide", "wide"]
PORTRAIT = ["big", "big", "single", "single", "single", "single"]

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


def picture(p: dict, sizes_attr: str, sizes: list[int], *, eager: bool = False,
            img_attrs: str = "") -> str:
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
        f"{loading}{img_attrs}>"
        "</picture>"
    )


def place_blocks() -> list[list[dict]]:
    blocks: dict[str, list[dict]] = {}
    for p in POSTERS:
        blocks.setdefault(p["place"], []).append(p)
    return list(blocks.values())


def mosaic() -> tuple[str, list[dict]]:
    """One cluster per place, plus all posters in display order for the
    enlarged view."""
    sections, order = [], []
    landscape_seen = 0
    blocks = place_blocks()
    for i, block in enumerate(blocks):
        items = []
        # Rotate which style gets the large tile, so each place leads with a
        # different look.
        feature = block[i % len(block)]
        rest = [p for p in block if p is not feature]
        ordered = [feature, *rest]
        shapes = PORTRAIT if feature["orientation"] == "portrait" else LANDSCAPE
        slots = list(zip(shapes, ordered))
        if shapes is LANDSCAPE:
            if landscape_seen % 2:  # mirrored block: the wide tile comes first
                slots[0], slots[1] = slots[1], slots[0]
            landscape_seen += 1
        for shape, p in slots:
            idx = len(order)
            order.append(p)
            sizes_attr = ("(max-width: 720px) 100vw, (max-width: 1024px) 100vw, 50vw"
                          if shape != "single" else
                          "(max-width: 720px) 100vw, (max-width: 1024px) 50vw, 25vw")
            eager = idx < 2
            items.append(
                f'<li class="tile" data-shape="{shape}" data-orient="{p["orientation"]}"'
                f'{" data-plate" if p["titlePlate"] else ""} '
                f'style="--ratio: {p["ratio"]}; --crop: {CROP[p["titlePos"]]}">'
                f'<button type="button" data-index="{idx}" '
                f'aria-label="Enlarge {escape(p["title"])}, {escape(p["style"])}">'
                f"{picture(p, sizes_attr, GRID_SIZES, eager=eager)}"
                f'<span class="cap">{escape(p["style"])}</span>'
                "</button></li>"
            )
        first = block[0]
        place_id = f"place-{first['place']}"
        sections.append(
            f'<section class="place" aria-labelledby="{place_id}">\n'
            '      <header class="place-head">'
            f'<p class="kicker">{i + 1:02d} / {len(blocks):02d}</p>'
            f'<h3 id="{place_id}">{escape(first["title"])}</h3>'
            f'<p class="place-sub">{escape(first["subtitle"])}</p>'
            "</header>\n"
            '      <ul class="mosaic">\n        '
            + "\n        ".join(items)
            + "\n      </ul>\n    </section>"
        )
    return "\n    ".join(sections), order


def main() -> None:
    hero = next(p for p in POSTERS if (p["place"], p["styleKey"]) == HERO)
    tiles, order = mosaic()
    viewer_data = [
        {"src": p["src"], "title": p["title"], "subtitle": p["subtitle"],
         "style": p["style"], "ratio": p["ratio"]}
        for p in order
    ]
    places = len(place_blocks())
    styles = sorted({p["style"] for p in POSTERS}, key=[p["style"] for p in POSTERS].index)
    style_list = ", ".join(styles[:-1]) + " and " + styles[-1]

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>MapMotion Poster Catalog</title>
<meta name="description" content="Fine art map posters from MapMotion: {places} places, each drawn in {len(styles)} styles.">
<meta name="theme-color" content="#f5f0e6">
<meta property="og:title" content="MapMotion Poster Catalog">
<meta property="og:description" content="{places} places, painted {len(styles)} ways.">
<meta property="og:image" content="https://portfolio.mapmotion.io/{hero['src']}-1600.jpg">
<meta property="og:url" content="https://portfolio.mapmotion.io/">
<link rel="canonical" href="https://portfolio.mapmotion.io/">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/cormorant-garamond-500.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/site.css">
</head>
<body>
<main>
  <section class="hero">
    <div class="hero-text">
      <p class="kicker">MapMotion · Poster catalog</p>
      <h1>Ten places, painted six ways</h1>
      <div class="rule" aria-hidden="true"></div>
      <p class="lede">Fine art map posters of coastlines, lagoons and harbour cities, each one drawn in {escape(style_list)}.</p>
    </div>
    <div class="hero-media">
      {picture(hero, "(max-width: 720px) 100vw, 62vw", SIZES, eager=True)}
    </div>
  </section>

  <section class="collection" aria-labelledby="collection-title">
    <div class="section-title"><span aria-hidden="true"></span><h2 id="collection-title">Explore the collection</h2><span aria-hidden="true"></span></div>
    {tiles}
  </section>
</main>

<footer class="foot">
  <span>© 2026 MapMotion</span>
  <a href="https://mapmotion.io">mapmotion.io</a>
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
    print(f"index.html: {len(order)} tiles")


if __name__ == "__main__":
    main()
