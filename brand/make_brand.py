#!/usr/bin/env python3
"""ModConcepts' logo: the Jack Bulb mark (a light bulb whose base is a jack plug and whose
filament is a waveform) and the ModConcepts wordmark, as flat SVG files with the words drawn as
outlines (Fira Sans, SIL OFL, in design/fonts), so they look the same everywhere.

    python3 brand/make_brand.py      # writes brand/*.svg
"""
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "design", "fonts")
CHARCOAL, CREAM, SPARK, STEEL = "#141619", "#F2E8D5", "#F5A04A", "#8E96A3"
SPARK_ON_LIGHT, STEEL_ON_LIGHT = "#E07A1F", "#6B7280"


def mark(line=CREAM, spark=SPARK, sw=3.2):
    """The mark in a 64 x 64 box."""
    return (f'<path d="M24 43 C24 37.5 13 34 13 24 A19 19 0 0 1 51 24 C51 34 40 37.5 40 43 Z" fill="none" '
            f'stroke="{line}" stroke-width="{sw}" stroke-linejoin="round"/>'
            f'<path d="M21 26 q2.75 -7 5.5 0 t5.5 0 t5.5 0 t5.5 0" fill="none" stroke="{spark}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<rect x="23" y="46" width="18" height="5" rx="1.5" fill="{line}"/>'
            f'<rect x="26" y="53" width="12" height="3.5" rx="1" fill="{line}"/>'
            f'<path d="M28.5 58.5 L35.5 58.5 L32 63 Z" fill="{spark}"/>')


def text_paths(s, font, size, x, y, fill, tracking=0.0):
    """s as filled outlines, baseline at y. Returns (svg, advance width)."""
    f = TTFont(os.path.join(FONTS, font))
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    scale = size / f["head"].unitsPerEm
    out, pen_x = [], x
    for ch in s:
        g = cmap[ord(ch)]
        sp = SVGPathPen(gs)
        gs[g].draw(TransformPen(sp, (scale, 0, 0, -scale, pen_x, y)))
        d = sp.getCommands()
        if d:
            out.append(f'<path d="{d}" fill="{fill}"/>')
        pen_x += gs[g].width * scale + tracking * size
    return "".join(out), pen_x - x


def wordmark(x, y, size, mod, con):
    a, wa = text_paths("Mod", "FiraSans-Bold.ttf", size, x, y, mod, -0.01)
    b, wb = text_paths("Concepts", "FiraSans-Medium.ttf", size, x + wa, y, con, -0.01)
    return a + b, wa + wb


def svg(w, h, body, bg=None):
    back = f'<rect width="{w}" height="{h}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="ModConcepts">{back}{body}</svg>\n')


def save(name, data):
    open(os.path.join(HERE, name), "w").write(data)
    print("wrote brand/" + name)


def main():
    save("modconcepts-mark.svg", svg(64, 64, mark()))
    # the plugins' page header draws this picture (design/build_skin.py: header)
    os.system("rsvg-convert -w 96 '%s' -o '%s'" % (os.path.join(HERE, "modconcepts-mark.svg"),
                                                     os.path.join(HERE, "modconcepts-mark-96.png")))
    save("modconcepts-mark-light.svg", svg(64, 64, mark(CHARCOAL, SPARK_ON_LIGHT)))
    save("modconcepts-icon.svg", svg(512, 512, f'<rect width="512" height="512" rx="112" fill="{CHARCOAL}"/>'
                                     f'<g transform="translate(64 56) scale(6)">{mark()}</g>'))
    for name, line, spark, mod, con, bg in [("modconcepts-logo.svg", CREAM, SPARK, CREAM, STEEL, None),
                                            ("modconcepts-logo-light.svg", CHARCOAL, SPARK_ON_LIGHT, CHARCOAL,
                                             STEEL_ON_LIGHT, None),
                                            ("modconcepts-banner.svg", CREAM, SPARK, CREAM, STEEL, CHARCOAL)]:
        words, ww = wordmark(0, 0, 84, mod, con)
        tag, tw = text_paths("INSTRUMENTS & EFFECTS FOR MPC", "FiraSans-Medium.ttf", 15, 0, 0, con, 0.28)
        mw = 132
        w = int(mw + 12 + max(ww, tw)) + 8
        h = 140
        body = (f'<g transform="translate(0 4) scale({mw / 64})">{mark(line, spark)}</g>'
                f'<g transform="translate({mw + 12} 82)">{words}</g>'
                f'<g transform="translate({mw + 14} 116)">{tag}</g>')
        if bg:   # a banner for the GitHub page
            pad_x, pad_y = 120, 70
            body = f'<g transform="translate({pad_x} {pad_y})">{body}</g>'
            w, h = w + 2 * pad_x, h + 2 * pad_y
        save(name, svg(w, h, body, bg))


if __name__ == "__main__":
    main()
