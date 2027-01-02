#!/usr/bin/env python3
"""Runs the tests in the emulator, eight at a time: well under a minute.

  tests/run.py              everything
  tests/run.py harm pads    some; --list names them
  tests/run.py --out DIR    keeps the screenshots there

A test writes an emulator script with a Game's help; `wait` and `peek` in it check as it goes. What it dumps is checked after."""

import argparse
import array
import importlib.util
import lzma
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv/bin/python"
if __name__ == "__main__" and not importlib.util.find_spec("numpy") and VENV.exists():
    os.execv(VENV, [VENV, *sys.argv])  # it has requirements.txt
BUILD = ROOT / "build/llvm-mos/release/RP6502_Astro_Wing"
ROM, EMU, ELF = BUILD / "RP6502_Astro_Wing.rp6502", BUILD / "rp6502-emu", BUILD / "RP6502_Astro_Wing.elf"

TITLE, SCORES, READY, PLAY, DEAD, CLEAR, SCENE, OVER, ENTRY, VICTORY, PAUSE = range(11)  # src/game.h
VX = 4  # in body_t
SPARKS = 32


def layout():
    """Where src/rules.h has everything in R: on a 6502 there are no gaps"""
    at, found = 0, {}
    for size, names in re.findall(r"^    uint(8|16)_t ([^;]+);", (ROOT / "src/rules.h").read_text().split("rules_t;")[0], re.M):
        for name, n in re.findall(r"(\w+)(?:\[(\d)\])?", names):
            found[name] = at
            at += int(size) // 8 * int(n or 1)
    return found, at


FIELDS, R_SIZE = layout()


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

    def rule(self, **fields):
        """Pokes what the rules have: a number, or some; a place is two bytes"""
        return self(*[f"poke R+{FIELDS[k]} {' '.join(map(str, v)) if isinstance(v, (tuple, list)) else v}" for k, v in fields.items()])

    def alone(self):
        """In the game, with nothing else in space, or to come for 100 frames: the interceptors are out of sight"""
        return self.play().empty()

    def empty(self):
        return self.rule(frame=10, elife=[0] * 4, blife=[0] * 4, eblife=[0] * 4, bf_bul_life=0, alife=0, boss_state=0, energy_on=0, fighters_remaining=9, bcooldown=0, bflife=[1, 1],
                         bfx=words(100, 100), bfy=words(100, 100), vx_p=0, vx_m=0, vy_p=0, vy_m=0)

    def rules(self, key, field, n=1):
        return self.get(key, f"R+{FIELDS[field]}", n)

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
        if sector < 5:
            g.rule(fighters_remaining=0)
        g("run 600").shot("guardian").get("b", "pictures", 2).get("l1", "late", 2)
        r = g.run()
        assert r["b"] - r["a"] >= 1198 and r["l1"] == r["l0"], r
    return test


def course(sector):
    def test(g):
        """The pilot takes a sector from its first enemy to its Guardian's end, and goes on to the next"""
        g.play(sector, bot=1, safe=1)
        if sector < 5:
            g("run 300").rule(fighters_remaining=3)("wait boss_on 1 3000")
        else:
            g("run 600").rule(boss_hp=30, boss_state=2)     # it takes a hundred hits: the pilot has some help
        g(f"wait state {CLEAR} 9000").shot("end").get("won", "won").get("score", "score", 2)("run 40").shot("clear").get("lives", "lives")
        g.state([READY, READY, READY, READY, SCENE, VICTORY][sector], 900)("run 30").shot("next").get("sector", "sector")
        r = g.run()
        assert r["won"] == min(5, sector + 1) and r["score"] >= 500 and r["sector"] == (sector + 1 if sector < 4 else sector), r
        assert r["lives"] == (4 if sector == 4 else 3), r
    return test


def rules(g):
    """src/rules.c against the 7800 itself: a minute of each level, Pro and Easy, recorded from its ROM (tests/7800). Everything must be the same in every frame"""
    import numpy as np
    exe = g.out / "rules"
    subprocess.run(["cc", "-O1", "-DAS_7800", "-fpack-struct=1", "-I", ROOT / "src", ROOT / "tests/rules.c", ROOT / "src/rules.c", "-o", exe], check=True)
    files = sorted((ROOT / "tests/7800").glob("*.xz"))
    assert len(files) == 12, files
    for f in files:
        a = np.frombuffer(lzma.open(f).read(), np.uint8).reshape(308, -1)     # what changes, a variable at a time
        r = subprocess.run([exe, "7800"], input=np.cumsum(a, axis=1, dtype=np.uint8).T.tobytes(), capture_output=True)
        assert r.returncode == 0, f"{f.stem}: {r.stdout.decode()}"


def port(g):
    """And the 6502's program against the same, for what the compiler makes of it: the pilot plays, and each frame is compared"""
    exe = g.out / "rules-port"
    subprocess.run(["cc", "-O1", "-fpack-struct=1", "-I", ROOT / "src", ROOT / "tests/rules.c", ROOT / "src/rules.c", "-o", exe], check=True)
    n = 400
    for sector, guardian in ((0, 1), (2, 0), (4, 1), (5, 0)):
        g.play(sector, bot=1)
        if guardian:
            g.rule(fighters_remaining=0)
        g("poke debug_log 1", "run 5" if sector < 5 else "run 200")
        for i in range(n):
            g("run 1").get(i, "logged", R_SIZE + 1)
        r = [v.to_bytes(R_SIZE + 1, "little") for v in g.run().values()]
        data = b"".join(b[1][:1] + b[0][1:] for b in zip(r, r[1:]))
        out = subprocess.run([exe, "port"], input=data, capture_output=True)
        assert out.returncode == 0, f"sector {sector + 1}: {out.stdout.decode()}"


def aligned(g):
    """The ship's picture, its flame and its shots all go by the heading, in each of the 16: the picture is matched with heading 0's, turned"""
    from PIL import Image, ImageChops, ImageStat
    g.alone()("poke debug_safe 1", "poke ship_there 0", "poke ship 0 0 0 0", "run 3").shot("none")("poke ship_there 1")
    for h in range(16):
        g.empty().rule(angle=h, rot_timer=0)("poke ship 0 0 0 0", "run 4").shot(h)
        g("poke spark" + " 0" * 8 * SPARKS, "press space", "press up", "run 2", "release space", "release up").get(f"s{h}", f"shot+{VX}", 4)
        for i in range(SPARKS):
            g.get(f"f{h}.{i}", f"spark+{8 * i + VX}", 4)
        g("run 2", "poke spark_t" + " 0" * SPARKS)
    r = g.run()

    def ship(name):
        """Its 32 x 32 pixels, black where there's only space"""
        im, none = (Image.open(g.out / f"{g.name}-{n}.png").convert("RGB").resize((320, 240), 0).crop((144, 104, 176, 136)) for n in (name, "none"))
        return Image.composite(im, Image.new("RGB", im.size), Image.eval(ImageChops.difference(im, none).convert("L"), lambda v: 255 * (v > 6)))

    def turned(*vs):
        """The heading of the sum of some velocities, in 32nds"""
        return math.atan2(sum(signed(v & 0xFFFF) for v in vs), -sum(signed(v >> 16) for v in vs)) / math.tau * 32

    def apart(a, b):
        return abs((a - b + 16) % 32 - 16)

    up = ship(0)
    views = [up.rotate(-11.25 * h, Image.BICUBIC) for h in range(32)]
    for h in range(16):
        pic, way = ship(h), h * 2
        looks = min(range(32), key=lambda k: sum(ImageStat.Stat(ImageChops.difference(pic, views[k])).sum2))
        assert apart(looks, way) <= 1, f"heading {way} looks like {looks}"
        assert apart(turned(r[f"s{h}"]), way) < 1, f"heading {way} fires at {turned(r[f's{h}'])}"
        flame = turned(*(r[f"f{h}.{i}"] for i in range(SPARKS)))
        assert apart(flame, way + 16) < 2.5, f"heading {way} has its flame at {flame}"


def sizes(g):
    """Everything is where the rules have it, and as big: a unit is 2 pixels wide and 1.25 high"""
    from PIL import Image, ImageChops
    x, y = words(256 + 72), words(256 + 90 + 40)        # 40 below the ship's corner
    things = dict(none={}, fighter=dict(elife=1, ex=x, ey=y, evx=0, evy=0), rock=dict(alife=1, ax=x, ay=y, avx=0, avy=0), chaser=dict(bflife=1, bfx=x, bfy=y, bf_fire_cooldown=99))
    g.alone()("run 2", "poke debug_safe 1")
    for name, thing in things.items():
        g.empty().rule(ecooldown=99, **thing)("poke ship 0 0 0 0", "poke spark_t" + " 0" * SPARKS, "run 4").shot(name)
    g.run()
    im = {n: Image.open(g.out / f"{g.name}-{n}.png").convert("RGB").resize((320, 240), 0) for n in things}
    # middle: of the 8 x 8 units of a fighter, and of what the asteroid's 16 x 32 hit
    for name, w, h, x, y in (("fighter", 12, 7.5, 160 - 8, 120 + 45), ("chaser", 16, 10, 160 - 8, 120 + 45), ("rock", 32, 40, 160, 120 + 50)):
        x0, y0, x1, y1 = ImageChops.difference(im[name], im["none"]).crop((110, 135, 210, 218)).getbbox()
        x0, x1, y0, y1 = x0 + 110, x1 + 110, y0 + 135, y1 + 135
        assert w - 1 <= x1 - x0 <= w + 8 and h - 3 <= y1 - y0 <= h + 5, (name, x1 - x0, y1 - y0)
        assert abs((x0 + x1) / 2 - x) <= 3 and abs((y0 + y1) / 2 - y) <= 3, (name, (x0 + x1) / 2, (y0 + y1) / 2)


def loss(g):
    """A ship lost to the Guardian at under half: the next meets it at 50. The last one lost is the end"""
    g.play().rule(fighters_remaining=0)("wait boss_on 1 60").rule(boss_checkpoint=1, player_shield=0).state(DEAD, 30).get("lives", "lives").shot("dead")
    g.state(READY, 300).rules("shield", "player_shield").rules("left", "fighters_remaining").tap().state(PLAY, 60)("wait boss_on 1 60").rules("hp", "boss_hp")
    g.rule(player_shield=0).state(DEAD, 30).state(READY, 300).tap().state(PLAY, 60)("run 30").rule(player_shield=0).state(DEAD, 30).state(OVER, 300)("run 70").shot("over").tap("space", 30).state(TITLE, 60)
    r = g.run()
    assert r == dict(lives=2, shield=100, left=0, hp=50), r


def arrow(g):
    """The arrow to the Guardian stays on its side of the screen as we pass half way round space, and is there until the Guardian can be seen"""
    g.play().empty().rule(boss_state=4, boss_hp=100)
    at, n = {}, 0
    for x in [*range(200, 340, 8), *range(-164, -260, -8), *range(-260, -340, -8), *range(164, -8, -4)]:   # units to our right
        g.rule(frame=10, boss_state=4, boss_x=words((x + 328 - 8) & 511), boss_y=words(346 - 8), boss_asteroid_cooldown=99, bflife=[1, 1], bfx=words(100, 100), alife=0)("run 3")
        g.get(f"on{n}", "arrow_on").get(f"x{n}", "arrow_x", 2)
        if x in (296, 132):
            g.shot(x)
        at[n] = x
        n += 1
    r = g.run()
    seen = [(at[i], r[f"on{i}"] and signed(r[f"x{i}"])) for i in range(n)]
    for i, (x, a) in enumerate(seen):
        if abs(x) > 100:
            assert a in (144, -144), (x, a)
        if abs(x) < 70:
            assert not a, (x, a)
        if 100 < abs(x) <= 312:
            assert (a > 0) == (x > 0), (x, a)
    assert sum(a * b < 0 for (_, a), (_, b) in zip(seen, seen[1:])) == 2, seen


def pause(g):
    g.play()("run 20").tap("p").state(PAUSE, 10).get("f", "R", R_SIZE)("run 90").shot("paused").get("g", "R", R_SIZE).tap("p").state(PLAY, 10)("run 30").get("h", "R", R_SIZE)
    r = g.tap("p").state(PAUSE, 10).tap("escape").state(PLAY, 10)("run 20").tap("escape").state(PAUSE, 10).tap("down").tap("enter").state(TITLE, 90).run()
    assert r["f"] == r["g"] != r["h"], r


def press(g, *buttons):
    for b in buttons:
        g(f"pad 0 press {b}", "run 4", f"pad 0 release {b}", "run 8")
    return g


def leave(g):
    """The pause's menu, and QUIT on the title and over the scores, with a gamepad and then with the keys. B only points at QUIT, and View does nothing"""
    g("pad 0 connect western sticks").play(safe=1)("run 20")
    press(g, "select", "b").get("view", "state")
    press(g, "start").state(PAUSE, 10).shot("paused")
    press(g, "b").get("b", "state")
    press(g, "start", "down").shot("chosen")
    press(g, "start").get("start", "state")             # Start goes on, whatever is chosen
    press(g, "start", "down", "a").state(TITLE, 90)("run 60")
    press(g, "b").shot("alone").get("alone", "second")("poke launched 1")              # As if a launcher had started it: without one there's no QUIT
    press(g, "b", "b").shot("quit").get("title", "state")
    press(g, "a")("run 30", "expect exit 0")
    assert g.run() == dict(view=PLAY, b=PLAY, start=PLAY, title=TITLE, alone=0)
    for key in ("enter", "escape"):                     # held: it pauses once, and goes on once
        g.play(safe=1)("run 20", f"press {key}", "run 30").state(PAUSE, 1)(f"release {key}", "run 8", f"press {key}", "run 30").state(PLAY, 1).run()
    g("run 100", "poke launched 1").state(SCORES)("run 30").tap("down").shot("scores").tap("enter")("run 30", "expect exit 0").run()


def scores(easy):
    def test(g):
        """A high score's name is entered, in the level's own table, and is there the next time"""
        g("run 100")
        if easy:
            g.tap("left")
        g.play()(f"poke score {words(6000)}", "poke lives 1").rule(player_shield=0).state(DEAD, 30)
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
    """A gamepad: the stick turns, X thrusts, A fires, Start pauses"""
    g("pad 0 connect western sticks").alone()("pad 0 stick 127 0 0 0", "run 14", "pad 0 stick 0 0 0 0", "run 2").rules("angle", "angle").empty()("pad 0 press x", "run 20").rules("vx", "vx_p")
    g("pad 0 release x", "pad 0 press a", "run 3").rules("t", "blife")("pad 0 release a", "run 2", "pad 0 press start", "run 3", "pad 0 release start").state(PAUSE, 10)
    r = g.run()
    assert r["angle"] == 4 and r["vx"] > 50 and r["t"] > 0, r


def songs(g):
    """What each sector plays is the 7800's song: like the POKEY's own sound, by the semitone, and more than in any other key or any other song"""
    import numpy as np
    sys.path.insert(0, str(ROOT / "tools"))
    import hear_music as hm

    def notes(x, rate):
        """How much of each semitone from A1, 20 times a second"""
        n = rate // 5
        x = np.lib.stride_tricks.sliding_window_view(x, n)[:: rate // 20] * np.hanning(n)
        p, f = np.abs(np.fft.rfft(x, 4 * n, axis=1)), np.fft.rfftfreq(4 * n, 1 / rate)
        q = 69 + 12 * np.log2(np.maximum(f, 1) / 440)
        return np.log1p(np.stack([p[:, abs(q - k) < .5].sum(1) for k in range(33, 93)], 1) / p.sum(1).mean() * 100)

    def alike(a, b):
        """The best match of a, somewhere in b: 1 is the same"""
        def cor(c):
            u, v = a - a.mean(0), c - c.mean(0)
            return (u * v).sum() / ((u * u).sum() * (v * v).sum()) ** .5
        return max(cor(b[k:k + len(a)]) for k in range(len(b) - len(a)))

    want = {}
    for n in hm.gm.SONGS:
        x = hm.pokey(n)
        want[n] = notes(np.concatenate([x, x[:hm.RATE * 7]]), hm.RATE)
    for sector, song in ((0, "Song2"), (1, "Song1"), (2, "Song3"), (5, "Boss")):
        g("run 100", f"poke debug_sector {sector}").tap(then=1).state(READY, 120).wav(song, 460).run()
        with wave.open(str(g.out / f"{g.name}-{song}.wav")) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).mean(1) / 32768
            got = notes(x[w.getframerate() * 3 // 2:], w.getframerate())
        same = alike(got, want[song])
        others = {n: alike(got, want[n]) for n in want if n != song} | {k: alike(np.roll(got, k, 1), want[song]) for k in range(-6, 7) if k}
        best = max(others, key=others.get)
        if os.environ.get("SHOW"):
            print(f"{song}: {same:.2f}; next {best}, {others[best]:.2f}")
        assert same > .6 and same > others[best] + .1, f"{song}: {same:.2f}, but {best}: {others[best]:.2f}"


def sound(g):
    """The music, the effects and the samples play together, and don't clip"""
    g("run 100").wav("title", 300).play(1, bot=1, safe=1).wav("play", 600)
    g.run()
    for part, low in (("title", .01), ("play", .015)):
        rms, peak = g.sound(part)
        assert rms > low and peak < .99, (part, rms, peak)


TESTS = dict(compiler=compiler, title=title, rules=rules, port=port, aligned=aligned, sizes=sizes, loss=loss, arrow=arrow, pause=pause, leave=leave, pads=pads, songs=songs, sound=sound, pro=scores(0), easy=scores(1))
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
