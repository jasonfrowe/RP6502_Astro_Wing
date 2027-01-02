# Astro Wing

A space shooter for the [**RP6502 Picocomputer**](https://picocomputer.github.io/): six sectors, six Guardians and five Relics of Power. It's a port of [*Astro Wing: Starfighter*](https://github.com/jasonfrowe/Astrowing) for the Atari 7800, with its own rules, to the frame, and its own songs. The pictures and the sound are new.

<!-- rp6502
preset: llvm-mos/Release
publish: RP6502_Astro_Wing.zip
frames: 120
-->
[![Astro Wing: playing it](screenshots/gameplay.gif)](https://jasonfrowe.github.io/RP6502_Astro_Wing/RP6502_Astro_Wing/)

[Play it in your browser](https://jasonfrowe.github.io/RP6502_Astro_Wing/RP6502_Astro_Wing/), with a gamepad or a keyboard.

📖 **[Read the 12-page manual (5"×7" PDF)](docs/manual/Astro_Wing_Manual_5x7.pdf)**

| | |
|---|---|
| ![The Picket Line](screenshots/picket.png) | ![The Gauntlet](screenshots/gauntlet.png) |
| ![Sector clear](screenshots/clear.png) | ![The Flagship](screenshots/flagship.png) |

## Playing

| | Gamepad | Keyboard |
|---|---|---|
| Turn | d-pad or left stick | Left, Right or A, D |
| Thrust | X, up or a trigger | Up or W |
| Fire | A | Space or Ctrl |
| Pause: a menu, with the title screen | Start | P, Enter or Esc |
| Menus: choose, back | A, B | Enter, Esc |
| Leave the game, if started from the [Arcade](https://github.com/jasonfrowe/RP6502_Arcade) or another launcher | QUIT, on the title | |

Destroy the enemies in a sector and its Guardian comes. An arrow at the edge of the screen points to it until you can see it. It leaps away when it's hurt, and it has a Relic, which makes your ship better.

- **Fighters** (gold) surround you and shoot. 100 points.
- **Interceptors** (green) cross from left to right. 250 points, and every fourth one leaves an orb that restores some of your shield.
- **The asteroid** can't be destroyed. There's one in each sector, and it goes round and round space. It crushes what it hits, for 50 points, and if that's a Guardian it sends it somewhere else.
- **Guardians** pay 10 points a hit and 5000 at the end. If you lose a ship when one is at less than half, it's still at half when you return.

A shot costs 1 of your shield's 100 and ramming an enemy 2. The asteroid takes 10 and a Guardian 20, and that's for every frame that you touch: get away. Left and right on the title choose PRO or EASY, where the fighters are slower and shoot less, they're a little easier to hit, and your shield is filled after each sector, not by 50. Each has its own five best scores, which are saved.

## Sound

All three of the Picocomputer's sound devices play at once: the OPL2 has the music, which is the 7800 game's own four songs, note for note, on instruments fitted to the sound of its POKEY; the PSG the guns, the engine and the chimes, in stereo; and the PCM device samples of explosions and collisions.

## Building

It needs CMake 3.28, Python 3 and [llvm-mos](https://picocomputer.github.io/sdk.html#sdk-install).

```bash
cmake --preset llvm-mos/Release
cmake --build --preset llvm-mos/Release -j8
build/llvm-mos/release/RP6502_Astro_Wing/rp6502-emu build/llvm-mos/release/RP6502_Astro_Wing/RP6502_Astro_Wing.rp6502
python3 tests/run.py
```

The pictures and music are drawn and written by scripts, and what they make is in the repository, so a build doesn't run them. To change them, `pip install -r requirements.txt`, then run `tools/gen_art.py`, `tools/gen_music.py` or `tools/gen_sfx.py`. The paintings are the 7800 game's cover art.

The manual's text is `docs/manual/manual.html`; `tools/make_manual.py` takes its pictures from the built game and prints the PDF.

The game's rules are [src/rules.c](src/rules.c), a translation of the 7800's program. A test plays recordings of the real one against it, 38,000 frames of them, and everything in each must be the same.

On each push to `main`, `.github/workflows/web.yml` builds the game and publishes the web player to GitHub Pages.

## Licence

[GPL v3](LICENSE), as the Atari 7800 game is.
