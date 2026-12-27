#!/usr/bin/env python3
"""Draws everything: the ships, the Guardians, the nebulas, the planets, the paintings, the lettering.

  .venv/bin/python tools/gen_art.py [--sheet DIR]

Writes, all of it committed, so that a build needs neither numpy nor pillow:
  images/art.bin          the pictures every sector has: art_t in src/xram.h, by the ART_ offsets in src/gen/assets.h
  images/sector<n>.bin    a sector's nebula (tiles and map), planet and Guardian, and their palettes (sector_file_t)
  images/pic_<name>.bin   a painting: 120 palettes, one for every two lines, then 320 x 240 in 4 bits
  images/text.bin         the font, with a palette for each of its lines; images/banners.bin the big letters
  images/stars.bin        the stars' tiles and map
  src/gen/assets.h        where it all is

The models are in models.py, drawn by sdf.py. The paintings are the Atari game's cover art, images/art/.
"""
import math
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lettering  # noqa: E402
import models  # noqa: E402
from sdf import KEY, TOP, fbm, noise3, outline, render, rot, shrink  # noqa: E402

FONT = "/System/Library/Fonts/Supplemental/Impact.ttf"
BLACK = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def mix(a, b, t):
    return a + (b - a) * t


def rgb555(c, opaque=True):
    r, g, b = (int(min(31, max(0, round(float(v) * 31 / 255)))) for v in c)
    return r | g << 6 | b << 11 | (0x20 if opaque else 0)


def words(v):
    return struct.pack(f"<{len(v)}H", *v)


def pal16(c):
    """Clear, then 15 colours (0 to 255)"""
    c = [rgb555(v) for v in c]
    return words([0] + c + [0x20] * (15 - len(c)))


def pack2(a):
    a = np.asarray(a, int).reshape(-1, 4)
    return (a[:, 0] << 6 | a[:, 1] << 4 | a[:, 2] << 2 | a[:, 3]).astype(np.uint8).tobytes()


def pack4(a):
    a = np.asarray(a, int).reshape(-1, 2)
    return (a[:, 0] << 4 | a[:, 1]).astype(np.uint8).tobytes()


def kmeans(x, k, rounds=25, power=0.6, seed=1):
    """k colours for the rows of x: begun at the ones farthest apart, so small bright things keep theirs"""
    x = np.asarray(x, float)
    u, inv, n = np.unique((x / 4).round(), axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    p = np.stack([np.bincount(inv, x[:, j]) / n for j in range(x.shape[1])], -1)
    n = n ** power
    c = [p[np.argmax(n)]]
    d = ((p - c[0]) ** 2).sum(1)
    while len(c) < min(k, len(p)):
        c.append(p[np.argmax(d * n)])
        d = np.minimum(d, ((p - c[-1]) ** 2).sum(1))
    c = np.array(c)
    for _ in range(rounds):
        at = ((p ** 2).sum(1)[:, None] - 2 * p @ c.T + (c ** 2).sum(1)[None]).argmin(1)
        for j in range(len(c)):
            if (at == j).any():
                c[j] = np.average(p[at == j], axis=0, weights=n[at == j])
    return c


class Art:
    """Pictures (h x w x 4, 0 to 1) that share 15 colours"""

    def __init__(self, pics, colours=15):
        self.pics = pics
        self.centres = kmeans(np.concatenate([p[p[..., 3] > 0][:, :3] for p in pics]) * 255, colours)
        self.idx = []
        for p in pics:
            a = np.zeros(p.shape[:2], int)
            on = p[..., 3] > 0
            a[on] = 1 + ((p[on][:, None, :3] * 255 - self.centres[None]) ** 2).sum(-1).argmin(1)
            self.idx.append(a)
        self.data = b"".join(pack4(a.ravel()) for a in self.idx)
        self.pal = pal16(self.centres)


def draw(model, w, h, line=True, **k):
    a = shrink(render(model, w, h, **k), 5)
    return outline(a) if line else a


def squeeze(model, size, w, h, **k):
    """A model of that size, made w x h, whatever its shape was"""
    a = render(model, w, round(size[1] * w / size[0]), scale=size[0] / w, **k)
    a = np.concatenate([a[..., :3] * a[..., 3:], a[..., 3:]], -1)
    tall = np.stack([np.array(Image.fromarray(a[..., c].astype(np.float32)).resize((w * 5, h * 5), Image.BOX)) for c in range(4)], -1)
    tall[..., :3] /= np.maximum(tall[..., 3:], 1e-6)
    return outline(shrink(tall, 5))


# ---------------------------------------------------------------- fire: 1 smoke to 15 white, for a palette each

RAMPS = dict(
    fire=("1c0c24", "4a1430", "8c1c24", "d83c10", "ff7810", "ffb828", "ffec78", "ffffff"),
    ice=("0c0c30", "14246c", "1c50b8", "2090f0", "40d0ff", "98f0ff", "d8ffff", "ffffff"),
    warp=("180830", "3c1068", "7020b0", "b040e8", "e070ff", "ffa8ff", "ffe0ff", "ffffff"),
    bolt=("043028", "086048", "10a068", "30e080", "80ffa0", "c0ffc8", "f0fff0", "ffffff"),
)


def ramp(name):
    c = [rgb(v) for v in RAMPS[name]]
    return pal16([mix(c[int(t)], c[min(7, int(t) + 1)], t % 1) for t in (k / 14 * 7 for k in range(15))])


def grid(w, h):
    y, x = np.mgrid[0:h, 0:w] + .5
    return x - w / 2, y - h / 2


def heat(v):
    """0 clear, then 1 to 15"""
    h, w = v.shape
    d = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] - .5
    return np.where(v > .03, np.clip(np.floor(v * 15 + d * .8 + .5), 1, 15), 0).astype(int)


def explosion(k):
    """32 x 32, of 8: it flares, billows and tears apart"""
    x, y = grid(32, 32)
    t = k / 7
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    pts = np.stack([x / 6 + 9, y / 6 + 9, np.full_like(x, t * 2.2)], -1)
    n = fbm(pts, 21, 3)
    spokes = noise3(np.stack([np.cos(a) * 2.4 + 5, np.sin(a) * 2.4 + 5, np.full_like(x, 3.0 + t)], -1), 5)
    R = 5 + 12.5 * (1 - (1 - t) ** 2.4)
    body = np.clip((R * (.72 + .5 * spokes) - r) / (R * .55), 0, 1)
    v = body * (1.25 - 1.05 * t) + (n - .5) * (.35 + 1.0 * t) * (body > 0)
    v = np.where((body > 0) & (n > .18 + .48 * t ** 1.5), np.maximum(v, .07), 0)
    if k == 0:
        v = np.clip(1.5 - r / 7, 0, 1)
    return heat(np.clip(v, 0, 1))


def puff(k):
    """8 x 8: a glowing dot, of 4, big to small"""
    x, y = grid(8, 8)
    r = np.hypot(x, y)
    size = (4.2, 3.4, 2.5, 1.6)[k]
    return heat(np.clip(1.12 - (r / size) ** 1.6, 0, 1) * (1, .9, .75, .55)[k])


def shot(k):
    x, y = grid(8, 8)
    r = np.hypot(x, y)
    return heat(np.clip(1.35 - r / (3.6, 2.9)[k], 0, 1))


def bolt(heading, twin):
    """12 x 12, headed as the ship is, or the other way"""
    x, y = grid(12, 12)
    a = math.radians(heading * 11.25)
    along, across = x * math.sin(a) - y * math.cos(a), x * math.cos(a) + y * math.sin(a)
    v = np.zeros((12, 12))
    for off in ((-3.3, 3.3) if twin else (0,)):
        d = np.hypot(np.maximum(np.abs(along) - 3.4, 0), across - off)
        v = np.maximum(v, np.clip(1.45 - d / 1.5, 0, 1))
    return heat(v)


def bubble(k):
    """The shield, struck: 40 x 40 in 2 bits"""
    x, y = grid(40, 40)
    r = np.hypot(x, y)
    d = np.tile(BAYER, (10, 10))
    v = np.clip(1 - np.abs(r - 17.6) / (1.7, 2.6)[k], 0, 1) * (1, .62)[k] + np.clip((r - 7) / 24, 0, 1) * (r < 18) * (.62, .3)[k]
    return np.where(r > 19.5, 0, np.where(v > .75, 3, np.where(v > .3 + d * .3, 2, np.where(v > .06 + d * .5, 1, 0))))


def arrow(k):
    """16 x 16 in 2 bits, headed up and a sixteenth further round each: 5, and flipping makes the rest"""
    S = 8
    a = math.radians(k * 22.5)
    pts = [(0, -7), (6, 5), (0, 2.4), (-6, 5)]
    im = Image.new("L", (16 * S, 16 * S))
    ImageDraw.Draw(im).polygon([((x * math.cos(a) - y * math.sin(a) + 8) * S, (x * math.sin(a) + y * math.cos(a) + 8) * S) for x, y in pts], fill=255)
    on = np.asarray(im.resize((16, 16), Image.BOX)) > 110
    p = np.pad(on, 1)
    near = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    x, y = grid(16, 16)
    return np.where(on, np.where(x * math.cos(a) + y * math.sin(a) < 0, 3, 2), np.where(near, 1, 0))     # one side in the light


def orb(k):
    """An energy orb, 16 x 16, of 4"""
    x, y = grid(16, 16)
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    out = np.zeros((16, 16, 4))
    core = np.clip(1.25 - r / 4.6, 0, 1)
    ring = np.clip(1.1 - np.abs(r - 6.1) / 1.0, 0, 1) * (.35 + .65 * (np.cos(2 * (a - k * math.pi / 4)) > .1))
    v = np.maximum(core, ring)
    c = rgb("108830")[None, None] * (1 - v[..., None]) + rgb("f0ff90")[None, None] * v[..., None]
    c = np.where((core > .85)[..., None], 255, c)
    out[..., :3] = c / 255
    out[..., 3] = (v > .25) | (r < 4.8)
    return out


# ---------------------------------------------------------------- the sectors

SECTORS = [
    dict(name="THE BLOCKADE", neb=("1c5c9c", "2cb0a8", "3838a0"), amount=.50, planet="ocean", seed=11),
    dict(name="THE PICKET LINE", neb=("7830b0", "d050a0", "2c3cb0"), amount=.52, planet="ringed", seed=23),
    dict(name="THE ASTEROID BELT", neb=("a05828", "d89040", "583070"), amount=.50, planet="crater", seed=37),
    dict(name="THE GAUNTLET", neb=("187858", "70b840", "184878"), amount=.52, planet="ice", seed=41),
    dict(name="THE INNER RING", neb=("a02870", "4040c8", "e06868"), amount=.56, planet="storm", seed=59),
    dict(name="THE FLAGSHIP", neb=("a82420", "f07828", "501848"), amount=.60, planet="sun", seed=67),
]
NEB_W, NEB_H = 384, 256       # bigger than the screen, so nothing is on it twice


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def nebula(st):
    """It wraps"""
    y, x = np.mgrid[0:NEB_H, 0:NEB_W] / NEB_H
    s = st["seed"]
    p = lambda f, z, ox=0, oy=0: np.stack([x * f + ox, y * f + oy, np.full_like(x, z)], -1)
    wx, wy = fbm(p(4, .3), s, 4, (6, 4)) - .5, fbm(p(4, 7.7), s + 10, 4, (6, 4)) - .5
    a = fbm(p(4, 2.1, 2.2 * wx, 2.2 * wy), s + 20, 5, (6, 4))
    b = fbm(p(4, 5.5, -1.8 * wy, 1.8 * wx), s + 30, 5, (6, 4))
    c = fbm(p(2, 9.1, wx, wy), s + 40, 4, (3, 2))
    ridge = 1 - np.abs(2 * fbm(p(4, 3.3, 1.6 * wy, 2.6 * wx), s + 50, 5, (6, 4)) - 1)
    c1, c2, c3 = (rgb(v) for v in st["neb"])
    level = 1 - st["amount"]
    d = smooth(level - .06, level + .34, a * .6 + c * .4)
    out = rgb("04040e") + c3 * (.32 * smooth(.38, .72, b))[..., None] + c1 * (.80 * d)[..., None] + c2 * (.85 * d * smooth(.80, .99, ridge))[..., None]
    out = out + rgb("ffffff") * (.10 * d * smooth(.93, 1, ridge))[..., None]
    return np.minimum(out * .62, 165)


def tiles(im, many=256):
    """im as many 8 x 8 tiles of 16 colours: (map, tiles, palette)"""
    h, w = NEB_H // 8, NEB_W // 8
    b = im.reshape(h, 8, w, 8, 3).transpose(0, 2, 1, 3, 4).reshape(h * w, 192)
    rng = np.random.default_rng(4)
    c = b[rng.choice(len(b), many, False)].copy()
    c[0] = rgb("04040e").repeat(64).reshape(3, 64).T.ravel()
    for _ in range(40):
        at = ((b ** 2).sum(1)[:, None] - 2 * b @ c.T + (c ** 2).sum(1)[None]).argmin(1)
        count = np.bincount(at, minlength=many)
        for j in range(many):
            if count[j]:
                c[j] = b[at == j].mean(0)
            else:                                   # to the worst one
                e = ((b - c[at]) ** 2).sum(1)
                c[j] = b[e.argmax()]
    px = c.reshape(many, 8, 8, 3)
    pal = kmeans(im.reshape(-1, 3)[::7], 16, power=.45)
    pal = pal[pal.sum(1).argsort()]
    gap = np.sqrt(((pal[:, None] - pal[None]) ** 2).sum(-1) + 1e9 * np.eye(16)).min(1).mean()
    d = (np.tile(BAYER, (2, 2)) - .5)[None, :, :, None] * gap * 1.1
    idx = ((px[:, :, :, None] + d[..., None] - pal[None, None, None]) ** 2).sum(-1).argmin(-1)
    return at.reshape(h, w), idx, pal


PLANET = 128


def planet(kind, seed):
    """128 x 128 x 4"""
    S = 2
    N = PLANET * S
    x, y = grid(N, N)
    x, y = x / S, -y / S
    R = dict(ringed=39, sun=60).get(kind, 58)
    r = np.hypot(x, y)
    on = r < R
    z = np.sqrt(np.maximum(R * R - r * r, 0))
    n = np.stack([x, y, z], -1) / R
    tilt = rot(0, 24) @ rot(2, 18)
    q = n @ tilt
    lat = q[..., 1]
    f = lambda s, o=5, k=0: fbm(q * s + 13 + k, seed + k, o)
    light = np.array([-.62, .60, .50])
    diff = np.clip(n @ (light / np.linalg.norm(light)) * 1.12 + .02, 0, 1)
    col = np.zeros((N, N, 3))
    if kind == "ocean":
        land = f(2.2)
        col = mix(rgb("0c3c88"), rgb("2474c0"), smooth(.3, .52, land)[..., None])
        col = np.where((land > .53)[..., None], mix(rgb("3c8848"), rgb("a89860"), smooth(.54, .68, land)[..., None]), col)
        col = mix(col, rgb("f0f8ff"), (smooth(.5, .66, f(3.1, 5, 3) + .1 * np.abs(lat)))[..., None])
        col = mix(col, rgb("f4fcff"), smooth(.80, .88, np.abs(lat) + .1 * land)[..., None])
    elif kind == "ringed":
        b = lat * 5.5 + 1.1 * f(2.4)
        col = mix(rgb("c88848"), rgb("f4dca0"), (.5 + .5 * np.sin(b * 3.1))[..., None])
        col = mix(col, rgb("8c4c38"), smooth(.5, .9, .5 + .5 * np.sin(b * 5.3 + 2))[..., None] * .7)
    elif kind == "crater":
        col = mix(rgb("a04818"), rgb("f09848"), f(3)[..., None])
        rng = np.random.default_rng(seed)
        for _ in range(46):
            c = rng.normal(size=3)
            c /= np.linalg.norm(c)
            s = rng.uniform(.05, .26)
            d = np.sqrt(((n - c) ** 2).sum(-1)) / s
            col = np.where((d < 1)[..., None], col * (.62 + .1 * np.clip(d, 0, 1))[..., None], col)
            lip = (np.abs(d - 1.02) < .14)
            side = ((n - c) @ np.array([-.7, .7, 0])) / s
            col = np.where(lip[..., None], col * (1 + .42 * np.clip(-side, -1, 1))[..., None], col)
    elif kind == "ice":
        a = f(2.0)
        cracks = np.abs(2 * f(3.2, 5, 4) - 1)
        col = mix(rgb("6cb0d0"), rgb("eefcff"), smooth(.35, .62, a)[..., None])
        col = mix(rgb("1c6078"), col, smooth(.02, .12, cracks)[..., None])
    elif kind == "storm":
        b = lat * 7 + 2.6 * f(1.9)
        col = mix(rgb("4c2890"), rgb("c070d8"), (.5 + .5 * np.sin(b * 2.2))[..., None])
        col = mix(col, rgb("ffb8c8"), (smooth(.80, 1, .5 + .5 * np.sin(b * 3.7 + 1)) * .8)[..., None])
        eye = np.sqrt(((q - np.array([.35, -.32, .88])) ** 2 * np.array([1, 3.4, 1])).sum(-1))
        col = mix(rgb("ff5068"), col, smooth(.10, .24, eye)[..., None])
    else:
        a = f(3.4, 6)
        col = mix(rgb("d83408"), rgb("ffd040"), smooth(.32, .62, a)[..., None])
        col = mix(rgb("fff8c8"), col, smooth(.03, .16, np.abs(2 * f(2.4, 5, 5) - 1))[..., None])
    if kind == "sun":
        col = col * (.52 + .55 * (z / R))[..., None]
    else:
        air = dict(ocean="60b0ff", ringed="ffd890", crater="ff9050", ice="a0f0ff", storm="e080ff")[kind]
        col = col * (.05 + .95 * diff)[..., None] + rgb(air) * (((1 - n[..., 2]) ** 3) * diff * .9)[..., None]
    col = np.clip(col, 0, 255) * .62        # it's behind everything
    alpha = on.astype(float)
    if kind == "ringed":
        t = math.radians(-20)
        u, v = x * math.cos(t) - y * math.sin(t), (x * math.sin(t) + y * math.cos(t)) / .27
        d = np.hypot(u, v)
        ring = (d > 46) & (d < 63) & ~((d > 54.6) & (d < 56.4))
        front = (x * math.sin(t) + y * math.cos(t)) < 0
        shadow = (u * .62 - v * .4 > 12) & ~front & (np.abs(u) < 60) & (d < 63) & (r < R * 1.55)
        tone = mix(rgb("6c4c38"), rgb("f0d8a8"), noise3(np.stack([d * .55, d * 0, d * 0], -1), 3)[..., None]) * .85
        tone = np.where(shadow[..., None], tone * .3, tone)
        put = ring & (front | ~on)
        col, alpha = np.where(put[..., None], tone, col), np.where(put, 1, alpha)
    return shrink(np.concatenate([col / 255, alpha[..., None]], -1), S)


def dithered(p, colours=15):
    """A picture in 15 colours, dithered: (indices, palette)"""
    on = p[..., 3] > 0
    c = kmeans(p[on][:, :3] * 255, colours, power=.5)
    gap = np.sqrt(((c[:, None] - c[None]) ** 2).sum(-1) + 1e9 * np.eye(len(c))).min(1).mean()
    h, w = on.shape
    d = (np.tile(BAYER, (h // 4, w // 4)) - .5)[..., None] * gap * .8
    idx = 1 + (((p[..., :3] * 255 + d)[:, :, None] - c[None, None]) ** 2).sum(-1).argmin(-1)
    return np.where(on, idx, 0), c


# Each with its model's size, and its own. On the 7800 they're 16 units or 32 wide, and as many lines high: 32 x 20 to 64 x 40 of our
# pixels. That's what can be hit; these are only a little more.
GUARDIANS = [(models.sentry, (48, 48), 40, 28, TOP), (models.warship, (80, 40), 72, 28, TOP), (models.crab, (48, 48), 40, 28, TOP), (models.twin, (80, 56), 72, 32, TOP),
             (lambda k: models.skull(k, False), (80, 80), 72, 48, TOP), (lambda k: models.skull(k, True), (112, 80), 72, 48, TOP)]
BOSS_FRAMES = 3


# ---------------------------------------------------------------- the stars

def stars():
    """A map of 32 x 32 tiles, 2 bits: 1 dim, 2 middling, 3 bright"""
    rng = np.random.default_rng(8)
    t = np.zeros((32, 8, 8), int)
    for k in range(1, 24):                          # one dot
        t[k, rng.integers(8), rng.integers(8)] = 1 + (k % 5 > 1) + (k % 5 > 3)
    for k in range(24, 29):                         # two
        t[k, rng.integers(4), rng.integers(8)], t[k, 4 + rng.integers(4), rng.integers(8)] = 1, 2
    for k in range(29, 32):                         # a sparkle
        y, x = rng.integers(2, 6), rng.integers(2, 6)
        for d in (-1, 1):
            t[k, y + d, x] = t[k, y, x + d] = 1 + (k == 31)
        t[k, y, x] = 3
    m = np.where(rng.random((32, 32)) < .13, rng.integers(1, 29, (32, 32)), 0)
    for _ in range(5):
        m[rng.integers(32), rng.integers(32)] = rng.integers(29, 32)
    return pack2(t.ravel()) + m.astype(np.uint8).tobytes(), t, m


# ---------------------------------------------------------------- the paintings

def mend(a, boxes):
    """Paints over what's bright in each box, from what's round it: (x0, y0, x1, y1, how bright, how many pixels more)"""
    for x0, y0, x1, y1, bright, more in boxes:
        s = a[y0:y1, x0:x1]
        bad = s.min(-1) > bright
        m = Image.fromarray((bad * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * more + 1))
        bad = np.asarray(m) > 0
        bad[[0, -1]] = bad[:, [0, -1]] = False
        s[bad] = s[~bad].mean(0)
        for _ in range(600):
            avg = (np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)) / 4
            s[bad] = avg[bad]
    return a


def painting(name):
    im = np.asarray(Image.open(ROOT / f"images/art/{name}.png").convert("RGB"), float).copy()
    if name == "hero":
        im = mend(im, HERO_MARKS)
        art = Image.fromarray(im[58:58 + 562, 62:62 + 900].astype(np.uint8)).resize((320, 200), Image.LANCZOS)
        out = np.zeros((240, 320, 3)) + rgb("04041a")
        out[:200] = np.asarray(art, float)
        fade = smooth(196, 158, np.arange(240) + .5)[:, None, None]
        out = out * (.06 + .94 * fade) + rgb("04041a") * (.94 - .94 * fade)
        # the cover's own lettering: it stands on something dark
        src = np.asarray(Image.open(ROOT / "images/art/hero.png").convert("RGB"), float)[818:918, 50:975].copy()
        src[:5] = src[:, 919:] = 0
        for poly in LOGO_GAPS:                      # where the cover's frame shows between the letters
            gap = Image.new("L", (925, 100))
            ImageDraw.Draw(gap).polygon(poly, fill=1)
            src[np.asarray(gap) > 0] = 0
        logo = np.asarray(Image.fromarray(src.astype(np.uint8)).resize((296, 34), Image.LANCZOS), float)
        a = smooth(38, 80, logo.max(-1))[..., None]
        shade = np.asarray(Image.fromarray((np.pad(a[..., 0], ((8, 8), (12, 12))) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2.5)), float)[..., None] / 255
        out[158:208, 0:320] *= 1 - .85 * shade
        out[166:200, 12:308] = mix(out[166:200, 12:308], logo, a)
        sub = Image.new("L", (320 * 4, 14 * 4))
        f, x = ImageFont.truetype(BLACK, 10 * 4), 0
        text = "STARFIGHTER"
        wide = sum(f.getlength(c) for c in text) + 26 * (len(text) - 1)
        x = (1280 - wide) / 2
        for c in text:
            ImageDraw.Draw(sub).text((x, 0), c, font=f, fill=255)
            x += f.getlength(c) + 26
        s = np.asarray(sub.resize((320, 14), Image.BOX), float)[..., None] / 255
        tone = np.stack([mix(rgb("fff4c0"), rgb("ff8030"), k / 13) for k in range(14)])[:, None]
        out[199:213] = mix(out[199:213], tone, s)
        return out
    x0, y0, x1, y1 = dict(flagship=(0, 256, 1024, 1024), action=(8, 265, 852, 898))[name]
    out = np.asarray(Image.fromarray(im[y0:y1, x0:x1].astype(np.uint8)).resize((320, 240), Image.LANCZOS), float).copy()
    if name == "flagship":                          # some dark for the text
        out *= (.25 + .75 * smooth(240, 196, np.arange(240) + .5))[:, None, None]
    else:
        out *= (.30 + .70 * smooth(4, 60, np.arange(240) + .5))[:, None, None]
        out *= (.35 + .65 * smooth(240, 205, np.arange(240) + .5))[:, None, None]
    return out


# On the ship: the Atari's signs. This isn't an Atari
LOGO_GAPS = [[(0, 0), (38, 0), (28, 30), (18, 50), (0, 54)], [(97, 20), (118, 20), (118, 48), (105, 48)], [(502, 20), (536, 20), (543, 48), (502, 48)]]
HERO_MARKS = [(296, 118, 352, 176, 150, 3), (588, 352, 630, 396, 165, 3)]


def paint(im):
    """120 palettes and 320 x 240: every two lines have 16 colours of their own"""
    pals, idx, work = [], np.zeros((240, 320), int), im.copy()
    for b in range(120):
        near = im[max(0, 2 * b - 1):2 * b + 3].reshape(-1, 3)
        pals.append(np.round(np.clip(kmeans(near, 16, rounds=14, power=.75), 0, 255) * 31 / 255) * 255 / 31)
    for y in range(240):
        p = pals[y // 2]
        row = work[y]
        for x in range(320):
            v = row[x]
            k = ((p - v) ** 2).sum(1).argmin()
            idx[y, x] = k
            e = np.clip(v - p[k], -40, 40) * .8
            if x < 319:
                row[x + 1] += e * 7 / 16
            if y < 239:
                work[y + 1, x] += e * 5 / 16
                if x:
                    work[y + 1, x - 1] += e * 3 / 16
                if x < 319:
                    work[y + 1, x + 1] += e / 16
    view = np.stack([pals[y // 2][idx[y]] for y in range(240)])
    return b"".join(words([rgb555(c) for c in p] + [0x20] * (16 - len(p))) for p in pals) + pack4(idx.ravel()), view


# ---------------------------------------------------------------- the lettering

STRIP = 4


def banner(text, theme):
    """A line of big leaning letters, 256 x 24 in 2 bits, in strips of 4 lines with a palette each; the palettes first. 1 is the edge"""
    W, H = lettering.BANNER_W, lettering.BANNER_H
    f = ImageFont.truetype(FONT, 24 * 4)
    im = Image.new("L", (W * 6, 40 * 4))
    x = 0
    for ch in text:                                 # a little apart, for the edges
        ImageDraw.Draw(im).text((20 + x, 0), ch, font=f, fill=255)
        x += int(f.getlength(ch)) + 9
    ref = f.getbbox("H")
    im = im.crop((20, ref[1] - 2, 20 + x, ref[3] + 4)).resize((min(W - 16, round(x / 4 * 1.12)) * 4, 20 * 4), Image.LANCZOS)
    big = Image.new("L", (W * 4, H * 4))
    big.paste(im, ((W * 4 - im.width) // 2, 2 * 4))
    big = big.transform(big.size, Image.AFFINE, (1, .2, -.2 * 12 * 4, 0, 1, 0), Image.BILINEAR)
    a = np.asarray(big.resize((W, H), Image.BOX)) > 120
    g = np.pad(a, 2)
    edge = sum(np.roll(g, (dy, dx), (0, 1)) for dy in (-1, 0, 1, 2) for dx in (-1, 0, 1, 2))[2:-2, 2:-2] > 0
    c = [rgb(v) for v in lettering.THEMES[theme]]
    shade = lambda v: mix(c[0], c[1], v / 11) if v < 11 else mix(c[1], c[2], (v - 11) / 10)
    img, pals, view = b"", [], np.zeros((H, W, 3))
    for y in range(0, H, STRIP):
        pals += [0, rgb555(rgb("08081c")), rgb555(shade(y + 1)), rgb555(shade(y + 3))]
        px = np.where(a[y:y + STRIP], np.array([2, 2, 3, 3])[:, None], np.where(edge[y:y + STRIP], 1, 0))
        img += b"".join(pack2(px[:, x:x + 64].ravel()) for x in range(0, W, 64))
        view[y:y + STRIP] = np.array([rgb("202040"), rgb("08081c"), shade(y + 1), shade(y + 3)])[px]
    return words(pals) + img, view


def font():
    """A page a line: 128 glyphs, its palette, and room for what gfx.c keeps there"""
    g, p = lettering.glyphs(), lettering.palettes(rgb, mix, rgb555)
    return b"".join(g[l].tobytes() + words(p[l]) + bytes(96) for l in range(8))


# ---------------------------------------------------------------- putting it together

TURNS = 16


def pictures(what):
    """Jobs, for a process each"""
    down = rot(0, 52).T                             # the saucers are seen from in front
    turn = lambda k, n: (rot(2, 25) @ rot(1, 360 * k / n) @ rot(0, 12)).T
    if what == "ship":
        return Art([draw(models.ship, 24, 24, view=rot(2, k * 11.25).T, scale=1.17, light=TOP, rim_power=.1, ambient=.34) for k in range(17)])
    # As big beside the ship as on the 7800, where it's 16 pixels wide, a fighter 12, an interceptor 16, and the asteroid 32. Here it's 20
    if what == "gold":
        return Art([draw(models.saucer(k, True), 16, 12, view=rot(0, 62).T, scale=1.45) for k in range(4)])
    if what == "green":
        return Art([draw(models.saucer(k, False), 20, 12, view=rot(0, 60).T, scale=1.16) for k in range(4)])
    if what == "rocks":
        return Art([draw(models.rock(), 40, 40, view=turn(k, TURNS), scale=.655) for k in range(TURNS)])
    if what == "pebbles":
        return Art([draw(models.rock(5, 6), 16, 16, view=turn(k, 3), line=False, light=KEY) for k in range(3)])
    if what == "prizes":
        return Art([draw(models.relic(k), 16, 16, view=(rot(1, 20) @ rot(0, -12)).T) for k in range(5)] + [orb(k) for k in range(4)] + [draw(models.heart, 12, 12)])
    if isinstance(what, int):
        st = SECTORS[what]
        f, size, w, h, light = GUARDIANS[what]
        return (tiles(nebula(st)), dithered(planet(st["planet"], st["seed"])), Art([squeeze(f(k), size, w, h, light=light)[:, :w // 2] for k in range(BOSS_FRAMES)]))
    return paint(painting(what))


def main():
    out = ROOT / "images"
    (ROOT / "src/gen").mkdir(parents=True, exist_ok=True)
    look = Path(sys.argv[sys.argv.index("--sheet") + 1]) if "--sheet" in sys.argv else None
    defs, blob = [], b""

    def put(name, data, each=None):
        nonlocal blob
        defs.append(f"#define ART_{name} {len(blob)}")
        if each:
            defs.append(f"#define ART_{name}_SIZE {each}")
        blob += data + bytes(len(data) & 1)

    paintings = ["hero", "flagship", "action"]
    todo = [*paintings, *range(6), "ship", "rocks", "gold", "green", "pebbles", "prizes"]
    with ProcessPoolExecutor() as pool:
        done = dict(zip(todo, pool.map(pictures, todo)))
    ship, gold, green, rocks, pebbles, prizes = (done[k] for k in ("ship", "gold", "green", "rocks", "pebbles", "prizes"))
    fx = [explosion(k) for k in range(8)]

    # these stay while a painting is shown, and the rest is under it
    put("RELIC", b"".join(pack4(a) for a in prizes.idx[:5]), 128)
    put("ORB", b"".join(pack4(a) for a in prizes.idx[5:9]), 128)
    put("HEART", pack4(prizes.idx[9]))
    put("PUFF", b"".join(pack4(puff(k)) for k in range(4)), 32)
    defs.append(f"#define ART_KEEP {len(blob)}")
    put("SHIP", ship.data, 24 * 24 // 2)
    put("GOLD", gold.data, 96)
    put("GREEN", green.data, 120)
    put("ROCK", rocks.data, 800)
    put("PEBBLE", pebbles.data, 128)
    put("BOOM", b"".join(pack4(a) for a in fx), 512)
    put("SHOT", b"".join(pack4(shot(k)) for k in range(2)), 32)
    put("BOLT", b"".join(pack4(bolt(k, t)) for t in (False, True) for k in range(9)), 72)
    put("BUBBLE", b"".join(pack2(bubble(k)) for k in range(2)), 400)
    put("ARROW", b"".join(pack2(arrow(k)) for k in range(5)), 64)
    (out / "art.bin").write_bytes(blob)

    dim = lambda p, f: pal16(p.centres * f)
    pals = [("SHIP", ship.pal), ("ALERT", pal16(ship.centres * .45 + rgb("ff2020") * .6)), ("GOLD", gold.pal), ("GREEN", green.pal), ("ROCK", rocks.pal), ("PEBBLE", dim(pebbles, .55)),
            ("FLASH", pal16([rgb("ffffff")] * 15)), ("PRIZE", prizes.pal), ("GHOST", pal16(prizes.centres * .12 + rgb("1c2444")))] + [(k.upper(), ramp(k)) for k in RAMPS]
    pals += [("BUBBLE", words([0, rgb555(rgb("1848c0")), rgb555(rgb("40a0ff")), rgb555(rgb("e0f8ff"))]) + bytes(24)), ("ARROW", words([0, rgb555(rgb("180410")), rgb555(rgb("f03828")), rgb555(rgb("ffd050"))]) + bytes(24))]
    (out / "pals.bin").write_bytes(b"".join(p for _, p in pals))

    boss_max, sheets, bosses = 0, [], []
    files = []
    for i, st in enumerate(SECTORS):
        (m, t, pal), (pl, pc), g = done[i]
        _, _, w, h, _ = GUARDIANS[i]
        quarters = b"".join(pack4(pl[y:y + 64, x:x + 64]) for y in (0, 64) for x in (0, 64))
        files.append((m.astype(np.uint8).tobytes() + pack4(t.ravel()) + words([rgb555(c) for c in pal]) + pal16(pc) + g.pal + quarters, g.data))
        boss_max = max(boss_max, len(g.data))
        bosses.append((w, h))
        if look:
            v = pal[t[m]].transpose(0, 2, 1, 3, 4).reshape(NEB_H, NEB_W, 3).copy()
            p = np.vstack([[0, 0, 0], pc])[pl]
            s = v[10:138, 20:148]
            s[pl > 0] = p[pl > 0]
            for k in range(BOSS_FRAMES):
                b = np.concatenate([g.idx[k], g.idx[k][:, ::-1]], 1)
                s = v[165:165 + h, 10 + k * (w + 8):10 + k * (w + 8) + w]
                s[b > 0] = g.centres[b[b > 0] - 1]
            sheets.append(v)
    for i, (a, b) in enumerate(files):
        (out / f"sector{i + 1}.bin").write_bytes(a + b.ljust(boss_max, b"\0"))

    data, _, _ = stars()
    (out / "stars.bin").write_bytes(data)
    (out / "text.bin").write_bytes(font())
    letters = [banner(*v) for v in lettering.BANNERS]
    (out / "banners.bin").write_bytes(b"".join(b for b, _ in letters))
    views = []
    for name in paintings:
        b, v = done[name]
        (out / f"pic_{name}.bin").write_bytes(b)
        views.append(v)

    c = lambda t, nm, v: f"static const {t} {nm}[{len(v)}] = {{{', '.join(map(str, v))}}};"
    h = ["/* Generated by tools/gen_art.py: do not edit by hand. */", "#ifndef ASSETS_H", "#define ASSETS_H", "", "/* In art.bin */", *defs, f"#define ART_BYTES {len(blob)}", "",
         "/* Palettes of 16 colours, in the order of pals.bin */", "enum { " + ", ".join(f"PAL_{n}" for n, _ in pals) + ", PAL_FIXED };", "",
         f"#define BOSS_BYTES {boss_max}", f"#define BOSS_FRAMES {BOSS_FRAMES}", f"#define ROCK_TURNS {TURNS}", f"#define NEB_W {NEB_W}", f"#define NEB_H {NEB_H}", f"#define PLANET {PLANET}", f"#define BANNER_W {lettering.BANNER_W}", f"#define BANNER_H {lettering.BANNER_H}",
         "/* Lettering, in the order of banners.bin */", "enum { " + ", ".join("BANNER_" + "".join(ch if ch.isalnum() else "_" for ch in t).strip("_") for t, _ in lettering.BANNERS) + " };", "",
         "#ifdef ASSET_TABLES", c("uint8_t", "boss_w", [w for w, _ in bosses]), c("uint8_t", "boss_h", [h for _, h in bosses]),
         "static const char *const sector_name[6] = {" + ", ".join(f'"{s["name"]}"' for s in SECTORS) + "};", "#endif", "", "#endif", ""]
    (ROOT / "src/gen/assets.h").write_text("\n".join(h))
    print(f"art {len(blob)}, guardian {boss_max}, sector file {len(files[0][0]) + boss_max}, palettes {len(pals)}")

    if look:
        look.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.vstack([np.hstack(sheets[:3]), np.hstack(sheets[3:])]).astype(np.uint8)).save(look / "sectors.png")
        if views:
            Image.fromarray(np.hstack(views).astype(np.uint8)).save(look / "paintings.png")
        S = np.zeros((320, 400, 3)) + rgb("0c0a20")
        x = y = high = 0

        def show(idx, pal):
            nonlocal x, y, high
            if x + idx.shape[1] > 400:
                x, y, high = 0, y + high + 2, 0
            raw = struct.unpack("<16H", pal[:32])
            c = np.array([[(v & 31) * 8, (v >> 6 & 31) * 8, (v >> 11) * 8] for v in raw])
            s = S[y:y + idx.shape[0], x:x + idx.shape[1]]
            s[idx > 0] = c[idx[idx > 0]]
            x, high = x + idx.shape[1] + 2, max(high, idx.shape[0])
        P = dict(pals)
        for a, n in ((ship, "SHIP"), (gold, "GOLD"), (green, "GREEN"), (rocks, "ROCK"), (pebbles, "PEBBLE"), (prizes, "PRIZE")):
            for i in a.idx:
                show(i, P[n])
        for n in ("FIRE", "WARP"):
            for a in fx:
                show(a, P[n])
        for k in range(4):
            show(puff(k), P["ICE"])
        for k in range(2):
            show(shot(k), P["FIRE"])
        for k in (0, 3, 8):
            show(bolt(k, False), P["BOLT"])
            show(bolt(k, True), P["BOLT"])
        for k in range(2):
            show(bubble(k), P["BUBBLE"])
        for k in range(5):
            show(arrow(k), P["ARROW"])
        Image.fromarray(S.astype(np.uint8)).resize((1600, 1280), 0).save(look / "art.png")
        Image.fromarray(np.vstack([v for _, v in letters]).astype(np.uint8)).save(look / "letters.png")


if __name__ == "__main__":
    main()
