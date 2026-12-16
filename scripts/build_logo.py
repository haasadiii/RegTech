# Builds app/assets/logo.svg from the Geist font (pip install fonttools brotli). Usage: python scripts/build_logo.py <geist-600.woff2> app/assets/logo.svg app/assets/logo_icon.svg
"""Concept B logo: a ring whose right half is filled (evidence that closes the loop) plus the wordmark."""

import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

font_path, out_full, out_icon = sys.argv[1:4]
f = TTFont(font_path)
gs = f.getGlyphSet()
cmap = f.getBestCmap()
upm = f["head"].unitsPerEm
hmtx = f["hmtx"]
BLUE = "#2b86bf"
H = 40
size = 19
scale = size / upm
baseline = 26.5


def text_path(text, x0, tracking=0.0):
    pen = SVGPathPen(gs)
    x = x0
    for ch in text:
        g = cmap[ord(ch)]
        gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        x += hmtx[g][0] * scale + tracking
    return pen.getCommands(), x


def mark(cx, cy, r):
    sw = r * 0.2
    ri = r - sw * 1.9
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r - sw / 2:.2f}" fill="none" stroke="{BLUE}" stroke-width="{sw:.2f}"/>'
        f'<path d="M {cx} {cy - ri:.2f} A {ri:.2f} {ri:.2f} 0 0 1 {cx} {cy + ri:.2f} Z" fill="{BLUE}"/>'
    )


R = 12
d, end = text_path("RegTech DRCI", 2 * R + 10, tracking=-0.15)
W = int(end + 2)
open(out_full, "w").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="RegTech DRCI">{mark(R, H / 2, R)}<path d="{d}" fill="{BLUE}"/></svg>\n'
)
open(out_icon, "w").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{2 * R}" height="{2 * R}" viewBox="0 0 {2 * R} {2 * R}" role="img" aria-label="RegTech DRCI">{mark(R, R, R)}</svg>\n'
)
print(W)
