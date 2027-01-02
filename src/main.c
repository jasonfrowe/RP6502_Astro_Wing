/* ASTRO WING, for the Picocomputer 6502: after Astro Wing for the Atari 7800. */
#include <rp6502.h>
#include "game.h"
#include "input.h"
#include "music.h"
#include "sfx.h"

uint8_t frame;
uint16_t late, pictures;
volatile uint8_t debug_sector, debug_bot, debug_safe, debug_log;
static struct
{
    uint8_t joy;
    rules_t r;
} logged __attribute__((used)); /* the last whole step, for the tests: they may look at R when it's half way */
static uint8_t vs;

void breathe(void)
{
    uint8_t n = RIA.vsync - vs;
    vs += n;
    music_update(n);
    for (; n; n--)
        sfx_update();
}

int main(void)
{
    launched = ria_attr_get(RIA_ATTR_LAUNCHER) > 0;
    save_load();
    gfx_init();
    input_init();
    music_init();
    sfx_init();
    vs = RIA.vsync;
    title_enter();
    for (;;) {
        vs = RIA.vsync;             /* a load isn't a late picture */
        for (;;) {
            while (vs == RIA.vsync) {}
            uint8_t n = RIA.vsync - vs;
            vs += n;
            gfx_show();
            pictures++;
            if (n > 1)
                late++;
            music_update(n);
            if (n > 3)
                n = 3;
            uint16_t was = st_t;
            for (; n; n--) {
                sfx_update();
                frame++;
                input_update();
                game_step();
                banner_step();
            }
            hud_step();
            gfx_draw();
            if (debug_log) {
                logged.joy = joy;
                logged.r = R;
            }
            if (st_t < was)         /* another state: it may have loaded something */
                break;
        }
    }
}
