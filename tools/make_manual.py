#!/usr/bin/env python3
"""Makes the manual's pictures and its PDF, docs/manual/.

  .venv/bin/python tools/make_manual.py          the pictures, from the game as built, and the PDF
  .venv/bin/python tools/make_manual.py --pdf    only the PDF, after a change to manual.html

Needs Pillow, and Google Chrome to print the PDF. The text is docs/manual/manual.html.
"""

import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from run import CLEAR, DEAD, ENTRY, OVER, PAUSE, Game, words  # noqa: E402

MAN = ROOT / "docs/manual"
IMG = MAN / "img"
PDF = MAN / "Astro_Wing_Manual_5x7.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def at(x, y):
    """A place in space, in units from the screen's top left corner"""
    return dict(x=words(256 + x), y=words(256 + y))


def title(g):
    g("run 200").shot("title")


def fight(g):
    g.play(0, bot=1, safe=1)("run 246").shot("play")


def gauntlet(g):
    g.play(3, bot=1, safe=1)("run 402").shot("gauntlet")


def guardian(n, x, y, frames):
    """In sector n, near its Guardian, once WARNING! has gone"""
    def shoot(g):
        p = at(x, y)
        g.play(n - 1, bot=1, safe=1)("run 30").rule(fighters_remaining=0)("wait boss_on 1 60" if n < 6 else "run 1", "run 150")
        g.rule(boss_state=3, boss_hp=74, boss_x=p["x"], boss_y=p["y"], alife=0, asteroid_timer=0)(f"run {frames}").shot(f"boss{n}")
    return shoot


def arrow(g):
    g.play().empty().rule(boss_state=4, boss_hp=100, elife=[1, 0, 1, 0], ex=words(320, 0, 340, 0), ey=words(300, 0, 390, 0), boss_x=words(500), boss_y=words(330), boss_asteroid_cooldown=99)
    g("press up", "run 24").shot("arrow")


def clear(g):
    p = at(80, 20)
    g.play(0, bot=1, safe=1)("run 60").rule(fighters_remaining=0)("wait boss_on 1 60").rule(boss_state=1, boss_hp=2, boss_x=p["x"], boss_y=p["y"])
    g.state(CLEAR, 3000)("run 50").shot("clear")


def pause(g):
    g.play(1, bot=1, safe=1)("run 200", "poke debug_bot 0").tap("p").state(PAUSE, 10)("run 40").shot("pause")


def entry(g):
    g.play()(f"poke score {words(3120)}", "poke lives 1").rule(player_shield=0).state(DEAD, 30).state(OVER, 300)("run 70")
    g.tap().state(ENTRY, 60)("run 20").tap("up", 20).tap(then=30).shot("entry")


def victory(g):
    p = at(60, 40)
    g.play(5, bot=1, safe=1)("run 200").rule(boss_state=1, boss_hp=1, boss_x=p["x"], boss_y=p["y"]).state(CLEAR, 3000)("run 200").shot("victory")


SHOTS = dict(title=title, fight=fight, gauntlet=gauntlet, arrow=arrow, clear=clear, pause=pause, entry=entry, victory=victory,
             **{f"boss{n}": guardian(n, x, y, f) for n, x, y, f in ((1, 100, 40, 30), (2, 90, 40, 30), (3, 100, 45, 24), (4, 85, 40, 24), (5, 90, 40, 24), (6, 112, 60, 16))})


# ---------------------------------------------------------------- the things in it, from what gen_art.py has drawn

def sprite(name, data, at, pal, w, h, half=False):
    """w x h of 4 bits a pixel, and 0 is clear. half: the right one is the left one, mirrored"""
    n = w // 2 if half else w
    raw = data[at:at + n * h // 2]
    c = [(v & 31, v >> 6 & 31, v >> 11) for v in struct.unpack("<16H", pal[:32])]
    im = Image.new("RGBA", (w, h))
    for i in range(n * h):
        k = raw[i // 2] >> (0 if i & 1 else 4) & 15
        if k:
            p = tuple(v * 255 // 31 for v in c[k]) + (255,)
            im.putpixel((i % n, i // n), p)
            if half:
                im.putpixel((w - 1 - i % n, i // n), p)
    im = im.crop(im.getbbox())
    im.save(IMG / f"{name}.png", optimize=True)
    return im


def sprites():
    text = (ROOT / "src/gen/assets.h").read_text()
    A = {k: int(v) for k, v in re.findall(r"#define (\w+) (\d+)", text)}
    pals = re.search(r"enum \{ (PAL_[^}]*) \}", text)[1].split(", ")
    raw = (ROOT / "images/pals.bin").read_bytes()
    pal = {p: raw[i * 32:i * 32 + 32] for i, p in enumerate(pals)}
    art = (ROOT / "images/art.bin").read_bytes()
    sprite("fighter", art, A["ART_GOLD"], pal["PAL_GOLD"], 16, 12)
    sprite("interceptor", art, A["ART_GREEN"], pal["PAL_GREEN"], 20, 12)
    sprite("rock", art, A["ART_ROCK"], pal["PAL_ROCK"], 40, 40)
    sprite("orb", art, A["ART_ORB"], pal["PAL_PRIZE"], 16, 16)
    sprite("shot", art, A["ART_SHOT"], pal["PAL_FIRE"], 8, 8)
    for k in range(5):
        sprite(f"relic{k + 1}", art, A["ART_RELIC"] + k * A["ART_RELIC_SIZE"], pal["PAL_PRIZE"], 16, 16)
    turns = Image.new("RGBA", (9 * 30, 24))         # from straight up to the right, and down
    for k in range(9):
        im = sprite("ship", art, A["ART_SHIP"] + k * 2 * A["ART_SHIP_SIZE"], pal["PAL_SHIP"], 24, 24)
        turns.paste(im, (k * 30 + 15 - im.width // 2, 12 - im.height // 2))
    turns.save(IMG / "turns.png", optimize=True)
    (IMG / "ship.png").unlink()
    wide, high = (list(map(int, re.search(rf"boss_{a}\[6\] = \{{([^}}]*)", text)[1].split(","))) for a in "wh")
    for i, (w, h) in enumerate(zip(wide, high)):
        d = (ROOT / f"images/sector{i + 1}.bin").read_bytes()
        head = len(d) - A["BOSS_BYTES"]
        sprite(f"guardian{i + 1}", d, head, d[head - A["PLANET"] ** 2 // 2 - 32:], w, h, half=True)


def pictures():
    IMG.mkdir(parents=True, exist_ok=True)
    sprites()
    Image.open(ROOT / "images/art/flagship.png").convert("RGB").resize((1000, 1000), Image.LANCZOS).save(IMG / "cover.jpg", quality=86, optimize=True)
    with tempfile.TemporaryDirectory() as tmp:
        def one(name):
            g = Game(tmp, name)
            SHOTS[name](g)
            g.run()
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(one, SHOTS))
        for f in Path(tmp).glob("*.png"):
            Image.open(f).convert("RGB").save(IMG / (f.stem.split("-", 1)[1] + ".png"), optimize=True)
    Image.open(IMG / "boss5.png").crop((0, 0, 320, 22)).save(IMG / "bar.png", optimize=True)


def pdf():
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=4000",
                    f"--print-to-pdf={PDF}", (MAN / "manual.html").as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"{PDF.relative_to(ROOT)}: {PDF.stat().st_size:,} bytes")


if __name__ == "__main__":
    if "--pdf" not in sys.argv:
        pictures()
    if (MAN / "manual.html").exists():
        pdf()
