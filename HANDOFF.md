# Where it is

Everything in the 7800 game is here: the title with its scores and a demo, six sectors, six Guardians, the relics and what they give, PRO and EASY, game over,
victory, and the high scores. All the tests pass, and it runs on a real Picocomputer.
A 12-page manual is in `docs/manual/`, made by `tools/make_manual.py`: the 7800 manual's story, and this version's facts.

Same controls as the other games (2026-12-30, for V1.1; the user approved it on hardware): Start pauses, with RESUME and TITLE SCREEN; B or Esc goes back, and on the title only points at QUIT, the last line; Start goes on whatever is chosen; View and Xbox do nothing. The manual has the new buttons.

What's different from the 7800:
- One rule, asked for: a Guardian keeps away from the ship by its own middle. The 7800 reckons with a 32 x 64 one, so its Guardians dive at a ship just below them.
- The arrow to the Guardian keeps to the way it has round space until that's the longer by 128 units, never blinks, and slides along the edge of the screen until the Guardian is in sight.
- None of the other rules: `src/rules.c`, built with `AS_7800`, agrees with the ROM in every frame of `tests/7800`. The one thing it hasn't got is the frames that the 7800 dropped when it was busy.
- Things are drawn between the 7800's units, and the ship has a picture half way between two headings, so all moves more smoothly. The screen has 1.25 lines for its one.
- Paintings: the title, a scene before the Flagship, and victory, in place of the drawn screens. Relics are always on the screen.
- A demo after the scores. A shield bubble, sparks, a shaking screen and rocks far off in the Asteroid Belt, all only to look at.
- The songs are the same, note for note, on the OPL2, with a sub-bass, weight for the drums and a quiet echo. The title's changes each time round, not every two minutes.
- The engine is a low, wavering rumble with a little hiss (`sfx_engine()`), kept below the music: the hiss was once louder than it, and harsh. The PSG's noise is always white,
  so it can only be made quieter, not darker. The two have a volume each.

`screenshots/gameplay.gif`, at the top of the README, is the emulator's own pictures, every third frame, with `debug_bot` and `debug_safe` on. It's kept under 10 MB, for Discord.

