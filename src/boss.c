/* The Guardians: one at the end of each sector, and it has a Relic. */
#define ASSET_TABLES
#include "game.h"
#include "music.h"
#include "sfx.h"

body_t boss;
bool boss_on, boss_half;
uint8_t boss_hp, boss_flash, boss_dying, boss_frame;
static uint8_t swing, gun, crew, jumps;

/* Somewhere out of sight, but not on the far side of space */
static void anywhere(void)
{
    uint8_t a = rnd() & 31;
    int16_t s = SIN(a), c = COS(a);
    boss.x = ship.x + (uint16_t)PX(s * 5);
    boss.y = ship.y - (uint16_t)PX(c * 5);
    boss.vx = boss.vy = 0;
}

void boss_enter(void)
{
    boss_on = true;
    boss_hp = boss_half ? 50 : 100;
    jumps = boss_half ? 2 : 3;
    boss_dying = boss_flash = boss_frame = 0;
    swing = 0;
    gun = 90;
    crew = 120;
    anywhere();
    if (!demo) {
        banner(BANNER_WARNING, 32, 100);
        sfx_play(SFX_WARNING, SFX_PRI_TOP);
        music_play(SONG_BOSS);
    }
}

bool boss_hit(const body_t *b, uint8_t more)
{
    return boss_on && !boss_dying && near(b, &boss, boss_w[sector] / 2 - 5 + more, boss_h[sector] / 2 - 5 + more);
}

void boss_teleport(void)
{
    boom_at(boss.x, boss.y, PAL_WARP, true);
    spray(&boss, 8, PAL_WARP);
    anywhere();
    boom_at(boss.x, boss.y, PAL_WARP, true);
    sfx_play(SFX_WARP, SFX_PRI_EVENT);
}

void boss_damage(void)
{
    uint8_t by = 6 - sector;
    if (!by)
        by = 1;
    award(1);
    boss_flash = 4;
    sfx_at(SFX_SPARK, SFX_PRI_HIT, pan_of(&boss));
    if (boss_hp > by) {
        boss_hp -= by;
        if (boss_hp <= 50)
            boss_half = true;
        static const uint8_t at[3] = {25, 50, 75};
        if (jumps && boss_hp <= at[jumps - 1]) {
            jumps--;
            boss_teleport();
        }
        return;
    }
    boss_hp = 0;
    boss_dying = 150;
    award(500);
    shake = 40;
    sfx_play(SFX_DOOM, SFX_PRI_TOP);
    if (!demo)
        music_stop();
    for (uint8_t i = 0; i < FIGHTERS; i++)
        if (fighter_on[i]) {    /* its crew go with it */
            fighter_on[i] = 0;
            boom_at(fighter[i].x, fighter[i].y, PAL_FIRE, false);
        }
    for (uint8_t i = 0; i < CHASERS; i++)
        if (chaser_on[i]) {
            chaser_on[i] = 0;
            boom_at(chaser[i].x, chaser[i].y, PAL_FIRE, false);
        }
    for (uint8_t i = 0; i < ESHOTS; i++)
        eshot_t[i] = 0;
}

static void dying(void)
{
    if (boss_dying > 60 && (boss_dying & 7) == 0) {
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
        boss_on = boss_half = false;
        boss_beaten();
    }
}

void boss_step(void)
{
    static const uint8_t speed[SECTORS] = {64, 64, 96, 96, 128, 128}, reload[SECTORS] = {40, 25, 15, 15, 15, 120};
    if (!boss_on)
        return;
    if (boss_flash)
        boss_flash--;
    if (boss_dying) {
        dying();
        return;
    }
    if (gun)
        gun--;
    if (crew)
        crew--;
    boss_frame = gun < 8 ? 2 : gun < 14 ? 1 : 0; /* it opens up to fire */
    if (!in_view(&boss)) {
        boss_frame = 0;
        if (gun < 20)
            gun = 20;
        return;                 /* it waits for us */
    }
    if (++swing >= 120)
        swing = 0;
    int16_t dx = (int16_t)(boss.x - ship.x), dy = (int16_t)(boss.y - ship.y), v = speed[sector];
    boss.vx = swing < 60 ? v : -v;
    boss.vy = swing >= 30 && swing < 90 ? v >> 1 : -(v >> 1);
    if (near(&boss, &ship, 80, 60)) { /* it keeps its distance */
        boss.vx = dx < 0 ? -96 : 96;
        boss.vy = dy < 0 ? -48 : 48;
    }
    /* and it stays where we can see it */
    if (dx > PX(110))
        boss.vx = -v;
    if (dx < PX(-110))
        boss.vx = v;
    if (dy > PX(76))
        boss.vy = -v;
    if (dy < PX(-60))
        boss.vy = v;
    boss.x += (uint16_t)boss.vx;
    boss.y += (uint16_t)boss.vy;
    if (!gun) {
        gun = reload[sector] + (easy ? 10 : 0);
        if (sector < 5) {
            fire_at_ship(&boss);
        } else if (!rock_on) {  /* the Flagship throws rocks */
            uint8_t a = dir32((int16_t)(ship.x - boss.x), (int16_t)(ship.y - boss.y));
            rock = boss;
            rock.y += (uint16_t)PX(26); /* out of its mouth */
            rock.vx = SIN(a) * 2;
            rock.vy = -COS(a) * 2;
            rock_on = 240;
            sfx_at(SFX_LOB, SFX_PRI_HIT, pan_of(&boss));
        }
    }
    if (!crew) {
        crew = 120;
        if (sector)
            launch(&boss);
    }
}
