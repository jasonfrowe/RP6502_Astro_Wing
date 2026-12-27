#!/usr/bin/env python3
"""The music: the Atari 7800 game's own four songs, played by the OPL2.

  python3 tools/gen_music.py            music/7800/*.vgm (Furnace's exports, for the POKEY) into music/*.vgm (YM3812)
  tools/hear_music.py                   plays both into WAVs, and compares them

Nothing here is composed. Each of the POKEY's four voices has a channel, which has the voice's pitch and volume at every frame, and a patch
that was searched for, among all the simple ones, as the nearest to that voice's wave: the square within 1 dB over 16 harmonics.
Then, quieter, on the channels left over: a sine under the bass, weight for the drums, a double of the tune a little sharp, and its echo.

The POKEY's distortions, by AUDC's top three bits:
  $A  a square, at 63920 / 2 / (AUDF + 1) Hz
  $C  the 4-bit noise. When AUDF + 1 is a multiple of 3, it's 5 steps that repeat, so it has a pitch, 63920 / 5 / (AUDF + 1): *not*
      the square's for that AUDF. It buzzes in one of three ways, by where in the noise the note begins
  $8  noise: the snare"""

import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLOCK = 1789772.5
BASE = CLOCK / 28
SONGS = dict(Song1=dict(bass=0, tune=(3,)), Song2=dict(bass=1, tune=(2, 3)), Song3=dict(bass=0, tune=(2, 3)), Boss=dict(bass=0, tune=(3,)))

MASTER = 0              # dB: the lot, against a voice at 15 being a quarter of full scale
DOUBLE = -10            # dB, against the voice that each goes with
ECHO, ECHO_FRAMES = -13, 36
SUB_SQUARE, SUB_BUZZ = -7, -3
THUMP, CRACK = -2, -7

MOD = (0x00, 0x01, 0x02, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12)

# Modulator: flags and multiple, level, attack and decay, sustain and release, wave; the carrier's, with no level; feedback and
# connection; and how loud it is (RMS, at level 0)
HELD = (0xF0, 0x0F)
PATCHES = dict(
    square=((0x22, 26, *HELD, 1), (0x21, *HELD, 0), 6 << 1, 2640),
    soft=((0x22, 38, *HELD, 0), (0x21, *HELD, 0), 4 << 1, 2700),
    buzz00011=((0x25, 38, *HELD, 1), (0x21, *HELD, 1), 7 << 1, 1610),
    buzz00101=((0x21, 8, *HELD, 1), (0x22, *HELD, 0), 6 << 1, 2736),
    buzz01111=((0x21, 14, *HELD, 0), (0x21, *HELD, 1), 7 << 1, 1489),
    noise=((0x21, 10, *HELD, 1), (0x20, *HELD, 1), 6 << 1, 1508),
    sine=((0x21, 63, *HELD, 0), (0x21, *HELD, 0), 0, 2890),
    thump=((0x01, 22, 0xF8, 0xF8, 0), (0x01, 0xF6, 0xF8, 0), 2 << 1, 2890),
    crack=((0x0C, 2, 0xF8, 0xF8, 0), (0x02, 0xF8, 0xF7, 0), 7 << 1, 2000),
)
WAVES = {0b00011: "buzz00011", 0b00101: "buzz00101", 0b01111: "buzz01111"}


def frames(path):
    """[(AUDF1, AUDC1, ... AUDC4)], one for each 60th of a second; and the frame it loops to"""
    d = path.read_bytes()
    u32 = lambda a: struct.unpack_from("<I", d, a)[0]
    assert d[:4] == b"Vgm " and u32(0x1C)
    at, loop, regs, out, start = 0x34 + u32(0x34), 0x1C + u32(0x1C), [0] * 16, [], 0
    while d[at] != 0x66:
        if at == loop:
            start = len(out)
        if d[at] == 0xBB:
            regs[d[at + 1]] = d[at + 2]
            at += 3
        elif d[at] == 0x62:
            out.append(tuple(regs[:8]))
            at += 1
        else:
            sys.exit(f"{path}: command {d[at]:02x}")
    # The loop is from the second frame, and its last is the first again (but for voices that haven't begun): so begin there, and loop to it
    assert start == 1 and all(a == b or not a[1] & 15 for a, b in zip(zip(out[0][::2], out[0][1::2]), zip(out[-1][::2], out[-1][1::2]))), path
    return out[:-1]


def poly4():
    s, out = 15, []
    for _ in range(15):
        out.append(s & 1)
        s = s >> 1 | ((s ^ s >> 1) & 1) << 3
    return out


POLY4 = poly4()


def buzz(audf, frame):
    """Which of the three a note that starts here has"""
    first = int(frame * CLOCK / 60)
    steps = [POLY4[(first + 28 * (audf + 1) * k) % 15] for k in range(5)]
    turns = [int("".join(map(str, (steps + steps)[k:k + 5])), 2) for k in range(5)]
    return WAVES[next(w for w in WAVES if w in turns)]


def db(volume):
    return 20 * math.log10(volume / 15)


class Voices:
    """What the POKEY does, frame by frame: (patch, Hz, dB, whether a note starts), or None for silence"""

    def __init__(self, regs):
        self.v = []
        for ch in range(4):
            row, was, patch = [], 0, None
            for i, r in enumerate(regs):
                f, c = r[2 * ch], r[2 * ch + 1]
                kind, vol = c >> 5, c & 15
                start = vol > was
                was = vol
                if not vol:
                    row.append(None)
                    continue
                if kind == 5:
                    patch, hz = "square", BASE / 2 / (f + 1)
                elif kind == 6:
                    assert (f + 1) % 3 == 0 and (f + 1) % 5, f"AUDF {f}: this buzz has 15 steps, or none"
                    if start:
                        patch = buzz(f, i)
                    hz = BASE / 5 / (f + 1)
                elif kind == 4:
                    patch, hz = "noise", 60 * BASE / 841 / (f + 1)         # it was matched at AUDF 75
                else:
                    sys.exit(f"AUDC {c:02x}: a distortion that isn't known here")
                row.append((patch, hz, db(vol), start))
            self.v.append(row)

    def drums(self):
        """{frame: K or S}. A kick is a square that jumps up a fourth, for its second frame"""
        out = {}
        for row in self.v:
            for i, n in enumerate(row):
                if n and n[3]:
                    after = row[(i + 1) % len(row)]
                    if n[0] == "noise":
                        out[i] = "S"
                    elif n[0] == "square" and n[1] < 126 and after and 1.3 < after[1] / n[1] < 1.35:
                        out[i] = "K"
        return out


def fnum(hz):
    for block in range(8):
        f = round(hz * 2 ** (20 - block) / 49716.0)
        if f < 1024:
            return f, block
    sys.exit(f"{hz} Hz")


def level(patch, want):
    """The carrier's, for it to sound this loud"""
    return min(63, max(0, round((20 * math.log10(PATCHES[patch][3] / 2048) - want - MASTER) / .75)))


def arrange(name):
    """A pass: for each frame, for each channel, (patch, Hz, level, whether to strike it), or None"""
    voices = Voices(frames(ROOT / "music/7800" / f"{name}.vgm"))
    n, song, drums = len(voices.v[0]), SONGS[name], voices.drums()
    out = [[None] * 9 for _ in range(n)]
    tune = [next((voices.v[c][i] for c in reversed(song["tune"]) if voices.v[c][i]), None) for i in range(n)]
    sub, hz = None, 0
    for i in range(n):
        for c in range(4):
            v = voices.v[c][i]
            out[i][c] = v and (*v[:3], False)
        # 4: the drums' weight
        if i in drums:
            hit = i
        since = i - hit if drums and i >= min(drums) else 99
        if since < 14:
            if drums[hit] == "K":
                out[i][4] = ("thump", (170, 120, 84, 62, 52)[min(since, 4)], THUMP, since == 0)
            elif since < 10:
                out[i][4] = ("crack", (230, 190)[min(since, 1)], CRACK, since == 0)
        # 5: under the bass. The buzz is over in five frames; this fades for twenty
        v = voices.v[song["bass"]][i]
        if v and v[0] == "square":
            out[i][5] = ("sine", v[1] / 2, v[2] + SUB_SQUARE, False)
        else:
            if v and v[3]:
                sub, hz = i, v[1]
            if sub is not None and i - sub < 20:
                out[i][5] = ("sine", hz, SUB_BUZZ - 1.0 * (i - sub), False)
        # 6: the tune, a little sharp. 7: its echo
        if tune[i] and tune[i][0] == "square":
            out[i][6] = ("soft", tune[i][1] * 1.004, tune[i][2] + DOUBLE, False)
    for i in range(n):
        t = tune[i - ECHO_FRAMES]                       # from the end, for the first few
        if t and t[0] == "square":
            out[i][7] = ("soft", t[1] * .998, t[2] + ECHO, False)
    return out


def write(name):
    once = arrange(name)
    first = [list(r) for r in once]
    for r in first[:ECHO_FRAMES]:
        r[7] = None                                     # there's nothing to echo yet
    data, have, wait, loop, most = bytearray(), {}, 0, 0, 0

    def flush():
        nonlocal wait
        while wait:
            k = min(wait, 65535 // 735)
            data.extend(b"\x62" if k == 1 else b"\x61" + struct.pack("<H", 735 * k))
            wait -= k
    for part in (first, once):
        flush()
        have, loop = {}, len(data)                      # and it all has to be set again, as we come here from the end too
        for i, row in enumerate(part):
            regs = [] if i else [(0x01, 0x20), (0xBD, 0)]
            for ch, v in enumerate(row):
                key = 0xB0 + ch
                if not v:
                    if have.get(key, 0x20) & 0x20:
                        regs.append((key, have.get(key, 0) & 0x1F))
                    continue
                patch, hz, loud, strike = v
                (m0, m1, m2, m3, m4), (c0, c2, c3, c4), fb, _ = PATCHES[patch]
                m, (f, b) = MOD[ch], fnum(hz)
                if strike:
                    regs.append((key, have.get(key, 0) & 0x1F))
                regs += [(0x20 + m, m0), (0x40 + m, m1), (0x60 + m, m2), (0x80 + m, m3), (0xE0 + m, m4), (0x23 + m, c0),
                         (0x43 + m, level(patch, loud)), (0x63 + m, c2), (0x83 + m, c3), (0xE3 + m, c4), (0xC0 + ch, fb),
                         (0xA0 + ch, f & 255), (key, 0x20 | b << 2 | f >> 8)]
            k = 0
            for reg, val in regs:
                if have.get(reg) != val:                # only what changes
                    flush()
                    have[reg] = val
                    data += bytes((0x5A, reg, val))
                    k += 1
            most = max(most, k)
            wait += 1
    flush()
    data.append(0x66)
    n = len(once)
    head = bytearray(0x80)
    head[:4] = b"Vgm "
    for off, v in ((0x04, 0x80 + len(data) - 4), (0x08, 0x151), (0x18, 2 * n * 735), (0x1C, 0x80 + loop - 0x1C),
                   (0x20, n * 735), (0x24, 60), (0x34, 0x80 - 0x34), (0x50, 3579545)):
        struct.pack_into("<I", head, off, v)
    (ROOT / "music" / f"{name}.vgm").write_bytes(head + data)
    print(f"music/{name}.vgm: {n / 60:.1f} s, {len(data)} bytes, at most {most} writes in a frame")


if __name__ == "__main__":
    for s in sys.argv[1:] or SONGS:
        write(s)
