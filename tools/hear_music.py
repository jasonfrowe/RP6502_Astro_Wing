#!/usr/bin/env python3
"""Plays the songs into WAVs, on an OPL2 emulator and as the 7800's POKEY plays them, and compares the two. Needs numpy, a C compiler,
and Nuked OPL2 Lite.

  hear_music.py [--out DIR] [songs]     DIR/Song1-7800.wav, Song1-opl2.wav, and Song1-voices.wav, which is without the additions

--opl2 DIR is Nuked OPL2 Lite's source: Furnace's copy, beside this repo's folder, if not given."""

import argparse
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_music as gm  # noqa: E402

RATE = 49716


def loudness(x, window=0.1):
    """dB of each window, weighted about as the ear does"""
    n = int(RATE * window)
    x = np.lib.stride_tricks.sliding_window_view(np.concatenate([np.zeros(n // 2), x, np.zeros(n)]), n)[:: n // 4]
    f2 = np.maximum(np.fft.rfftfreq(n, 1 / RATE), 1.0) ** 2
    a = 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    spec = np.fft.rfft(x * np.hanning(n), axis=1) * (a * 1.2589) ** 0.6
    return 10 * np.log10(np.sum(np.abs(spec) ** 2, axis=1) * 2 / (n * n * 0.375) + 1e-12)


def pokey(name):
    """The song, once: each voice a level that's looked at when its divider comes round, every 28 * (AUDF + 1) clocks"""
    regs = gm.frames(gm.ROOT / "music/7800" / f"{name}.vgm")
    ticks = int(len(regs) * gm.BASE / 60)
    mix, rng = np.zeros(ticks), np.random.default_rng(1)
    noise = rng.integers(0, 2, ticks)
    for ch in range(4):
        t, bit, out = 0, 0, np.zeros(ticks)
        while t < ticks:
            f, c = regs[min(int(t * 60 / gm.BASE), len(regs) - 1)][2 * ch:2 * ch + 2]
            kind = c >> 5
            bit = 1 - bit if kind == 5 else gm.POLY4[t * 28 % 15] if kind == 6 else noise[t]
            out[t:t + f + 1] = bit - .5
            t += f + 1
        at = (np.arange(ticks) * 60 / gm.BASE).astype(int)
        mix += out * np.array([r[2 * ch + 1] & 15 for r in regs])[np.minimum(at, len(regs) - 1)] / 15
    x = np.interp(np.arange(int(ticks * RATE / gm.BASE)) * gm.BASE / RATE, np.arange(ticks), mix)
    return x * .125 * 10 ** (gm.MASTER / 20)


def bands(x):
    """dB in each octave from 40 Hz"""
    p, f = np.abs(np.fft.rfft(x)) ** 2 / len(x) ** 2 * 2, np.fft.rfftfreq(len(x), 1 / RATE)
    return [10 * np.log10(p[(f >= a) & (f < 2 * a)].sum() + 1e-12) for a in 40 * 2.0 ** np.arange(8)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("songs", nargs="*")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--opl2", type=Path, default=gm.ROOT.parents[1] / "furnace/extern/Nuked-OPL2-Lite")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as pool:
        exe = Path(tmp) / "opl_render"
        subprocess.run(["cc", "-O2", "-w", f"-I{a.opl2}", "-o", exe, Path(__file__).with_name("opl_render.c"), a.opl2 / "opl2.c", "-lm"], check=True)

        def opl(name, mask):
            raw, secs = Path(tmp) / f"{name}{mask}", len(gm.frames(gm.ROOT / "music/7800" / f"{name}.vgm")) / 60
            subprocess.run([exe, str(secs * 2), f"{mask:x}", gm.ROOT / "music" / f"{name}.vgm", raw], check=True)
            return np.fromfile(raw, dtype="<i2") / 32768.0
        for s in a.songs or gm.SONGS:
            jobs = {"7800": pool.submit(pokey, s), "voices": pool.submit(opl, s, 0xF), "opl2": pool.submit(opl, s, 0x1FF)}
            print(f"{s:16}  loud  peak   octaves from 40 Hz, dB")
            for k, j in jobs.items():
                x = j.result()
                lv = np.sort(loudness(x))
                print(f"  {k:12}{10 * np.log10(np.mean(10 ** (lv[len(lv) // 2:] / 10))):8.1f}{np.abs(x).max():6.2f}  ", " ".join(f"{b:5.0f}" for b in bands(x)))
                if a.out:
                    a.out.mkdir(parents=True, exist_ok=True)
                    with wave.open(str(a.out / f"{s}-{k}.wav"), "wb") as w:
                        w.setparams((1, 2, RATE, 0, "NONE", ""))
                        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
