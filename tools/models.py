"""What's in the game, as sdf.py's models. Units are pixels."""
import numpy as np
from sdf import (Mat, box, capsule, ellipsoid, fbm, length, noise3, plate, rgb, smax, smin, sphere, torus)

WHITE, GREY, RED, BLUE, DARK = "f2f4fa", "8c94a8", "e02838", "2f62d8", "2a2e40"


def pick(*rows):
    """A colour by where it is: (test, colour)..., and the last is the rest"""
    def f(p):
        out = np.tile(rgb(rows[-1]), (len(p), 1))
        for test, c in reversed(rows[:-1]):
            out[test(p)] = rgb(c)
        return out
    return f


# ---------------------------------------------------------------- the M-78 Starfighter, nose up. 28 x 28

def ship(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    hull = smin(ellipsoid(q, (0, -1, 0), (2.7, 9.5, 2.3)), capsule(q, (0, 2, .3), (0, 11.6, 0), 1.9, .75), 1.2)
    wing = plate(q, [(1.5, 3.2), (10.6, -3.6), (10.6, -7.4), (1.5, -6.6)], -.4, .35, .25)
    fore = plate(q, [(1.2, 7), (4.0, 2.4), (1.2, 2.0)], 0, .3, .2)
    pods = capsule(q, (3.5, -8.4, .6), (3.5, -2.2, .6), 1.75, 1.5)
    cans = capsule(q, (11.1, -7.8, 0), (11.1, 3.6, 0), .95, .6)
    fin = box(q, (0, -7.4, 2.6), (.35, 2.6, 2.0), .1)
    glass = ellipsoid(q, (0, 2.4, 1.9), (1.35, 3.2, 1.25))
    jets = sphere(q, (3.5, -10.0, .6), 1.35)
    x, y = 0, 1
    return [(hull, Mat(pick((lambda p: (p[:, x] < 1.0) & (p[:, y] > 6.4) & (p[:, y] < 9.0), RED), (lambda p: (p[:, x] > 1.35) & (p[:, y] < 6), BLUE), WHITE), .5)),
            (wing, Mat(pick((lambda p: (p[:, x] > 6.8) & (p[:, x] < 9.0), RED), WHITE), .2)),
            (fore, Mat(BLUE, .2)),
            (pods, Mat(pick((lambda p: p[:, y] > -4.0, RED), (lambda p: p[:, y] < -7.6, DARK), "c4cad8"), .5)),
            (cans, Mat(pick((lambda p: p[:, y] > 2.2, RED), "b8c0d0"), .5)),
            (fin, Mat(RED, .3)), (glass, Mat("1c2c68", 1.0, hard=14)), (jets, Mat("50e8ff", 0, 1.0))]


# ---------------------------------------------------------------- the enemies: seen from above and in front

def saucer(phase, gold):
    """24 x 16. phase 0 to 3 runs the lights"""
    rim, top, under, lamp = ("ffd040", "e89818", "8a4a10", ("ff3030", "ffffff")) if gold else ("38d870", "149848", "0a4a2c", ("ff4060", "fff080"))

    def model(p):
        disc = smin(ellipsoid(p, (0, 0, 0), (10.4, 10.4, 2.1)), ellipsoid(p, (0, 0, .8), (6.4, 6.4, 2.8)), .8)
        keel = ellipsoid(p, (0, 0, -2.0), (5.0, 5.0, 2.2))
        dome = ellipsoid(p, (0, 0, 3.0), (3.7, 3.7, 3.3) if gold else (3.2, 3.2, 2.2))
        a = np.arctan2(p[:, 1], p[:, 0]) / (2 * np.pi) * 12
        ring = lambda q: np.where(((np.floor(np.arctan2(q[:, 1], q[:, 0]) / (2 * np.pi) * 12 + 60) + phase) % 4 < 1)[:, None], rgb(lamp[0]), rgb(lamp[1]) * .8)
        k = np.round(a) / 12 * 2 * np.pi
        lamps = length(p - np.stack([8.8 * np.cos(k), 8.8 * np.sin(k), np.full(len(p), .9)], -1)) - 1.05
        r = lambda q: np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        shell = Mat(lambda q: np.where((r(q) > 6.2)[:, None], rgb(rim), rgb(top)), .5)
        glass = Mat(pick((lambda q: q[:, 0] > .3, "28c860"), "f02040"), 1.0, .15, 12) if gold else Mat("a0ffe0", 1.0, .2, 10)
        return [(disc, shell), (keel, Mat(under, .2)), (dome, glass), (lamps, Mat(ring, 0, .85))]
    return model


def rock(seed=3, r=12.6):
    rng = np.random.default_rng(seed)
    pits = rng.normal(size=(11, 3))
    pits /= np.linalg.norm(pits, axis=1)[:, None]
    size = rng.uniform(2.0, 5.2, 11)

    def model(p):
        d = length(p * (1, 1.12, .95)) - r
        n = p / np.maximum(length(p), 1e-6)[:, None] * r
        d = d + 4.2 * (fbm(n / 9 + 7, seed, 3) - .5) * 1.5 + 1.0 * (noise3(n / 2.6 + 3, seed + 9) - .5)
        for c, s in zip(pits, size):
            d = smax(d, -(length(p - c * r * 1.02) - s * .62), .7)
        return [(d * .7, Mat(lambda q: rgb("b4947c") * (.55 + .8 * fbm(q / 5 + 20, seed + 5, 3))[:, None], .06))]
    return model


# ---------------------------------------------------------------- the Guardians

RED2, IRON, POD = "d02c34", "8890a4", "3468d8"


def eyes(at, r, colour="ff5070"):
    return lambda p: np.min([sphere(p, c, r) for c in at], axis=0)


def sentry(k):
    """Sector 1: an eye with four claws. 48 x 48"""
    def model(p):
        q = p.copy()
        q[:, :2] = np.abs(q[:, :2])
        d = (q[:, 0] + q[:, 1]) / 1.4142
        ball = sphere(p, (0, 0, 0), 12)
        lid = smax(sphere(p, (0, 0, 0), 13.4), -ellipsoid(p, (0, 0, 13), (9.6, [5.6, 3.6, 1.8][k], 9)), .8)
        claw = np.minimum(capsule(q, (8, 8, -2), (14.5, 14.5, 0), 3.2, 2.6), capsule(q, (14.5, 14.5, 0), (20.5, 13.5, 3), 2.2, .5))
        claw = np.minimum(claw, capsule(q, (14.5, 14.5, 0), (13.5, 20.5, 3), 2.2, .5))
        pod = sphere(q, (14, 14, 1.2), 3.6)
        iris = ellipsoid(p, (0, 0, 11.2), (4.4, 4.4, 2.4))
        pupil = ellipsoid(p, (0, 0, 13.2), (1.3, 3.0, 1.2))
        return [(ball, Mat("f6ead0", .6)), (lid, Mat(lambda r: rgb(RED2) * (.75 + .5 * noise3(r / 3 + 9))[:, None], .5)), (claw, Mat(IRON, .6)),
                (pod, Mat(POD, .7)), (iris, Mat("ff9020", .5, .75)), (pupil, Mat("200008", .2))]
    return model


def warship(k):
    """Sector 2: a wide cruiser that comes head on. 80 x 40"""
    def model(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        hull = smin(ellipsoid(q, (0, 0, 0), (17, 12, 9)), box(q, (13, 0, -1), (16, 5, 4), 2.5), 3)
        horn = np.minimum(capsule(q, (27, 1, 0), (36, 9, 2), 3.6, .7), capsule(q, (27, -1, 0), (36, -10, 2), 3.6, .7))
        pod = capsule(q, (24, -1, -2), (24, -1, 6), 5.6)
        gun = sphere(q, (24, -1, 9.5), 3.0)
        brow = capsule(q, (2.5, 3.4, 8.4), (13, 8.4, 4), 1.8)
        eye = ellipsoid(q, (7, 1.4, 7.6), (4.0, 2.2, 1.9))
        mouth = box(q, (0, -6.4, 7), (8, 1.7, 3), 1)
        teeth = np.minimum(capsule(q, (2.2, -4.6, 9), (2.2, -7.6, 9.2), 1.2, .4), capsule(q, (6.0, -4.6, 7.8), (6.0, -7.8, 8), 1.2, .4))
        ribs = pick((lambda r: (r[:, 0] > 14) & (np.floor(r[:, 0] / 1.6) % 2 < 1), "8c1822"), (lambda r: r[:, 1] > 7, "f05a50"), RED2)
        return [(smax(hull, -mouth, .8), Mat(ribs, .5)), (horn, Mat(IRON, .7)), (pod, Mat(POD, .6)), (gun, Mat(["ff9030", "ffe060", "fff8d0"][k], 0, .95)),
                (brow, Mat("90202c", .4)), (eye, Mat(["ffd040", "ffe880", "ffffff"][k], 0, 1.0)), (teeth, Mat("f4ecd8", .5)), (mouth + .5, Mat("180408", 0))]
    return model


def crab(k):
    """Sector 3: jaws. 48 x 48"""
    gape = [2, 9, 18][k]

    def model(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        shell = smin(ellipsoid(q, (0, 6, 0), (15, 11, 9)), ellipsoid(q, (10, 1, 0), (8, 8, 6)), 3)
        spikes = np.minimum(capsule(q, (6, 14, 0), (9, 21.5, 3), 2.2, .4), capsule(q, (14, 9, 0), (21.5, 14, 3), 2.4, .4))
        a = np.radians(gape)
        r = q - (10, -2, 0)
        r[:, 0], r[:, 1] = r[:, 0] * np.cos(a) + r[:, 1] * np.sin(a), -r[:, 0] * np.sin(a) + r[:, 1] * np.cos(a)
        jaw = np.minimum(capsule(r, (2, -2, 1), (3, -13, 2), 4.6, 3), capsule(r, (3, -13, 2), (-6.5, -19, 4), 3, .6))
        fang = np.minimum(capsule(r, (-1, -9, 4), (-5, -11, 5), 1.4, .4), capsule(r, (0, -13, 4), (-4.6, -14.6, 5), 1.3, .4))
        pod = sphere(q, (12.6, -3, 5), 4.2)
        eye = np.minimum(sphere(q, (4.4, 5, 8.2), 2.7), sphere(q, (10.8, 7, 5.4), 1.7))
        bands = lambda s: rgb(RED2) * np.where(np.floor((s[:, 1] - np.abs(s[:, 0]) * .3) / 2.4) % 2 < 1, 1.05, .66)[:, None]
        return [(shell, Mat(bands, .5)), (spikes, Mat(IRON, .7)), (jaw, Mat("b82430", .5)), (fang, Mat("f4ecd8", .5)), (pod, Mat(POD, .7)),
                (eye, Mat("b0ff50", 0, 1.0))]
    return model


def twin(k):
    """Sector 4: two hulls and what's between them. 80 x 56"""
    def model(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        hull = smin(capsule(q, (24, 17, 0), (24, -14, 0), 7.6, 5.6), ellipsoid(q, (24, -18, 0), (5.4, 8.5, 4)), 2)
        ribs = np.min([torus(q, (24, y, 0), 7.0, 1.3, 1) for y in (13, 5, -3, -11)], axis=0)
        fins = plate(q, [(28, 14), (38.5, 5), (38.5, -10), (28, -6)], 0, .8, .4)
        bar = np.minimum(capsule(q, (0, 7, -1), (22, 11, -1), 2.6), capsule(q, (0, -3, -1), (22, -7, -1), 2.6))
        core = sphere(p, (0, 2, 1), 9.4)
        cage = np.minimum(torus(p, (0, 2, 1), 10.2, 1.4, 1), torus(p, (0, 2, 1), 10.2, 1.4, 0))
        gun = sphere(q, (24, -23.5, 4), 2.8)
        eye = ellipsoid(q, (24, 8, 7.2), (3.2, 1.8, 1.6))
        hot = [("50b0ff", .75), ("90d8ff", .85), ("e8fbff", 1.0)][k]
        return [(hull, Mat(lambda r: rgb(RED2) * (.7 + .6 * noise3(r / 4 + 5))[:, None], .5)), (ribs, Mat("6a1420", .6)), (fins, Mat("a42030", .3)), (bar, Mat(IRON, .7)),
                (core, Mat(hot[0], .8, hot[1])), (cage, Mat(IRON, .8)), (gun, Mat("ffc040", 0, .95)), (eye, Mat("ffe060", 0, 1.0))]
    return model


def skull(k, big):
    """Sectors 5 and 6: a skull of iron. 64 x 72; the Flagship has engines at its sides, and is 112 wide. k opens its mouth"""
    drop = [0.0, 3.0, 6.5][k]
    bone = ("cc3a30", "7a1418") if big else ("8a90b8", "343a68")

    def model(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        head = smin(ellipsoid(q, (0, 11, 0), (21, 20, 17)), ellipsoid(q, (11, -2, 5), (9.5, 8, 9)), 5)
        head = smin(head, box(q, (0, -8, 6), (9.5, 6, 8), 4), 4)
        brow = capsule(q, (2.5, 6.6, 16.2), (17, 13.4, 9), 2.9, 2.2)
        sock = ellipsoid(q, (9.0, 3.4, 17), (6.6, 5.4, 9))
        nose = smin(capsule(q, (0, -2.0, 18), (2.6, -6.4, 16), .9, 1.9), sphere(q, (0, -1, 18), .6), .5)
        cheek = ellipsoid(q, (14.6, -5, 9), (3, 6, 3))
        head = smax(smin(smin(head, brow, 1.5), cheek, 3), -np.minimum(sock, nose), 1.0)
        r = q + (0, drop, 0)
        jaw = smin(box(r, (0, -26, 5), (9, 4, 7), 3.5), capsule(r, (15.5, -8 - drop * .0, 1), (11.5, -23, 4), 3.6, 4), 4)
        throat = ellipsoid(q, (0, -17 - drop / 2, 2), (11, 7 + drop / 2, 8))
        up = np.min([capsule(q, (x, -13.0, 14 - x * x * .035), (x, -16.8 - (2.6 if i == 2 else 0), 14.4 - x * x * .035), 1.75, .8) for i, x in enumerate((1.8, 5.2, 8.7))], axis=0)
        low = np.min([capsule(r, (x, -22.6, 13 - x * x * .035), (x, -19.0 + (1.6 if i == 2 else 0), 13.4 - x * x * .035), 1.7, .7) for i, x in enumerate((1.8, 5.2, 8.6))], axis=0)
        eye = sphere(q, (9.0, 3.4, 11.5), 3.0)
        halo = ellipsoid(q, (9.0, 3.4, 9.0), (5.6, 4.6, 3))
        tone = lambda s: (rgb(bone[0]) * (.72 + .55 * fbm(s / 6 + 11, 4, 3))[:, None]
                          * np.where((np.abs(s[:, 0] - 6 - 1.8 * np.sin(s[:, 1] * .7) - 1.0 * np.sin(s[:, 1] * 1.9)) < .5) & (s[:, 1] > 15), .4, 1)[:, None])
        parts = [(head, Mat(tone, .4)), (jaw, Mat(tone, .4)), (throat, Mat("14020a", 0)), (np.minimum(up, low), Mat("f0e6cc", .5)),
                 (eye, Mat("ffe8f0" if big else "f0ffff", 0, 1.0)), (halo, Mat("ff1848" if big else "20c0ff", 0, .8))]
        if big:
            body = smin(capsule(q, (20, 8, -6), (42, 8, -6), 10.5, 9), ellipsoid(q, (44, 8, -6), (10.5, 7.6, 7.6)), 2)
            ribs = np.min([torus(q, (x, 8, -6), 9.9, 1.5, 0) for x in (25, 30, 35)], axis=0)
            spike = np.minimum(capsule(q, (32, -1, -2), (47, -12, 4), 2.6, .5), capsule(q, (28, 17, -2), (43, 28, 2), 2.8, .5))
            vents = np.min([box(q, (x, 6, 3), (.9, 4.2, 2.6), .3) for x in (39.5, 43, 46.5)], axis=0)
            parts += [(body, Mat(lambda s: rgb("a82a2c") * (.7 + .6 * noise3(s / 4 + 5))[:, None], .5)), (ribs, Mat("5a1018", .5)), (spike, Mat("9098ac", .8)),
                      (vents, Mat(["ff7820", "ffa030", "ffe080"][k], 0, 1.0))]
        else:
            horn = np.minimum(capsule(q, (15, 22, 0), (25, 27, 4), 4.6, 3), capsule(q, (25, 27, 4), (29.5, 35, 9), 3, .5))
            pod = capsule(q, (23, -4, -4), (28, -4, 0), 5)
            parts += [(horn, Mat("d0c8b0", .5)), (pod, Mat(RED2, .6)), (sphere(q, (27, -4, 5), 2.6), Mat("ffd050", 0, 1.0))]
        return parts
    return model


# ---------------------------------------------------------------- the Relics of Power. 16 x 16

def relic(k):
    gold = Mat("ffc838", .9, .05, 10)

    def model(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        gem = lambda c, r, h, g=.35: (ellipsoid(p, c, r), Mat(h, 1.0, g, 10))
        if k == 0:      # the Seal: a stone in a frame
            return [(torus(p * (1, 1.15, 1), (0, 0, 0), 5.4, 1.5), gold), gem((0, 0, .5), (4.2, 3.6, 2.4), "ff3070")]
        if k == 1:      # the Crown
            c = np.min([capsule(q, (x, -2, 0), (x * 1.25, y, 0), 1.3, .7) for x, y in ((0, 5.5), (4.6, 5.0))], axis=0)
            return [(np.minimum(c, box(q, (0, -3.4, 0), (5.9, 1.9, 1.6), .6)), gold), gem((0, -3.2, 1.8), (1.6, 1.3, 1), "40e0ff"), (sphere(q, (4.4, -3.2, 1.6), 1.0), Mat("ff3050", .8, .4)),
                    (np.minimum(sphere(p, (0, 6, 0), 1.1), sphere(q, (5.8, 5.6, 0), 1.0)), Mat("ff3050", .8, .4))]
        if k == 2:      # the Chalice
            cup = smax(ellipsoid(p, (0, 3.2, 0), (5.6, 5.4, 4)), p[:, 1] - 4.6, .3)
            return [(np.minimum(np.minimum(cup, capsule(p, (0, -3, 0), (0, 0, 0), 1.0)), ellipsoid(p, (0, -5.2, 0), (4.4, 1.5, 3))), gold), gem((0, 4.7, .4), (4.4, 1.2, 2.8), "60ff90", .6)]
        if k == 3:      # the Star
            a = np.arctan2(p[:, 0], p[:, 1])
            s = 2 * np.pi / 5
            a = np.abs((a + s / 2) % s - s / 2)
            r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2)
            x, y = r * np.sin(a), r * np.cos(a)
            d = np.maximum((x * .81 + y * .45) - 3.3, np.abs(p[:, 2]) + (r * .28) - 2.6)
            return [(d * .7, gold), gem((0, 0, 2.2), (2.0, 2.0, 1.2), "a060ff", .5)]
        body = np.minimum(np.minimum(capsule(q, (0, -1, 0), (0, 1.4, 0), 2.1), sphere(p, (0, 5, 0), 2.2)), np.minimum(capsule(q, (1.6, 1.6, 0), (5.8, 4.4, .5), 1.1), capsule(q, (1, -2, 0), (2.8, -6.2, 0), 1.3)))
        return [(body, gold), gem((0, .8, 2), (1.3, 1.5, .9), "40ffd0", .6)]        # the Idol
    return model


def heart(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return [(smin(sphere(q, (2.4, 1.4, 0), 2.7), capsule(q, (2.0, .6, 0), (0, -3.6, 0), 2.2, .6), .8), Mat("ff2848", .9, .15, 10))]
