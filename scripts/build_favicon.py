"""Draw the favicon: the MapMotion mark in the Art Deco poster palette
(gold on navy, the colours compose-poster.py prints the Art Deco titles in).

    uv run --no-project --with pillow==11.3.0 python scripts/build_favicon.py

Writes assets/favicon.svg, assets/favicon.ico (16/32/48) and
assets/apple-touch-icon.png (180).
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "assets"

NAVY = "#081526"
GOLD = "#E8CA7E"       # outer wings
GOLD_DEEP = "#C9A15C"  # inner folds

# The mark from mapmotion_clean.svg, as absolute polygons in its own
# 26.63 x 23.13 coordinate box (its transforms applied).
def _poly(start, *steps, dx=0.0):
    x, y = start
    pts = [(x, y)]
    for sx, sy in steps:
        x, y = x + sx, y + sy
        pts.append((x, y))
    ox, oy = -93.122 + dx, -16.702293
    return [(px + ox, py + oy) for px, py in pts]

OUTER = [
    _poly((101.01519, 16.702293), (-6.163593, 8.491485), (-1.543758, 14.639946), (6.791991, -7.19328), dx=-0.18586695),
    _poly((112.22613, 16.702293), (6.16359, 8.491485), (1.54376, 14.639946), (-6.79199, -7.19328), dx=-0.18586695),
]
INNER = [
    _poly((101.68539, 17.791894), (-0.69521, 14.83373), (4.75494, 6.686043), (0.0583, -11.254808), dx=0.08582493),
    _poly((111.01255, 17.791894), (0.69521, 14.83373), (-4.75494, 6.686043), (-0.0583, -11.254808), dx=0.08582493),
]
MARK_W, MARK_H = 26.625642, 23.131432

SIZE = 64          # SVG canvas
RADIUS = 13        # corner radius on that canvas
MARK = 0.70        # share of the canvas the mark's width takes


def placement(size: float) -> tuple[float, float, float]:
    scale = size * MARK / MARK_W
    x0 = (size - MARK_W * scale) / 2
    y0 = (size - MARK_H * scale) / 2
    return scale, x0, y0


def svg() -> str:
    scale, x0, y0 = placement(SIZE)

    def path(polys):
        return " ".join(
            "M" + " L".join(f"{x0 + x * scale:.2f},{y0 + y * scale:.2f}" for x, y in p) + " Z"
            for p in polys)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}">'
        f'<rect width="{SIZE}" height="{SIZE}" rx="{RADIUS}" fill="{NAVY}"/>'
        f'<path fill="{GOLD}" d="{path(OUTER)}"/>'
        f'<path fill="{GOLD_DEEP}" d="{path(INNER)}"/>'
        "</svg>\n"
    )


def mark_svg(outer: str, inner: str, label: str = "MapMotion") -> str:
    """The bare mark as inline SVG, for the page footer."""
    def path(polys):
        return " ".join("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in p) + " Z"
                        for p in polys)
    a11y = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    return (
        f'<svg class="mark" viewBox="0 0 {MARK_W:.3f} {MARK_H:.3f}" {a11y}>'
        f'<path fill="{outer}" d="{path(OUTER)}"/>'
        f'<path fill="{inner}" d="{path(INNER)}"/></svg>'
    )


def raster(size: int):
    from PIL import Image, ImageDraw  # only the favicon build needs Pillow

    ss = 8  # draw large, shrink for smooth edges
    big = size * ss
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * RADIUS / SIZE, fill=NAVY)
    scale, x0, y0 = placement(big)
    for polys, colour in ((OUTER, GOLD), (INNER, GOLD_DEEP)):
        for p in polys:
            d.polygon([(x0 + x * scale, y0 + y * scale) for x, y in p], fill=colour)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    from PIL import Image

    (OUT / "favicon.svg").write_text(svg())
    raster(48).save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    # iOS draws its own rounded corners: give it the full square.
    touch = Image.new("RGB", (180, 180), NAVY)
    touch.paste(raster(180), (0, 0), raster(180))
    touch.save(OUT / "apple-touch-icon.png", optimize=True)
    print("favicon.svg, favicon.ico, apple-touch-icon.png")


if __name__ == "__main__":
    main()
