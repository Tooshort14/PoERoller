"""The icon of Rolls of Exile 1: the gold die of Rolls of Exile (the PoE2 app), with a red and orange orb.
Run: python tools/make_icon.py. Writes RollsOfExile1.ico (for the exe) and poe1_icon.py (the pictures the program shows: its window, its
place in the taskbar and Home). Give a folder to also get preview.png there. Drawn at 1024 px, then reduced to icon sizes."""
import base64
import io
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

S = 1024


def lerp(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def draw(size=S):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    T, UL, UR, C, LL, LR, B = (512, 120), (150, 330), (874, 330), (512, 540), (150, 750), (874, 750), (512, 960)
    top, left, right = [T, UR, C, UL], [UL, C, B, LL], [C, UR, LR, B]
    edge = (58, 44, 20, 255)
    # soft shadow
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(p[0] + 14, p[1] + 22) for p in (T, UR, LR, B, LL, UL)], fill=(0, 0, 0, 120))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)
    d.polygon(top, fill=(240, 212, 138, 255))
    d.polygon(left, fill=(201, 160, 74, 255))
    d.polygon(right, fill=(140, 106, 46, 255))
    for poly in (top, left, right):
        d.line(poly + [poly[0]], fill=edge, width=30, joint="curve")
    for p in (T, UL, UR, C, LL, LR, B):
        d.ellipse([p[0] - 15, p[1] - 15, p[0] + 15, p[1] + 15], fill=edge)
    # pips: three on the top face (squashed to the face), two on the right face
    def pip(cx, cy, rx, ry, col=(74, 56, 22, 255)):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    pip(512, 330, 46, 27)
    pip(370, 330, 40, 23)
    pip(654, 330, 40, 23)
    for u in (0.3, 0.7):                            # two pips on the right face, corner to corner
        cx, cy = 512 + 362 * u, 540 - 210 * u + 420 * u
        pip(cx, cy, 32, 42, (70, 52, 20, 255))
    # the orb: a glowing sphere on the left face
    ox, oy, r = 330, 645, 150
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([ox - r - 40, oy - r - 40, ox + r + 40, oy + r + 40], fill=(255, 120, 40, 170))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(26)))
    orb = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    for i in range(r, 0, -2):                       # radial gradient, lit from the top left
        t = i / r
        col = lerp((255, 226, 150), (168, 26, 12), t ** 0.75)
        off = (1 - t) * 0.35 * r
        od.ellipse([ox - i - off, oy - i - off, ox + i - off, oy + i - off], fill=col + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([ox - r, oy - r, ox + r, oy + r], fill=255)
    img.paste(orb, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.ellipse([ox - r, oy - r, ox + r, oy + r], outline=edge, width=18)
    # swirl and highlight: the orb's inner light
    d.arc([ox - r * 0.78, oy - r * 0.78, ox + r * 0.78, oy + r * 0.78], 300, 20, fill=(255, 206, 130, 220), width=12)
    d.ellipse([ox - r * 0.55, oy - r * 0.62, ox - r * 0.2, oy - r * 0.3], fill=(255, 255, 255, 220))
    return img


def png(im, n):
    out = io.BytesIO()
    im.resize((n, n), Image.LANCZOS).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def main(preview=None):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    big = draw()
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    ims = [big.resize((n, n), Image.LANCZOS) for n in sizes]
    ims[-1].save(os.path.join(root, "RollsOfExile1.ico"), sizes=[(n, n) for n in sizes])
    with open(os.path.join(root, "poe1_icon.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write('"""The program\'s icon as PNG pictures in base64. Made by tools/make_icon.py: change that, not this."""\n')
        for n in (64, 256):
            f.write(f'PNG_{n} = "{png(big, n)}"\n')
    if not preview:
        return
    sheet = Image.new("RGBA", (40 + sum(n + 24 for n in sizes), 2 * 300), (20, 22, 26, 255))      # on dark and on light
    ImageDraw.Draw(sheet).rectangle([0, 300, sheet.width, 600], fill=(235, 235, 235, 255))
    x = 20
    for n, im in zip(sizes, ims):
        for y0 in (0, 300):
            sheet.alpha_composite(im, (x, y0 + 150 - n // 2))
        x += n + 24
    sheet.save(os.path.join(preview, "preview.png"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
