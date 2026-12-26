#!/usr/bin/env python3
"""Generate the halftoned Napoleon plates from locally stored public-domain sources.

Sources are never fetched during a build. Run this only when replacing the art:
    python _src/artwork.py

Hero source: Antoine-Denis Chaudet, *Bust of Napoleon Bonaparte*, Museum voor
Schone Kunsten Gent. Photo: Dominique Provost / Art in Flanders, public domain.
Emblem source: Antonio Canova, *Bust of Napoleon I*, public domain.
See _src/ARTWORK.md for links and licensing.
"""
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "_src", ROOT / "assets"


def foreground_mask(im):
    """Lift the marble bust off its dark studio backdrop without eating face shadows."""
    rgb = np.asarray(im.convert("RGB"), dtype=float) / 255
    lum = 0.3 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]
    h, w = lum.shape
    yy = np.arange(h, dtype=float)[:, None]
    limit = (55 + 135 * (yy / h) ** 3.5) / 255
    low = lum < limit

    bg = np.zeros_like(low)
    queue = deque()
    for x in range(w):
        for y in (0, h - 1):
            if low[y, x] and not bg[y, x]:
                bg[y, x] = True
                queue.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if low[y, x] and not bg[y, x]:
                bg[y, x] = True
                queue.append((y, x))

    while queue:
        y, x = queue.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and low[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                queue.append((ny, nx))

    alpha = Image.fromarray((~bg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    cut = Image.new("RGB", im.size, (0, 0, 0))
    cut.paste(im.convert("RGB"), (0, 0), alpha)
    return cut


def halftone(src, out, width, cell, palette, gamma=1.0, thresh=0.06, scan=None, crop=None):
    im = Image.open(src).convert("RGB")
    if crop:
        im = im.crop(crop)
    h = int(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    rgb = np.asarray(im).astype(float) / 255
    lum = 0.3 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]
    scale = 4
    canvas = Image.new("RGBA", (width * scale, h * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    lo, hi = np.array(palette[0]), np.array(palette[1])
    for y in range(0, h, cell):
        for x in range(0, width, cell):
            v = lum[y:y + cell, x:x + cell].mean()
            if v < thresh:
                continue
            v = min(1, (v - thresh) / (1 - thresh)) ** gamma
            r = cell / 2 * 1.18 * np.sqrt(v)
            if r < 0.35:
                continue
            col = tuple((lo + (hi - lo) * v).astype(int)) + (255,)
            cx, cy = (x + cell / 2) * scale, (y + cell / 2) * scale
            if scan and ((y > h * scan and (y // cell) % 2 == 0) or (h * 0.40 < y < h * 0.43)):
                draw.rectangle([x * scale, cy - r * scale * 0.45, (x + cell) * scale, cy + r * scale * 0.45], fill=col)
            else:
                draw.ellipse([cx - r * scale, cy - r * scale, cx + r * scale, cy + r * scale], fill=col)
    canvas.resize((width, h), Image.LANCZOS).save(out, optimize=True, compress_level=9)
    print(out.relative_to(ROOT), (width, h))


def main():
    hero = foreground_mask(Image.open(SRC / "napoleon-source.jpg"))
    # Frame the bust against the bottom-right edge, like the reference plate.
    pad = 80
    framed = Image.new("RGB", (hero.width + pad * 2, hero.height + pad * 2), (0, 0, 0))
    framed.paste(hero, (pad, pad))
    hero = framed.crop((10, 6, 1339, 1956))
    hero.save(SRC / "napoleon-src.jpg", quality=95, optimize=True)
    halftone(SRC / "napoleon-src.jpg", OUT / "bust.png", 900, 5,
             [(58, 64, 74), (240, 242, 245)], gamma=1.22, thresh=0.09, scan=0.66)

    halftone(SRC / "emblem-source.jpg", OUT / "emblem.png", 420, 4,
             [(54, 60, 70), (236, 239, 243)], gamma=0.78, thresh=0.10,
             crop=(280, 100, 1280, 1439))


if __name__ == "__main__":
    main()
