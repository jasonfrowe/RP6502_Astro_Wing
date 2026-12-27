#!/usr/bin/env python3
"""Generate Astro Wing's sound effects: PSG streams, and PCM samples.

An effect is one or two PSG voices, each a list of steps (step_t in src/sfx.c): so many
60 Hz frames with the channel's registers set one way and its pitch sliding. The big
moments are samples instead. From 6502 Driver's.

The PSG's channels 0 and 1 are the engine's (src/sfx.c); the effects have 2-7.

Writes:
  music/sfx.bin          the PSG streams, loaded at XRAM_SFX_DATA
  src/gen/sfx_ids.h      an id per effect, its lane and its voices' offsets
  music/pcm/<name>.wav   the samples, 22050 Hz mono, 16-bit: the build packs these (mkpcm.py),
                         so they can be edited or replaced. Existing ones are kept without --pcm.

Usage: python3 tools/gen_sfx.py [--pcm]
"""

import math
import random
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATE = 22050

SINE, SQUARE, SAW, TRI, NOISE = range(5)
RESTART = 0x80

# The PSG's tables: levels, and the ms that a full change of volume takes.
LEVEL = [256, 204, 168, 142, 120, 102, 86, 73, 61, 50, 40, 31, 22, 14, 7, 0]
ATTACK = [2, 8, 16, 24, 38, 56, 68, 80, 100, 250, 500, 800, 1000, 3000, 5000, 8000]
DECAY = [6, 24, 48, 72, 114, 168, 204, 240, 300, 750, 1500, 2400, 3000, 9000, 15000, 24000]


class Voice:
    """level and sustain: 0 loud to 15 silent. attack, decay, release: 0 fast to 15 slow."""

    def __init__(self, wave, level, attack=0, sustain=15, decay=8, release=3, duty=255, pan=0):
        self.regs = dict(wave=wave, level=level, attack=attack, sustain=sustain, decay=decay, release=release,
                         duty=duty, pan=pan)
        self.steps = []

    def to(self, hz, frames, end=None, new=False, **regs):
        """Hold hz for some frames, or slide to end over them. new starts a new note."""
        self.regs.update(regs)
        slide = round((end - hz) * 3 / frames) if end else 0
        self.steps.append((frames, slide, round(hz * 3), new or not self.steps, dict(self.regs)))
        return self

    def notes(self, freqs, frames):
        for f in freqs:
            self.to(f, frames, new=True)
        return self

    def louder(self, gain):
        """The same voice, its levels as near to gain times as loud as they go."""
        def level(n):
            return min(range(16), key=lambda i: abs(LEVEL[i] - LEVEL[n] * gain)) if n < 15 else 15
        v = Voice(**self.regs)
        v.steps = [(*s[:4], dict(s[4], level=level(s[4]["level"]), sustain=level(s[4]["sustain"]))) for s in self.steps]
        return v

    def stream(self):
        out = b""
        for frames, slide, freq, new, r in self.steps:
            assert 0 < frames < 128 and 0 <= freq + slide * frames < 65536 and -32768 <= slide < 32768
            out += struct.pack("<BhHBBBBB", frames | (RESTART if new else 0), slide, freq, r["duty"],
                               r["level"] << 4 | r["attack"], r["sustain"] << 4 | r["decay"],
                               r["wave"] << 4 | r["release"], (r["pan"] * 2 & 0xFE) | 1)
        return out + b"\0"

    def render(self):
        """What the PSG makes of it, near enough, at RATE."""
        rng, out, vol, phase, state = random.Random(1), [], 0.0, 0.0, "a"
        spf = RATE // 60
        tail = (0, 0, self.steps[-1][2], False, dict(self.steps[-1][4]))
        for frames, slide, freq, new, r in self.steps + [tail]:
            if new:
                state = "a"
            if frames == 0:
                state, frames = "r", DECAY[r["release"]] * 60 // 1000 + 1
            top, low, w, d = LEVEL[r["level"]], LEVEL[r["sustain"]], r["wave"], r["duty"] / 256
            up, down = 256000 / ATTACK[r["attack"]] / RATE, 256000 / DECAY[r["decay" if state != "r" else "release"]] / RATE
            for k in range(frames * spf):
                phase = (phase + (freq + slide * (k // spf)) / 3 / RATE) % 1
                if w == NOISE:
                    s = rng.uniform(-1, 1) if phase <= d else -1
                elif w == SQUARE:
                    s = 1 if phase <= d else -1
                elif w == SAW:
                    s = 1 - 2 * phase if phase <= d else -1
                elif abs(phase - 0.5) > d / 2:
                    s = -1
                else:
                    s = -math.cos(2 * math.pi * phase) if w == SINE else 1 - 4 * abs(phase - 0.5)
                out.append(s * vol / 256)
                if state == "a":
                    vol += up
                    if vol >= top:
                        vol, state = top, "d"
                else:
                    vol = max(vol - down, low if state == "d" else 0)
        return out


def add(*parts):
    """Lists of samples together, the shorter ones ending early."""
    out = [0.0] * max(map(len, parts))
    for p in parts:
        for i, v in enumerate(p):
            out[i] += v
    return out


def loudness(x):
    """The RMS of the loudest 50 ms."""
    n, best = RATE // 20, 0
    x = x + [0.0] * max(0, n - len(x))
    for i in range(0, len(x) - n + 1, n // 3):
        w = x[i:i + n]
        m = sum(w) / n
        best = max(best, sum((v - m) ** 2 for v in w) / n)
    return math.sqrt(best)


def matched(voices, target):
    """The voices as loud as target: between them their levels only say how they balance."""
    gain, best = 1.0, (1e9, voices)
    for _ in range(4):
        now = [v.louder(gain) for v in voices]
        got = loudness(add(*(v.render() for v in now))) * 32767 * 63 / 256
        best = min(best, (abs(got - target), now), key=lambda t: t[0])
        gain *= target / got
    return best[1]


# ---------------------------------------------------------------- the PSG's

def laser():
    """Ours: a chirp with a hard edge"""
    return (Voice(SQUARE, 5, sustain=12, decay=4, release=4, duty=70).to(1900, 3, 1100).to(1100, 5, 330),
            Voice(SAW, 7, sustain=13, decay=4, release=4, duty=200).to(2400, 2, 1500).to(1500, 5, 420))


def zap():
    """Theirs: lower, and it wobbles"""
    return (Voice(SAW, 6, sustain=12, decay=5, release=5).to(900, 3, 500).to(620, 3, 380).to(460, 4, 210),
            Voice(SQUARE, 8, sustain=13, decay=5, release=5, duty=60).to(450, 5, 240).to(300, 5, 105))


def lob():
    """The Flagship throws a rock"""
    return (Voice(NOISE, 4, sustain=12, decay=7, release=7).to(300, 14, 1500),
            Voice(TRI, 3, sustain=12, decay=7, release=6).to(70, 14, 240))


def spark():
    """A shot into a Guardian's armour"""
    return (Voice(NOISE, 4, sustain=13, decay=3, release=4).to(5200, 6, 2400),
            Voice(SQUARE, 6, sustain=13, decay=4, release=4, duty=40).to(1480, 2).to(990, 5, 700))


def tick():
    """And into a rock: nothing"""
    return (Voice(NOISE, 6, sustain=14, decay=2, release=3).to(2600, 4, 1200), Voice(TRI, 5, sustain=14, decay=3, release=3).to(330, 4, 190))


def select():
    return Voice(SINE, 6, sustain=12, decay=4, release=4).to(740, 3).to(1109, 4, new=True),


def orb():
    """Energy: up a chord"""
    n = (523.25, 659.25, 783.99, 1046.5, 1318.5)
    return (Voice(SQUARE, 7, sustain=11, decay=6, release=8, duty=90).notes(n, 4), Voice(SINE, 4, sustain=9, decay=7, release=9).notes([f * 2 for f in n], 4))


def start():
    n = (392, 523.25, 783.99)
    return (Voice(SAW, 7, sustain=11, decay=7, release=8).notes(n, 5), Voice(SQUARE, 6, sustain=10, decay=7, release=9, duty=100).notes([f * 2 for f in n], 5))


def alarm():
    """The shields are nearly gone"""
    return (Voice(SQUARE, 7, sustain=8, decay=6, release=4, duty=128).to(988, 6).to(740, 6), Voice(SINE, 6, sustain=8, decay=6, release=4).to(1976, 6).to(1480, 6))


def warning():
    """A Guardian: a siren, three times"""
    a = Voice(SAW, 5, sustain=6, decay=8, release=8)
    b = Voice(SQUARE, 6, sustain=7, decay=8, release=8, duty=70)
    for _ in range(3):
        a.to(220, 14, 466, new=True).to(466, 12)
        b.to(330, 14, 699, new=True).to(699, 12)
    return a, b


def tally():
    return Voice(SQUARE, 8, sustain=14, decay=3, release=3, duty=60).to(1568, 2),


def extra():
    n = (659.25, 783.99, 1318.5, 1046.5, 1174.66, 1568)
    return (Voice(SQUARE, 6, sustain=11, decay=6, release=9, duty=100).notes(n, 6), Voice(TRI, 4, sustain=10, decay=6, release=9).notes([f * .5 for f in n], 6))


# The lanes: two PSG voices each, and one lane's effects cut off no other's. Each effect with its loudness.
PSG = [
    ("GUN", ((laser, 2100),)),
    ("HIT", ((zap, 1700), (lob, 2400), (spark, 1900), (tick, 1300))),
    ("CHIME", ((select, 1800), (orb, 2300), (start, 2600), (alarm, 1700), (warning, 2800), (tally, 1100), (extra, 2600))),
]


# ---------------------------------------------------------------- samples

def sweep(a, b, n, curve=1.0):
    """The phase of a tone going from a to b Hz over n samples."""
    out, p = [], 0.0
    for i in range(n):
        p += 2 * math.pi * a * (b / a) ** ((i / n) ** curve) / RATE
        out.append(p)
    return out


def lowpass(x, a, b):
    """Two poles, the cutoff going from a to b Hz."""
    out, p, q = [], 0.0, 0.0
    for i, v in enumerate(x):
        g = 1 - math.exp(-2 * math.pi * a * (b / a) ** (i / len(x)) / RATE)
        p += g * (v - p)
        q += g * (p - q)
        out.append(q)
    return out


def noise(n, seed):
    r = random.Random(seed)
    return [r.gauss(0, 1) for _ in range(n)]


def fall(i, tau):
    return math.exp(-i / RATE / tau)


def blast(secs, f0, f1, c0, c1, tau, seed):
    """An explosion: noise that darkens as it dies, over a falling thump."""
    n = int(secs * RATE)
    body = [v * fall(i, tau) / math.sqrt(c0 * (c1 / c0) ** (i / n)) for i, v in enumerate(lowpass(noise(n, seed), c0, c1))]
    top = max(map(abs, body))
    thump, crack = sweep(f0, f1, n, 0.5), noise(n, seed + 1)
    return [math.tanh(1.5 * (body[i] / top + 0.8 * math.sin(thump[i]) * fall(i, tau * 1.1) + 0.15 * crack[i] * fall(i, 0.012)))
            for i in range(n)]


def after(secs, gain, x):
    return [0.0] * int(secs * RATE) + [gain * v for v in x]


def boom():
    """A fighter"""
    return blast(0.6, 210, 42, 7000, 260, 0.13, 11)


def blow():
    """An interceptor: smaller, and brighter"""
    return blast(0.45, 320, 60, 9000, 500, 0.09, 31)


def bits(x, many, seed, first, lo, hi):
    r = random.Random(seed)
    out = list(x)
    for _ in range(many):
        at, hz, g = int(r.uniform(first, len(x) / RATE - .1) * RATE), r.uniform(lo, hi), r.uniform(0.05, 0.16)
        for i in range(min(1800, len(x) - at)):
            out[at + i] += g * fall(i, 0.018) * math.sin(2 * math.pi * hz * i / RATE) * math.sin(3.7 * math.pi * hz * i / RATE)
    return out


def wreck():
    """Our ship, and what's left of it"""
    return bits(add(blast(1.5, 180, 28, 6000, 140, 0.34, 17), after(.16, .7, blast(1.2, 140, 30, 3500, 150, 0.3, 19))), 16, 5, .3, 900, 3200)


def doom():
    """A Guardian: one after another, and the last goes on and on"""
    x = [0.0] * int(2.6 * RATE)
    for t, g, seed in ((0, .6, 41), (.22, .65, 43), (.40, .7, 47), (.62, 1.1, 53)):
        x = add(x, after(t, g, blast(1.9, 170, 24, 6500, 110, 0.18 if t < .6 else 0.46, seed)))
    return bits(x[:int(2.6 * RATE)], 22, 7, .7, 700, 2600)


def warp():
    """A Guardian leaves one place for another: a sweep up that folds into one down"""
    n = int(.75 * RATE)
    up, ring, air = sweep(90, 1500, n, .7), sweep(140, 2300, n, .7), noise(n, 61)
    out = []
    for i in range(n):
        t = i / n
        env = min(1, t * 5) * (1 - t) ** 1.2
        out.append(env * (math.sin(up[i] + 2.6 * math.sin(ring[i])) + .3 * math.sin(up[i] * .5)) + .10 * air[i] * env * t)
    back = [v * (1 - i / n) for i, v in enumerate(out[::-1])]
    return add(out, after(.32, .8, back))[:int(.95 * RATE)]


def clang():
    """Into a rock: a thump, and the hull rings"""
    n = int(0.5 * RATE)
    low, hiss = sweep(150, 48, n, 0.6), lowpass(noise(n, 21), 3500, 400)
    ring = [sum(g * math.sin(2 * math.pi * hz * i / RATE) * fall(i, t) for hz, t, g in ((311, .14, 1), (497, .11, .7), (842, .08, .6), (1361, .05, .4))) for i in range(n)]
    return [math.tanh(1.7 * math.sin(low[i]) * fall(i, .09) + 1.6 * hiss[i] * fall(i, .04) + .5 * ring[i]) for i in range(n)]


def hurt():
    """The shield takes it: a buzz of sparks"""
    n = int(0.32 * RATE)
    p, z = sweep(520, 130, n, .6), noise(n, 71)
    return [math.tanh(2 * (math.sin(p[i] + 3 * math.sin(p[i] * 1.51)) * .7 + .35 * z[i] * (math.sin(2 * math.pi * 47 * i / RATE) > 0))) * fall(i, .09) for i in range(n)]


# In mkpcm.py's order (CMakeLists.txt); each with its loudness
PCM = {"boom": (boom, 3600), "blow": (blow, 3300), "wreck": (wreck, 5200), "doom": (doom, 5600), "warp": (warp, 3000), "clang": (clang, 4000), "hurt": (hurt, 3000)}


def save(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", round(max(-1, min(1, v)) * 32767)) for v in x))


def main():
    blob, rows = b"", []
    for lane, effects in PSG:
        for fn, target in effects:
            at = []
            for v in matched(fn(), target):
                at.append(len(blob))
                blob += v.stream()
            rows.append((fn.__name__.upper(), lane, at))
    (ROOT / "src/gen").mkdir(exist_ok=True)
    (ROOT / "music" / "sfx.bin").write_bytes(blob)

    for name, (fn, target) in PCM.items():
        folder = ROOT / "music" / "pcm"
        if (folder / f"{name}.wav").exists() and "--pcm" not in sys.argv:
            continue
        x = fn()
        n, gain = int(0.05 * RATE), target / loudness(x) / 32767
        save(folder / f"{name}.wav", [v * gain * min(1, (len(x) - i) / n) for i, v in enumerate(x)])  # to silence, without a click

    h = ["/* Generated by tools/gen_sfx.py: do not edit by hand. */", "#ifndef SFX_IDS_H", "#define SFX_IDS_H", "",
         "enum {", "    /* On the PSG */"]
    h += [f"    SFX_{name}," for name, _, _ in rows]
    h += ["    /* Samples, in the order of pcm.bin (CMakeLists.txt) */", "    SFX_PCM,"]
    h += [f"    SFX_{name.upper()}{' = SFX_PCM' if i == 0 else ''}," for i, name in enumerate(PCM)]
    h += ["    SFX_COUNT", "};", "", f"#define SFX_BLOB_SIZE {len(blob)}", "", "/* Two PSG voices each */", "enum {"]
    h += [f"    LANE_{lane}," for lane, _ in PSG]
    h += ["    LANE_COUNT", "};", "", "#ifdef SFX_TABLES", "#define SFX_NO_VOICE 0xFFFF", "static const struct {",
          "    uint8_t lane;", "    uint16_t voice[2]; /* offsets in the blob */", "} sfx_table[SFX_PCM] = {"]
    h += [f"    {{LANE_{lane}, {{{at[0]}, {at[1] if len(at) > 1 else 'SFX_NO_VOICE'}}}}}, /* {name} */"
          for name, lane, at in rows]
    h += ["};", "#endif", "", "#endif /* SFX_IDS_H */", ""]
    (ROOT / "src" / "gen" / "sfx_ids.h").write_text("\n".join(h))
    print(f"{len(rows)} PSG effects, {len(blob)} bytes; {len(PCM)} samples")


if __name__ == "__main__":
    main()
