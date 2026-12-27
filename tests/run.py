#!/usr/bin/env python3
"""Runs the tests in the emulator, eight at a time: well under a minute.

  tests/run.py              everything
  tests/run.py harm pads    some; --list names them
  tests/run.py --out DIR    keeps the screenshots there

A test writes an emulator script with a Game's help; `wait` and `peek` in it check as it goes. What it dumps is checked after."""

import argparse
import array
import re
import subprocess
import sys
import tempfile
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build/llvm-mos/release/RP6502_Astro_Wing"
ROM, EMU, ELF = BUILD / "RP6502_Astro_Wing.rp6502", BUILD / "rp6502-emu", BUILD / "RP6502_Astro_Wing.elf"

TITLE, SCORES, READY, PLAY, DEAD, CLEAR, SCENE, OVER, ENTRY, VICTORY, PAUSE = range(11)  # src/game.h
X, Y, VX, VY = 0, 2, 4, 6  # in body_t
ESHOTS = 5


def words(*v):
    """For poke: 16 bits each, low byte first"""
    return " ".join(f"{b}" for n in v for b in (n & 255, n >> 8 & 255))


class Game:
    def __init__(self, out, name):
        self.out, self.name, self.s, self.keys, self.heard = Path(out), name, ["seed 3"], [], False

    def __call__(self, *lines):
        self.s += lines
        return self

    def tap(self, key="space", then=6):
        return self(f"press {key}", "run 4", f"release {key}", f"run {then}")

    def state(self, n, frames=600):
        return self(f"wait state {n} {frames}")

    def play(self, sector=0, bot=0, safe=0):
        self("run 100", f"poke debug_sector {sector}", f"poke debug_safe {safe}").tap().state(READY, 120)("run 20").tap().state(PLAY, 30)
        return self(f"poke debug_bot {bot}")

    def alone(self, sector=0):
        """In the game, with nothing else in space, or to come"""
        self.play(sector)("poke left 0", "run 2", "poke boss_on 0", "poke left 9", "poke boss_half 0")
        return self.empty()

    def empty(self):
        return self("poke fighter_on 0 0 0 0", "poke chaser_on 0 0", "poke rock_on 0", "poke eshot_t 0 0 0 0 0", "poke gun_wait 0", "poke frame 10")

    def get(self, key, what, n=1):
        """what's n bytes are result[key] afterwards, as a number"""
        self.keys.append(key)
        return self(f"dump {what} {n}")

    def shot(self, name):
        return self(f'shot "{self.out}/{self.name}-{name}.png"')

    def wav(self, name, frames):
        self.heard = True
        return self(f'wav "{self.out}/{self.name}-{name}.wav" {frames}')

    def sound(self, name):
        """What was recorded: (its RMS, its peak), 1 being full scale"""
        with wave.open(str(self.out / f"{self.name}-{name}.wav")) as w:
            a = array.array("h", w.readframes(w.getnframes()))
        mean = sum(a) / len(a)
        return (sum((v - mean) ** 2 for v in a) / len(a)) ** .5 / 32768, max(map(abs, a)) / 32768

    def run(self, save=None):
        path = self.out / f"{self.name}.txt"
        path.write_text("\n".join(self.s) + "\n")
        r = subprocess.run([EMU, ROM, *([] if self.heard else ["--mute"]), "--script", path, "--save-file", save or self.out / f"{self.name}.sav"],
                           capture_output=True, text=True, timeout=100)
        assert r.returncode == 0, (r.stderr or r.stdout).strip()
        rows = [l for l in r.stdout.splitlines() if re.fullmatch(r"([0-9A-F]{2} ?)+", l.strip())]
        assert len(rows) == len(self.keys), r.stdout
        self.s, keys, self.keys = ["seed 3"], self.keys, []
        return {k: int.from_bytes(bytes.fromhex(v), "little") for k, v in zip(keys, rows)}


def signed(v, n=2):
    return v - (1 << 8 * n) if v >> (8 * n - 1) else v


def compiler(g):
    """llvm-mos's bug with `if (x)` for a uint16_t: none of it in the program"""
    r = subprocess.run([sys.executable, ROOT / "tools/check_flags.py", ELF], capture_output=True, text=True)
    assert r.stdout.startswith("0 suspicious"), r.stdout + r.stderr


def title(g):
    """The title, the scores, the demo, and the title again"""
    r = g("run 200").shot("title").state(SCORES)("run 30").shot("scores").state(PLAY)("run 400").shot("demo").get("score", "score", 2).state(TITLE, 2000).get("easy", "easy")
    r = g("run 60").tap("right").get("then", "easy").shot("again").run()
    assert r == dict(score=0, easy=0, then=1), r


def rate(sector):
    def test(g):
        """20 seconds of a sector, and its Guardian, at 60 pictures a second"""
        g.play(sector, bot=1, safe=1).get("a", "pictures", 2).get("l0", "late", 2)("run 600").shot("play")
        g(*["poke left 0"] if sector < 5 else [], "run 600").shot("guardian").get("b", "pictures", 2).get("l1", "late", 2)
        r = g.run()
        assert r["b"] - r["a"] >= 1198 and r["l1"] == r["l0"], r
    return test


def course(sector):
    def test(g):
        """The pilot takes a sector from its first enemy to its Guardian's end, and goes on to the next"""
        g.play(sector, bot=1, safe=1)
        if sector < 5:
            g("run 300", "poke left 3", "wait boss_on 1 3000")
        g(f"wait state {CLEAR} 9000").shot("end").get("won", "won").get("score", "score", 2)("run 40").shot("clear").get("lives", "lives")
        g.state([READY, READY, READY, READY, SCENE, VICTORY][sector], 900)("run 30").shot("next").get("sector", "sector")
        r = g.run()
        assert r["won"] == min(5, sector + 1) and r["score"] >= 500 and r["sector"] == (sector + 1 if sector < 4 else sector), r
        assert r["lives"] == (4 if sector == 4 else 3), r
    return test


def flying(g):
    """A turn is 32 headings, two frames each; thrust is where we point; and it wears off"""
    g.alone()("press right", "run 16", "release right", "run 4").get("h", "heading")
    g.empty()("press up", "run 60").get("vx", f"ship+{VX}", 2).get("vy", f"ship+{VY}", 2)("run 120").get("top", f"ship+{VX}", 2)("release up", "run 30").get("less", f"ship+{VX}", 2)
    r = g.shot("fly").run()
    assert r["h"] == 8 and signed(r["vx"]) > 120 and abs(signed(r["vy"])) < 8, r
    assert 150 < r["top"] < 200 and r["less"] < r["top"] - 30, r


def guns(g):
    """A shot goes where we point, kills for 100 points, and it takes 25 frames to load another"""
    g.alone()("poke score 0 0", f"poke fighter {words(0, 0)}", "run 1").get("x", "ship", 2).get("y", "ship+2", 2)
    at = dict(g.run())
    g.alone()("poke score 0 0", f"poke fighter {words(at['x'], at['y'] - 50 * 64, 0, 0)}", "poke fighter_on 1", "poke fighter_wait 200").tap(then=16)
    r = g.shot("hit").get("score", "score", 2).get("on", "fighter_on").get("left", "left").run()
    assert r == dict(score=10, on=0, left=8), r


def harm(g):
    """What each thing does to the shield: a shot 1, a fighter 2, a rock 10, a Guardian 20"""
    here = words(0, 0, 0, 0)
    g.alone().get("full", "shield")
    g("poke ship " + here, "poke eshot " + here, "poke eshot_t 9", "run 3").get("shot", "shield").empty()
    g("poke ship " + here, "poke fighter " + here, "poke fighter_on 1", "run 3").get("ram", "shield").empty()
    g("poke ship " + here, "poke rock " + words(600, 0, 0, 0), "poke rock_on 1", "run 3").shot("rock").get("rock", "shield").get("vx", "ship+4", 2)
    g("run 40").empty()("poke boss " + words(600, 0, 0, 0), "poke ship " + here, "poke boss_hp 100", "poke boss_dying 0", "poke boss_on 1", "run 3").get("boss", "shield")
    r = g.run()
    assert (r["full"], r["shot"], r["ram"], r["rock"], r["boss"]) == (100, 99, 97, 87, 67) and signed(r["vx"]) < 0, r


def loss(g):
    """A ship lost to the Guardian at under half: the next meets it at 50. The last one lost is the end"""
    here = words(0, 0, 0, 0)
    die = ["poke ship " + here, "poke shield 1", "poke eshot " + here, "poke eshot_t 9"]
    g.play()("poke left 0", "wait boss_on 1 60", "poke boss_hp 30", "poke boss_half 1", *die).state(DEAD, 30).get("lives", "lives").shot("dead")
    g.state(READY, 300).get("shield", "shield").tap().state(PLAY, 60)("wait boss_on 1 60").get("hp", "boss_hp")
    g(*die).state(DEAD, 30).state(READY, 300).tap().state(PLAY, 60)("run 30", *die).state(DEAD, 30).state(OVER, 300)("run 70").shot("over").tap("space", 30).state(TITLE, 60)
    r = g.run()
    assert r == dict(lives=2, shield=100, hp=50), r


def orbs(g):
    """Every fourth interceptor leaves an orb, worth 10"""
    g.alone(2)("poke shield 50", "poke chasers_shot 3", "poke ship " + words(0, 0, 0, 0), "poke chaser " + words(0, (-50 * 64) & 0xFFFF, 0, 0), "poke chaser_on 1").tap(then=16)
    g.get("orb", "orb_t").shot("orb").empty()("poke orb " + words(0, 0, 0, 0), "poke ship " + words(0, 0, 0, 0), "run 3").get("shield", "shield").get("gone", "orb_t")
    r = g.run()
    assert r["orb"] > 200 and r["shield"] == 60 and r["gone"] == 0, r


def rocks(g):
    """A rock crushes a fighter, for 50 points, and sends a Guardian somewhere else"""
    g.alone()("poke score 0 0", "poke ship " + words(0, 0, 0, 0), "poke rock " + words(5000, 0, 0, 0), "poke rock_on 1", "poke fighter " + words(5000, 0, 0, 0), "poke fighter_on 1", "run 2")
    g.get("score", "score", 2).get("rock", "rock_on")("poke boss " + words(5000, 0, 0, 0), "poke boss_hp 100", "poke boss_dying 0", "poke boss_on 1", "run 3").get("bx", "boss", 2).get("by", "boss+2", 2)
    r = g.run()
    assert r["score"] == 5 and r["rock"] == 1 and max(abs(signed(r["bx"])), abs(signed(r["by"]))) > 200 * 64, r


def pause(g):
    g.play().get("a", "ship", 8)("run 20").tap("p").state(PAUSE, 10).get("f", "fighter", 8)("run 90").shot("paused").get("g", "fighter", 8).tap("p").state(PLAY, 10)("run 30").get("h", "fighter", 8)
    r = g.tap("p").state(PAUSE, 10).tap("escape").state(TITLE, 90).run()
    assert r["f"] == r["g"] != r["h"], r


def scores(easy):
    def test(g):
        """A high score's name is entered, in the level's own table, and is there the next time"""
        g("run 100")
        if easy:
            g.tap("left")
        g.play()(f"poke score {words(6000)}", "poke lives 1", "poke shield 1", "poke ship " + words(0, 0, 0, 0), "poke eshot " + words(0, 0, 0, 0), "poke eshot_t 9").state(DEAD, 30)
        g.state(OVER, 300)("run 70").tap().state(ENTRY, 60)("run 10").tap("up", 20).tap(then=20).tap("down", 20).tap(then=20).shot("entry").tap().state(TITLE, 120)
        save = g.out / f"{g.name}-keep.sav"
        save.unlink(missing_ok=True)        # --out keeps the last run's
        table = 33 * easy
        g.get("top", f"saved+{table + 2}", 2).get("name", f"saved+{table + 12}", 3)
        want = dict(top=6000, name=int.from_bytes(b"B A", "little"))
        assert g.run(save) == want
        other = 33 - table
        r = g("run 60").get("top", f"saved+{table + 2}", 2).get("name", f"saved+{table + 12}", 3).get("next", f"saved+{table + 4}", 2).get("other", f"saved+{other + 2}", 2).run(save)
        assert r == dict(want, next=2500, other=2500), r
    return test


def pads(g):
    """A gamepad: the stick turns, B thrusts, A fires, Start pauses"""
    g("pad 0 connect western sticks").alone()("pad 0 stick 127 0 0 0", "run 16", "pad 0 stick 0 0 0 0", "run 2").get("h", "heading")("pad 0 press b", "run 40").get("vx", f"ship+{VX}", 2)
    g("pad 0 release b", "pad 0 press a", "run 3").get("t", "shot_t")("pad 0 release a", "run 2", "pad 0 press start", "run 3", "pad 0 release start").state(PAUSE, 10)
    r = g.run()
    assert r["h"] == 8 and signed(r["vx"]) > 80 and r["t"] > 0, r


def sound(g):
    """The music, the effects and the samples play together, and don't clip"""
    g("run 100").wav("title", 300).play(1, bot=1, safe=1).wav("play", 600)
    g.run()
    for part, low in (("title", .01), ("play", .015)):
        rms, peak = g.sound(part)
        assert rms > low and peak < .99, (part, rms, peak)


TESTS = dict(compiler=compiler, title=title, flying=flying, guns=guns, harm=harm, loss=loss, orbs=orbs, rocks=rocks, pause=pause, pads=pads, sound=sound, pro=scores(0), easy=scores(1))
TESTS |= {f"rate{n + 1}": rate(n) for n in range(6)} | {f"course{n + 1}": course(n) for n in range(6)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tests", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        return print(*TESTS)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(a.out or tmp).resolve()
        out.mkdir(parents=True, exist_ok=True)

        def job(name):
            t = time.time()
            try:
                TESTS[name](Game(out, name))
                return name, None, time.time() - t
            except (AssertionError, subprocess.TimeoutExpired) as e:
                return name, str(e) or repr(e), time.time() - t
        bad = 0
        with ThreadPoolExecutor(8) as pool:
            for name, why, secs in pool.map(job, a.tests or TESTS):
                bad += why is not None
                print(f"{'FAIL' if why else 'ok  '} {name:10} {secs:5.1f} s" + (f"\n     {why}" if why else ""), flush=True)
    print(f"{bad} failed" if bad else "all passed")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
