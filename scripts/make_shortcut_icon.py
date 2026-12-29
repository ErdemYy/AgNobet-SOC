"""Render apps/web/src/app/icon.svg (the AgNobet orbit mark) as a multi-size Windows icon.

Same geometry as the SVG (32x32 viewBox), drawn 32x supersampled with Pillow so no SVG renderer is
needed. The colours are read from the SVG, so the shortcut cannot keep an older palette than the
interface. Output: deploy/professional-live/agnobet.ico (16..256 px), used by the desktop shortcut.

Usage: python scripts/make_shortcut_icon.py
"""

import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "deploy" / "professional-live" / "agnobet.ico"
S = 1024 / 32  # supersample scale: viewBox unit -> pixels
SIZE = 1024
SVG = (ROOT / "apps" / "web" / "src" / "app" / "icon.svg").read_text(encoding="utf-8")


def colour(pattern):
    found = re.findall(pattern + r'="#([0-9a-f]{6})"', SVG)
    if len(found) != 1:
        raise SystemExit(f"icon.svg: {len(found)} colours for {pattern}")
    return tuple(bytes.fromhex(found[0]))


START, END = colour(r'offset="0" stop-color'), colour(r'offset="1" stop-color')
PLATE, CORE, MOON = colour(r'rx="7" fill'), colour(r'r="4\.4" fill'), colour(r'r="2\.1" fill')


def u(v):
    return round(v * S)


def render() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle(
        (0, 0, SIZE - 1, SIZE - 1), radius=u(7), fill=(*PLATE, 255)
    )

    # Orbit ring: ellipse rx=12.5 ry=6.2, stroke 2, rotated -28 deg around the centre, diagonal gradient.
    ring = Image.new("L", (SIZE, SIZE), 0)
    c, rx, ry, w = SIZE / 2, u(12.5), u(6.2), u(2)
    ImageDraw.Draw(ring).ellipse(
        (c - rx - w / 2, c - ry - w / 2, c + rx + w / 2, c + ry + w / 2), fill=255
    )
    ImageDraw.Draw(ring).ellipse(
        (c - rx + w / 2, c - ry + w / 2, c + rx - w / 2, c + ry - w / 2), fill=0
    )
    ring = ring.rotate(
        28, resample=Image.BICUBIC, center=(c, c)
    )  # PIL rotates counter-clockwise = SVG -28
    gradient = Image.new("RGBA", (SIZE, SIZE))
    gpx = gradient.load()
    for y in range(SIZE):
        for x in range(SIZE):
            t = (x + y) / (2 * (SIZE - 1))
            gpx[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(START, END, strict=True)) + (
                255,
            )
    img.paste(gradient, (0, 0), ImageChops.multiply(ring, img.getchannel("A")))

    draw = ImageDraw.Draw(img)
    r = u(4.4)
    draw.ellipse((c - r, c - r, c + r, c + r), fill=(*CORE, 255))
    dx, dy, dr = u(25.8), u(10.6), u(2.1)
    draw.ellipse((dx - dr, dy - dr, dx + dr, dy + dr), fill=(*MOON, 255))
    return img


if __name__ == "__main__":
    big = render().resize((256, 256), Image.LANCZOS)
    big.save(
        OUT,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(OUT)
