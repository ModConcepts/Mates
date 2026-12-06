#!/usr/bin/env python3
"""ModConcepts' logo: a patch lead. A plug on the left, its cable dropping under the name
"ModConcepts" and running its full length to a plug on the right; the icon is MC on the same
lead. Flat SVG files with the words drawn as outlines (Fira Sans, SIL OFL, in design/fonts), so
they look the same everywhere.

    python3 brand/make_brand.py      # writes brand/*.svg (and the header PNG, with rsvg-convert)
"""
import os
import shutil
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "design", "fonts")
CHARCOAL, CREAM, SPARK, STEEL = "#141619", "#F2E8D5", "#F5A04A", "#8E96A3"
SPARK_ON_LIGHT, STEEL_ON_LIGHT, LIGHT_BG = "#E07A1F", "#6B7280", "#F4F1EA"
HEADER_INK = "#A9B0B8"   # the plugins' header grey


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


def jack(line, spark):
    """A jack plug pointing left, tip at (0, 0), 19.5 long; its cable leaves to the right."""
    return (f'<path d="M0 0 L4.5 -2.2 L4.5 2.2 Z" fill="{spark}"/>'
            f'<rect x="5.5" y="-2.2" width="4" height="4.4" rx="0.8" fill="{line}"/>'
            f'<rect x="10.5" y="-3.4" width="9" height="6.8" rx="1.6" fill="{line}"/>')


def plug(x, y, s, rot, line, spark):
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.2f}) rotate({rot})">{jack(line, spark)}</g>'


def logo(line=CREAM, spark=SPARK, mod=CREAM, con=STEEL, size=84):
    """The logo: plug, cable under ModConcepts, plug. Returns (w, h, svg body)."""
    ps = 2.7
    a, wa = text_paths("Mod", "FiraSans-Bold.ttf", size, 0, 0, mod, -0.01)
    b, wb = text_paths("Concepts", "FiraSans-Medium.ttf", size, wa, 0, con, -0.01)
    tip_x, py = 4, 27 * ps
    back = tip_x + 19.5 * ps
    tx, base = back + 22, 104
    uy = base + 33
    ex = tx + wa + wb
    body = plug(tip_x, py, ps, 0, line, spark)
    body += (f'<path d="M{back:.1f} {py:.1f} C{back + 24:.1f} {py:.1f} {tx - 34:.1f} {uy:.1f} {tx + 4:.1f} {uy:.1f} '
             f'L{ex - 24:.1f} {uy:.1f}" fill="none" stroke="{line}" stroke-width="{3 * ps:.1f}" stroke-linecap="round" '
             f'stroke-linejoin="round"/>')
    body += plug(ex + 30, uy, ps * 0.9, 180, line, spark)
    body += f'<g transform="translate({tx:.1f} {base})">{a}{b}</g>'
    return ex + 40, uy + 22, body


def header(line=CREAM, spark=SPARK, ink=HEADER_INK):
    """The plugins' page header: a small plug, its cable under MODCONCEPTS, a plug."""
    t, tw = text_paths("MODCONCEPTS", "FiraSans-Light.ttf", 14, 0, 0, ink, 0.1)
    tip_x, py = 1, 9
    back = tip_x + 19.5 * 0.5
    tx, base = back + 6, 19
    uy = base + 6
    body = plug(tip_x, py, 0.5, 0, line, spark)
    body += (f'<path d="M{back:.1f} {py} C{back + 5:.1f} {py} {tx - 7:.1f} {uy} {tx + 2:.1f} {uy} L{tx + tw - 5:.1f} {uy}" '
             f'fill="none" stroke="{line}" stroke-width="1.6" stroke-linecap="round"/>')
    body += plug(tx + tw + 5, uy, 0.42, 180, line, spark)
    body += f'<g transform="translate({tx:.1f} {base})">{t}</g>'
    return tx + tw + 10, 30, body


def icon(line=CREAM, spark=SPARK, bg=CHARCOAL, con=STEEL):
    """MC on a patch lead, in a 64 x 64 rounded square (bg None: no square)."""
    m, wm = text_paths("M", "FiraSans-Bold.ttf", 31, 0, 0, line, 0)
    c, wc = text_paths("C", "FiraSans-Medium.ttf", 31, wm - 0.5, 0, con, 0)
    w = wm + wc - 0.5
    s = f'<rect width="64" height="64" rx="14" fill="{bg}"/>' if bg else ""
    s += f'<g transform="translate({32 - w / 2:.1f} 37)">{m}{c}</g>'
    s += (f'<path d="M{32 - w / 2 + 1:.1f} 47 L{32 + w / 2 - 8:.1f} 47" stroke="{line}" stroke-width="3.4" '
          f'stroke-linecap="round"/>')
    s += plug(32 + w / 2 + 4, 47, 0.55, 180, line, spark)
    return s


def svg(w, h, body, bg=None, label="ModConcepts", out_w=None):
    back = f'<rect width="{w:.0f}" height="{h:.0f}" fill="{bg}"/>' if bg else ""
    ow = out_w or w
    oh = h * ow / w
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ow:.0f}" height="{oh:.0f}" viewBox="0 0 {w:.1f} {h:.1f}" '
            f'role="img" aria-label="{label}">{back}{body}</svg>\n')


def save(name, data):
    open(os.path.join(HERE, name), "w").write(data)
    print("wrote brand/" + name)


def main():
    for old in ["modconcepts-mark.svg", "modconcepts-mark-light.svg", "modconcepts-mark-96.png"]:
        p = os.path.join(HERE, old)
        if os.path.exists(p):
            os.remove(p)
    w, h, b = logo()
    save("modconcepts-logo.svg", svg(w, h, b))
    w, h, b = logo(CHARCOAL, SPARK_ON_LIGHT, CHARCOAL, STEEL_ON_LIGHT)
    save("modconcepts-logo-light.svg", svg(w, h, b))
    w, h, b = logo()
    pad_x, pad_y = 110, 70
    save("modconcepts-banner.svg", svg(w + 2 * pad_x, h + 2 * pad_y, f'<g transform="translate({pad_x} {pad_y})">{b}</g>',
                                       CHARCOAL))
    save("modconcepts-icon.svg", svg(64, 64, icon(), label="ModConcepts icon", out_w=512))
    save("modconcepts-icon-light.svg", svg(64, 64, icon(CHARCOAL, SPARK_ON_LIGHT, LIGHT_BG, STEEL_ON_LIGHT),
                                           label="ModConcepts icon", out_w=512))
    w, h, b = header()
    save("modconcepts-header.svg", svg(w, h, b))
    # the plugins draw the header from a PNG at twice its size (design/build_skin.py: header)
    if shutil.which("rsvg-convert"):
        os.system("rsvg-convert -z 2 '%s' -o '%s'" % (os.path.join(HERE, "modconcepts-header.svg"),
                                                       os.path.join(HERE, "modconcepts-header-2x.png")))
        print("wrote brand/modconcepts-header-2x.png")
    else:
        print("rsvg-convert not found: brand/modconcepts-header-2x.png left as it is")


if __name__ == "__main__":
    main()
