# Astro Wing for the Picocomputer 6502 (llvm-mos, C)

A port of `~/Software/Atari7800/Astrowing`, whose `src/astrowing.bas` has the rules. `../RP6502_Driver` is the model for text, sound, saves and
tests. HANDOFF.md has the current state: keep it up to date.

## Build / test
- `cmake --preset llvm-mos/Release`, then `cmake --build --preset llvm-mos/Release -j8` → `build/llvm-mos/release/RP6502_Astro_Wing/`.
- `python3 tests/run.py [names] [--out DIR]`: about 20 seconds. All must pass before a commit.
- The tests poke `debug_sector` (where a game starts), `debug_bot` (the ship flies itself), `debug_safe` (nothing hurts it) and what's in `R`, by its offset in `rules.h`. A step may
  still be going at a frame's end: with `debug_log`, `logged` has the last whole one.
- `aligned` matches the ship on the screen with its heading, all 16 ways: the pictures were once turned backwards, and nothing else noticed. It needs
  Pillow, so `run.py` runs itself in `.venv` (requirements.txt).
- **The `.sav` beside the ROM is the player's own scores.** Give every emulator run its own `--save-file`.
- Change the rules or the controls, and change README.md, `src/help.txt` and the manual.
- The manual: the text is `docs/manual/manual.html`; `.venv/bin/python tools/make_manual.py` takes its pictures from the built game and prints the PDF (Chrome). Look at every page: what
  doesn't fit is cut off.
- A push to `main` publishes the web player. Commit and push only when the user says so.

## The compiler
- **llvm-mos miscompiles some `if (x)` on a `uint16_t`**: it tests one byte twice. Still there in v23.5.0 (5421e27). Write `x > 0u` or `x == 0u`; the
  `compiler` test looks for it in the program. The write-up is `../RP6502_MusicTime/docs/llvm-mos-bug/`.
- `int` is 16 bits: `240 * 160` overflows, and so can `PX()` of more than 511.

## The game
- **The rules are the 7800's, and must stay so**: `rules.c` is astrowing.bas, translated: its units, order, 8-bit arithmetic, tables and quirks. A looser version was tried, "improved",
  and lost what the game is. Don't tune, smooth, or make anything fairer there; that includes the asteroid's 10 in *every* frame of contact.
- `AS_7800` leaves out the one change that the user asked for, how a Guardian keeps away. Any other needs the user's word too.
- The ROM is what counts, not the source: 7800basic takes the variable `rand_val` for `rand`, so the fighters' corners and shots are by chance.
- The test `rules` runs it on the Mac against RAM recorded from the ROM (`tests/7800`: joy, poked, 0040-0041, 0140-01af and 2540-25ff a frame; `tests/rules.c`). `port` does the
  same with what the 6502's program does.
- A unit is 2 pixels wide and 1.25 high: the 7800's 160 x 192 fill the screen, so things come and go at the same edges. Space is 512 x 512 units and wraps.
- `game.c` shows it: `space_show()` turns `R` into `body_t`s each step, in 1/64 pixel, and puts things between whole units, only for the eye. `frame` is the program's; `R.frame` the rules'.
- Scores are in tens.
- **Sizes are the 7800's, against the ship** (which is 20 here, for 16): what can be hit is in `rules.c`, and the pictures must fit it. The asteroid is drawn about what it hits,
  8 lines above where the 7800 has its picture.

## The picture (`gfx.c`)
- Plane 0 nebula tiles, plane 1 stars and all the sprites in space, plane 2 text, banner and icons. `put()` writes the list through RW0 as it goes:
  nothing between `gfx_draw()`'s first line and its end may touch RW0. The lists take turns, and `gfx_show()` changes them just after vsync.
- **A painting covers the ships and the sector in XRAM** (`painting_t`), all but the first `ART_KEEP` bytes. `gfx_sector()` loads them again.
- `gen_art.py` draws it all: `models.py` has the ships and Guardians as distance functions, `sdf.py` lights them. A Guardian is its left half, mirrored: anything
  that's not symmetrical is lost. The nebula is 384 x 256 pixels in only 256 tiles, so fine detail in it turns to blocks.
- XRAM is nearly full: `xram.h` fails to compile when it is.
- Text rows are 40 wide, 30 of them. A panel needs the rows above and below it for its edges.

## Sound
- OPL2: all music, streamed (`music.c`). **It's the 7800's own four songs, converted, and must stay so**: `gen_music.py` turns `music/7800/*.vgm` (POKEY) into OPL2
  writes, a channel for each voice, frame by frame, with patches fitted to the POKEY's waves. No new parts, sections or jingles: An arrangement was tried, and lost what they are.
  What's added is quiet, and only follows his notes. The POKEY's $C distortion sounds at another pitch than a square of the same AUDF.
- `tools/hear_music.py --out DIR` plays the original and ours; the test `songs` compares them, from the game.
- PSG: channels 0-1 the engine, 2-7 three lanes of effects (`gen_sfx.py`). PCM: one sample at a time, by priority.
