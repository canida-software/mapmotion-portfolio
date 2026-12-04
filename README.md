# MapMotion portfolio

The poster catalog site at <https://portfolio.mapmotion.io>: a hero and one mixed mosaic
of every poster in the catalog, with an enlarged view for each. Static files,
served by GitHub Pages from the root of `main`.

## Layout

| Path | What |
| --- | --- |
| `index.html` | Generated page. Don't edit by hand; run `scripts/build_page.py`. |
| `assets/` | Stylesheet, viewer script, favicons, self-hosted fonts (Cormorant Garamond, Inter; SIL Open Font License). |
| `img/<place>/<style>-<size>.{avif,webp,jpg}` | Web derivatives, 480 / 960 / 1600 px on the long edge. |
| `data/posters.json` | Poster list the page is built from. |
| `scripts/build_derivatives.py` | Makes `img/` and `data/posters.json` from the print masters. |
| `scripts/build_page.py` | Writes `index.html` from `data/posters.json`. |
| `scripts/build_favicon.py` | Draws the favicons from the MapMotion mark in the Art Deco palette (gold on navy). |
| `CNAME` | Custom domain for GitHub Pages. |

## Rebuilding

The print masters (300 DPI, 20–28 MB each) are not in this repo and must never be
published. Point the script at the catalog folder; it only reads it.

```sh
uv run --no-project --with pillow==11.3.0 python scripts/build_derivatives.py \
    --masters /Volumes/MacEx/mapmotion-posters
python3 scripts/build_page.py
```

Pillow is pinned to 11.3.0 on purpose: another version produced damaged JPEG
corners in this catalog. The script refuses to run on a different version.
Existing derivatives are skipped; pass `--force` to rebuild them.

Per place and style the site uses one ratio: 7×5 for landscape places, 5×7 for
portrait ones. The largest published size (1600 px) is about 18% of a master's
long edge: fine on screen, not enough to print.

To preview locally:

```sh
python3 -m http.server 8765
```

## Grid notes

- One mosaic, places mixed: a place does not repeat within four tiles. Tile
  shapes repeat the reference portfolio's 20-tile sequence (2×2, 2×1 and 1×1
  tiles, densely packed on four columns); the last tiles are adjusted so the
  grid ends on a full row. Wide tiles only take landscape posters.
- Places don't all have the same styles: each shows what its folder holds.
  Style names live in `STYLES`, places missing from `places-catalog.json` in
  `EXTRA_PLACES` (both in `scripts/build_derivatives.py`).
- Tiles crop toward the corner opposite the poster's printed title (from
  `titlePos` in the catalog), so a cropped tile drops the title instead of
  slicing it. Paris and Stockholm print their title on a full-width band, so
  their tiles zoom from the top instead.
- On tablets and phones every tile shows its whole poster, uncropped.
- `#<place>-<style>` (for example `#lofoten-bauhaus`) opens that poster directly.
