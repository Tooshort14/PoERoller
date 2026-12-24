"""Draws fonts/RollsSymbols.ttf: the three signs of the program that no free font on every Linux has (magnifier, hourglass, i in a circle).
Run: python tools/make_symbols.py (needs: pip install fonttools)."""
import math
import os

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "RollsSymbols.ttf")


def shape(pen, points):
    pen.moveTo(points[0])
    for p in points[1:]:
        pen.lineTo(p)
    pen.closePath()


def ring(pen, x, y, r, thick, n=48):
    at = lambda i, r: (round(x + r * math.cos(2 * math.pi * i / n)), round(y + r * math.sin(2 * math.pi * i / n)))
    shape(pen, [at(-i, r) for i in range(n)])
    if thick < r:
        shape(pen, [at(i, r - thick) for i in range(n)])


def magnifier(pen):
    ring(pen, 580, 860, 330, 95)
    shape(pen, [(360, 710), (60, 410), (130, 340), (430, 640)])


def hourglass(pen):
    for y in (150, 1210):
        shape(pen, [(180, y), (180, y + 90), (844, y + 90), (844, y)])
    shape(pen, [(250, 1210), (774, 1210), (774, 1100), (560, 725), (774, 350), (774, 240), (250, 240), (250, 350), (464, 725), (250, 1100)])
    shape(pen, [(340, 1140), (340, 1110), (512, 800), (684, 1110), (684, 1140)][::-1])


def info(pen):
    ring(pen, 512, 725, 470, 80)
    ring(pen, 512, 955, 62, 62)
    shape(pen, [(455, 460), (455, 830), (569, 830), (569, 460)])


def main():
    glyphs = {".notdef": lambda pen: None, "magnifier": magnifier, "hourglass": hourglass, "info": info}
    drawn = {}
    for name, draw in glyphs.items():
        pen = TTGlyphPen(None)
        draw(pen)
        drawn[name] = pen.glyph()
    f = FontBuilder(2048, isTTF=True)
    f.setupGlyphOrder(list(glyphs))
    f.setupCharacterMap({0x2315: "magnifier", 0x231B: "hourglass", 0x24D8: "info"})
    f.setupGlyf(drawn)
    f.setupHorizontalMetrics({n: (1024, getattr(drawn[n], "xMin", 0) or 0) for n in glyphs})
    f.setupHorizontalHeader(ascent=1600, descent=-448)
    f.setupNameTable({"familyName": "Rolls Symbols", "styleName": "Regular", "fullName": "Rolls Symbols", "psName": "RollsSymbols-Regular", "uniqueFontIdentifier": "RollsSymbols"})
    f.setupOS2(sTypoAscender=1600, sTypoDescender=-448, usWinAscent=1600, usWinDescent=448)
    f.setupPost()
    f.save(OUT)


if __name__ == "__main__":
    main()
