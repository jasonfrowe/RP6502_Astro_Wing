"""A little renderer for the sprites: models are signed distance functions, lit and drawn from straight above. For gen_art.py.

A model is a function of points (N x 3) that gives parts: [(distance, material)]. x is right, y up the screen, z towards us.
A material is a colour, or a function of the points that gives one; GLOW ones shine by themselves."""
import numpy as np

KEY = np.array([-0.45, 0.75, 0.75]) / np.linalg.norm([-0.45, 0.75, 0.75])
TOP = np.array([0.0, 0.70, 0.75]) / np.linalg.norm([0.0, 0.70, 0.75])     # the same from both sides, for what's mirrored


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255


class Mat:
    def __init__(self, colour, shine=0.35, glow=0.0, hard=24):
        self.colour = rgb(colour) if isinstance(colour, str) else colour
        self.shine, self.glow, self.hard = shine, glow, hard


# ---------------------------------------------------------------- shapes

def length(p):
    return np.sqrt((p * p).sum(-1))


def sphere(p, c, r):
    return length(p - c) - r


def ellipsoid(p, c, r):
    q, r = p - np.asarray(c, float), np.asarray(r, float)
    k0, k1 = length(q / r), length(q / (r * r))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def capsule(p, a, b, r, r2=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba, pa = b - a, p - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return length(pa - h[:, None] * ba) - (r if r2 is None else r + (r2 - r) * h)


def box(p, c, half, r=0.0):
    q = np.abs(p - np.asarray(c, float)) - np.asarray(half, float) + r
    return length(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def torus(p, c, R, r, axis=2):
    q = p - np.asarray(c, float)
    o = [i for i in range(3) if i != axis]
    d = np.sqrt(q[:, o[0]] ** 2 + q[:, o[1]] ** 2) - R
    return np.sqrt(d * d + q[:, axis] ** 2) - r


def plate(p, poly, z, half, r=0.0):
    """A polygon in x and y, that thick"""
    v = np.asarray(poly, float)
    q = p[:, :2]
    d = np.full(len(p), 1e9)
    s = np.ones(len(p))
    j = len(v) - 1
    for i in range(len(v)):
        e, w = v[j] - v[i], q - v[i]
        b = w - e * np.clip((w @ e) / (e @ e), 0, 1)[:, None]
        d = np.minimum(d, (b * b).sum(-1))
        c = np.stack([q[:, 1] >= v[i, 1], q[:, 1] < v[j, 1], e[0] * w[:, 1] > e[1] * w[:, 0]])
        s[c.all(0) | (~c).all(0)] *= -1
        j = i
    d = s * np.sqrt(d)
    dz = np.abs(p[:, 2] - z) - half
    return np.minimum(np.maximum(d, dz), 0) + np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(dz, 0) ** 2) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    m = np.eye(3)
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
    return m


# ---------------------------------------------------------------- noise

def _hash(i, seed):
    h = (i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise3(p, seed=0, wrap=None):
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                c = i + (dx, dy, dz)
                if wrap:
                    c = np.stack([c[..., 0] % wrap[0], c[..., 1] % wrap[1], c[..., 2]], -1)
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(c, seed)
    return out


def fbm(p, seed=0, octaves=5, wrap=None):
    out, a = 0, 0.5
    for o in range(octaves):
        out = out + a * noise3(p, seed + o, wrap)
        p, a = p * 2, a / 2
        wrap = (wrap[0] * 2, wrap[1] * 2) if wrap else None
    return out / (1 - 0.5 ** octaves)


# ---------------------------------------------------------------- drawing

def render(model, w, h, view=np.eye(3), light=KEY, scale=1.0, ss=5, depth=40.0, ambient=0.26, rim="8060ff", rim_power=0.35, steps=70):
    """h x w x 4, 0 to 1. view turns the model. scale: units a pixel"""
    W, H = w * ss, h * ss
    x = ((np.arange(W) + .5) / ss - w / 2) * scale
    y = (h / 2 - (np.arange(H) + .5) / ss) * scale
    org = np.stack([np.tile(x, H), np.repeat(y, W), np.full(W * H, depth)], -1)
    inv = view                                              # p_model = p_world @ view (the transpose turns it back)
    dist = lambda q: np.min([d for d, _ in model(q @ inv)], axis=0)
    t = np.zeros(len(org))
    live = np.arange(len(org))
    hit = np.zeros(len(org), bool)
    for _ in range(steps):
        if not len(live):
            break
        p = org[live].copy()
        p[:, 2] -= t[live]
        d = dist(p)
        t[live] += d * 0.85
        done = d < 0.02 * scale
        hit[live[done]] = True
        live = live[~done & (t[live] < 2 * depth)]
    out = np.zeros((W * H, 4))
    idx = np.nonzero(hit)[0]
    if len(idx):
        p = org[idx].copy()
        p[:, 2] -= t[idx]
        e = 0.04 * scale
        n = np.stack([dist(p + np.eye(3)[k] * e) - dist(p - np.eye(3)[k] * e) for k in range(3)], -1)
        n /= np.maximum(length(n), 1e-9)[:, None]
        q = p @ inv
        parts = model(q)
        which = np.argmin([d for d, _ in parts], axis=0)
        col, shine, glow, hard = np.zeros((len(idx), 3)), np.zeros(len(idx)), np.zeros(len(idx)), np.ones(len(idx))
        for k, (_, m) in enumerate(parts):
            on = which == k
            if not on.any():
                continue
            c = m.colour
            col[on] = c(q[on]) if callable(c) else c
            shine[on], glow[on], hard[on] = m.shine, m.glow, m.hard
        diff = np.clip(n @ light, 0, 1)
        half = light + np.array([0, 0, 1.0])
        half /= np.linalg.norm(half)
        spec = np.clip(n @ half, 0, 1) ** hard * shine
        ao = np.clip(0.4 + 0.6 * dist(p + n * 1.2 * scale) / (1.2 * scale), 0.35, 1)
        edge = (1 - np.clip(n[:, 2], 0, 1)) ** 2 * rim_power * np.clip(0.5 - n @ light, 0, 1)
        lit = col * (ambient + 0.95 * diff)[:, None] * ao[:, None] + spec[:, None] + rgb(rim) * edge[:, None]
        out[idx, :3] = np.clip(lit * (1 - glow)[:, None] + col * glow[:, None], 0, 1)
        out[idx, 3] = 1
    return out.reshape(H, W, 4)


def shrink(a, ss, solid=0.5):
    """To pixels: the colour is the covered samples' mean; a pixel is there if enough of it is"""
    H, W = a.shape[0] // ss, a.shape[1] // ss
    a = a.reshape(H, ss, W, ss, 4)
    cover = a[..., 3].mean((1, 3))
    c = (a[..., :3] * a[..., 3:]).sum((1, 3)) / np.maximum(a[..., 3].sum((1, 3)), 1e-6)[..., None]
    return np.concatenate([c, (cover >= solid)[..., None]], -1)


def outline(a, colour="0a0818"):
    """A dark line round it, where there's room"""
    on = a[..., 3] > 0
    near = np.zeros_like(on)
    near[1:] |= on[:-1]
    near[:-1] |= on[1:]
    near[:, 1:] |= on[:, :-1]
    near[:, :-1] |= on[:, 1:]
    a = a.copy()
    line = near & ~on
    a[line, :3], a[line, 3] = rgb(colour), 1
    return a
