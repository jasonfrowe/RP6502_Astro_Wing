# Astro Wing for the Picocomputer 6502 (llvm-mos, C)

A port of `~/Software/Atari7800/Astrowing`, whose `src/astrowing.bas` has the rules. `../RP6502_Driver` is the model for text, sound, saves and
tests. HANDOFF.md has the current state: keep it up to date.

## Build / test
- `cmake --preset llvm-mos/Release`, then `cmake --build --preset llvm-mos/Release -j8` → `build/llvm-mos/release/RP6502_Astro_Wing/`.
- `python3 tests/run.py [names] [--out DIR]`: about 20 seconds. All must pass before a commit.
- The tests poke `debug_sector` (where a game starts), `debug_bot` (the ship flies itself) and `debug_safe` (nothing hurts it), and `body_t`s by offset.
- **The `.sav` beside the ROM is the player's own scores.** Give every emulator run its own `--save-file`.
- Change the rules or the controls, and change README.md and `src/help.txt`.
- A push to `main` publishes the web player. Commit and push only when the user says so.

## The compiler
- **llvm-mos miscompiles some `if (x)` on a `uint16_t`**: it tests one byte twice. Still there in v23.5.0 (5421e27). Write `x > 0u` or `x == 0u`; the
  `compiler` test looks for it in the program. The write-up is `../RP6502_MusicTime/docs/llvm-mos-bug/`.
- `int` is 16 bits: `240 * 160` overflows, and so can `PX()` of more than 511.

## The game
- Space is 1024 x 1024 pixels and wraps. A place is a `uint16_t` in 1/64 pixel, so `(int16_t)(a - b)` is the short way between two. The ship is
  always in the middle of the screen. The 7800's space was 512 x 512 units, two pixels wide and one high.
- Its rules are timed by `frame`, at 60 a second, as there: enemies come while `(frame & 127) <= 5`. `play_step()` has the order of things.
- Scores are in tens.

## The picture (`gfx.c`)
- Plane 0 nebula tiles, plane 1 stars and all the sprites in space, plane 2 text, banner and icons. `put()` writes the list through RW0 as it goes:
  nothing between `gfx_draw()`'s first line and its end may touch RW0. The lists take turns, and `gfx_show()` changes them just after vsync.
- **A painting covers the ships and the sector in XRAM** (`painting_t`), all but the first `ART_KEEP` bytes. `gfx_sector()` loads them again.
- `gen_art.py` draws it all: `models.py` has the ships and Guardians as distance functions, `sdf.py` lights them. A Guardian is its left half, mirrored: anything
  that's not symmetrical is lost. The nebula is 384 x 256 pixels in only 256 tiles, so fine detail in it turns to blocks.
- XRAM is nearly full: `xram.h` fails to compile when it is.
- Text rows are 40 wide, 30 of them. A panel needs the rows above and below it for its edges.

## Sound
- OPL2: all music, streamed (`music.c`). Tunes are text in `tools/songs.py`; `gen_music.py` arranges them. An instrument that's changed must be measured again
  (`tools/hear_music.py --measure`).
- PSG: channels 0-1 the engine, 2-7 three lanes of effects (`gen_sfx.py`). PCM: one sample at a time, by priority.
