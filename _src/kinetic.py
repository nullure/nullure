"""Animated dossier epithets, adapted from rjdotdev/rjdotdev/_src/kinetic.py.

The original 1.3s hold, 240ms quadratic dither/warp transitions and Fraunces
display face are retained. The two-word epithet wraps to preserve its letter
proportions; the animation sits behind the profile heading, not on top of it.
APNG keeps true RGBA transparency for both GitHub themes.
"""
import math
import pathlib
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WORDS = ['ARTIFICIAL INTELLIGENCE', 'OSINT', 'CYBERSECURITY']
S = 2
SIZE = 136 * S
BOX = (136 * S, 36 * S, 478 * S, 117 * S)
CELL = round(10 * 136 / 210 * S)
CLIP_R = 620 * S
TEXT_A, BURST_A = 0.32, 0.28
HOLD, HALF, STEP = 1300, 240, 30
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], float)
FONT = pathlib.Path(__file__).resolve().parent / 'fonts' / 'Fraunces-Variable.ttf'


def display_font(size):
    face = ImageFont.truetype(str(FONT), size)
    face.set_variation_by_axes([144, 500, 0, 0])
    return face


@lru_cache(maxsize=3)
def _word(word):
    # The two-line treatment avoids squeezing a 23-character phrase into a
    # slot originally designed for five to six letters.
    lines = ['ARTIFICIAL', 'INTELLIGENCE'] if word == WORDS[0] else [word]
    _, _, bw, bh = BOX
    lo, hi = 8, SIZE

    def dimensions(size):
        f = display_font(size)
        bounds = [f.getbbox(line) for line in lines]
        gap = round(size * 0.07)
        w = max(r - l for l, t, r, b in bounds)
        h = sum(b - t for l, t, r, b in bounds) + (len(lines) - 1) * gap
        return f, bounds, w, h, gap

    while lo < hi:
        mid = (lo + hi + 1) // 2
        _, _, w, h, _ = dimensions(mid)
        if w <= bw - 4 and h <= bh - 4:
            lo = mid
        else:
            hi = mid - 1
    f, bounds, w, h, gap = dimensions(lo)
    out = Image.new('L', (w + 4, h + 4), 0)
    d = ImageDraw.Draw(out)
    y = 2
    for line, (l, t, r, b) in zip(lines, bounds):
        d.text((2 - l, y - t), line, font=f, fill=255)
        y += b - t + gap
    return out


def layer(word, mix, rgb, text_a=TEXT_A):
    bx, by, bw, bh = BOX
    W, H = CLIP_R - bx + 40 * S, bh + 40 * S
    oy = by - 20 * S
    a = np.zeros((H, W), float)
    m = _word(word)
    s = math.sin(mix * math.pi)
    sx, sy = 1 + 0.1 * s, 1 - 0.07 * s
    w, h = max(1, round(m.width * sx)), max(1, round(m.height * sy))
    mask = m.resize((w, h), Image.Resampling.LANCZOS)
    cy = by + bh / 2 - oy
    px, py = 0, round(cy - h / 2)
    g = np.asarray(mask, float) / 255 * text_a * (1 - mix)
    x0, y0, x1, y1 = max(0, px), max(0, py), min(W, px + w), min(H, py + h)
    a[y0:y1, x0:x1] = g[y0-py:y1-py, x0-px:x1-px]
    if mix >= 0.02:
        dw, dh = m.width + 6 * S, m.height + 4 * S
        dy0 = round(cy - dh / 2)
        cols, rows = -(-dw // CELL), -(-dh // CELL)
        for gy in range(rows):
            thr = mix * (0.3 + 0.7 * math.sin((gy + 0.5) / rows * math.pi))
            for gx in range(cols):
                if (BAYER[gy % 4, gx % 4] + 0.5) / 16 < thr:
                    yA, xA = dy0 + gy * CELL, gx * CELL
                    blk = a[max(0, yA):max(0, yA + CELL - 1), xA:xA + CELL - 1]
                    blk[:] = BURST_A + blk * (1 - BURST_A)
    a[:, CLIP_R - bx:] = 0
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = rgb
    out[..., 3] = np.clip(a * 255 + .5, 0, 255).astype(np.uint8)
    out[..., :3][out[..., 3] == 0] = 0
    return Image.fromarray(out, 'RGBA'), (bx, oy)


def frame(base, word, mix, rgb, text_a=TEXT_A):
    im = base.copy()
    overlay, (x, y) = layer(word, mix, rgb, text_a)
    # Static labels and the nullure name stay above the ghosted wordmark.
    static = base.crop((x, y, x + overlay.width, y + overlay.height))
    overlay.alpha_composite(static)
    im.paste(overlay, (x, y))
    return im


def build(base_path, out_path, ink='#b9d3f4', words=WORDS, text_a=TEXT_A):
    rgb = tuple(int(ink[i:i+2], 16) for i in (1, 3, 5))
    base = Image.open(base_path).convert('RGBA')
    assert base.size == (900 * S, 520 * S), 'Unexpected hero dimensions'
    n = HALF // STEP
    frames, durs = [], []
    for i, word in enumerate(words):
        nxt = words[(i + 1) % len(words)]
        frames.append(frame(base, word, 0, rgb, text_a)); durs.append(HOLD)
        for k in range(1, n + 1):
            t = k / n
            frames.append(frame(base, word, t * t, rgb, text_a)); durs.append(STEP)
        for k in range(1, n):
            t = k / n
            frames.append(frame(base, nxt, 1 - (1 - t) ** 2, rgb, text_a)); durs.append(STEP)
    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=durs,
                   loop=0, disposal=0, blend=0, optimize=False, compress_level=6)
