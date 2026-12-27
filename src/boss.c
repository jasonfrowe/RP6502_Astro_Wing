/* The Guardians, as they look: one at the end of each sector, and it has a Relic. */
#define ASSET_TABLES
#include "game.h"
#include "music.h"
#include "sfx.h"

body_t boss;
bool boss_on;
uint8_t boss_flash, boss_dying, boss_frame;
int16_t way_x, way_y;

/* Space goes round, so there are two ways to it, and near the half way line the shorter one keeps changing. We stay with the one we had
 * until it's the longer by 128 units, and then it takes as much to change back */
static int16_t keep_way(int16_t was, int16_t d)
{
    if (d - was > 256)
        d -= 512;
    else if (was - d > 256)
        d += 512;
    return d > 320 ? d - 512 : d < -320 ? d + 512 : d;
}

void boss_way(int16_t dx, int16_t dy)
{
    int16_t x = keep_way(way_x, dx), y = keep_way(way_y, dy);
    if (x - way_x > 256 || way_x - x > 256 || y - way_y > 256 || way_y - y > 256) {
        x = dx;                 /* it changes: both at once, so that it does so once */
        y = dy;
    }
    way_x = x;
    way_y = y;
}

/* It has been hit for the last time */
void boss_dies(void)
{
    boss_on = true;             /* for a while */
    boss_dying = 150;
    shake = 40;
    sfx_play(SFX_DOOM, SFX_PRI_TOP);
    if (!demo)
        music_stop();
    for (uint8_t i = 0; i < FIGHTERS; i++)
        if (fighter_on[i]) {    /* its crew go with it */
            fighter_on[i] = false;
            boom_at(fighter[i].x, fighter[i].y, PAL_FIRE, false);
        }
    for (uint8_t i = 0; i < CHASERS; i++)
        if (chaser_on[i]) {
            chaser_on[i] = false;
            boom_at(chaser[i].x, chaser[i].y, PAL_FIRE, false);
        }
    for (uint8_t i = 0; i < ESHOTS; i++)
        eshot_on[i] = false;
    for (uint8_t i = 0; i < SHOTS; i++)
        shot_on[i] = false;
    orb_on = false;
}

void boss_dying_step(void)
{
    if ((boss_dying & 7) == 0) {
        uint8_t w = boss_w[sector] / 2, h = boss_h[sector] / 2;
        boom_at(boss.x + (uint16_t)PX((int16_t)(rnd() % (w * 2)) - w), boss.y + (uint16_t)PX((int16_t)(rnd() % (h * 2)) - h), PAL_FIRE, false);
    }
    if (boss_dying == 112 || boss_dying == 90) {
        boom_at(boss.x, boss.y, PAL_FIRE, true);
        spray(&boss, 12, PAL_FIRE);
        shake = 30;
    }
    if (--boss_dying == 84) {
        boss_dying = 0;
        boss_on = false;
        boss_beaten();
    }
}

void boss_show(void)
{
    if (boss_flash)
        boss_flash--;
    uint8_t t = R.boss_asteroid_cooldown;
    boss_frame = !R.boss_on ? 0 : t < 8 ? 2 : t < 14 ? 1 : 0; /* it opens up to fire */
}

/* What the rules tell us, just as it happens */
void rules_event(uint8_t what)
{
    if (what == EV_BOSS_HIT) {
        boss_flash = 4;
        sfx_at(SFX_SPARK, SFX_PRI_HIT, pan_of(&boss));
    } else if (what == EV_TELEPORT) {
        way_x = way_y = 0;      /* the short way, from now */
        if (!boss_on)
            return;             /* it has only come */
        boom_at(boss.x, boss.y, PAL_WARP, true);
        spray(&boss, 8, PAL_WARP);
        sfx_play(SFX_WARP, SFX_PRI_EVENT);
    } else if (!demo && state == ST_PLAY) {
        banner(BANNER_WARNING, 32, 100);
        sfx_play(SFX_WARNING, SFX_PRI_TOP);
        music_play(SONG_BOSS);
    }
}
