/* See rules.h. The comments name the routines of astrowing.bas. */
#include <string.h>
#include "rules.h"

#define LO(v) ((uint8_t)(v))
#define HI(v) ((uint8_t)((v) >> 8))
#define NEG(v) ((uint8_t)(0 - (v)))
#define MINUS(v) ((v) >= 128)

rules_t R __attribute__((used)); /* the tests look at it */

static const uint8_t sin_table[16] = {0, 2, 3, 4, 4, 4, 3, 2, 0, 254, 253, 252, 252, 252, 253, 254};
static const uint8_t cos_table[16] = {6, 6, 4, 2, 0, 254, 252, 250, 250, 250, 252, 254, 0, 2, 4, 6};

/* 7800basic's rand */
uint8_t rules_rand(void)
{
    uint8_t a = R.rand >> 1, c = R.rand16 >> 7;
    R.rand16 = (uint8_t)(R.rand16 << 1 | (R.rand & 1));
    if (c)
        a ^= 0xB4;
    R.rand = a;
    return a ^ R.rand16;
}

static uint8_t off(uint8_t v)
{
    return MINUS(v) ? NEG(v) : v;
}

/* Is it less than r from there? As a byte, so it goes round */
static bool within(uint8_t v, uint8_t r)
{
    return off(v) < r;
}

/* A signed byte added to a place in space */
static void move(uint16_t *at, uint8_t by)
{
    *at = (MINUS(by) ? *at - NEG(by) : *at + by) & SPACE;
}

/* The same by quarters, and what's over is kept, whichever way that was */
static void creep(uint16_t *at, uint8_t *acc, uint8_t by)
{
    uint8_t w = (uint8_t)(*acc + off(by));
    *acc = w & 3;
    w >>= 2;
    move(at, MINUS(by) ? NEG(w) : w);
}

/* ---------------------------------------------------------------- what's lost, and won */

static void hurt(uint8_t by)
{
    if (rules_harm(by))
        R.player_shield = R.player_shield < by ? 0 : R.player_shield - by;
}

/* true when that was the last of them */
static bool one_less(uint16_t tens)
{
    if (R.current_level < 6 && R.fighters_remaining > 0)
        R.fighters_remaining--;
    rules_score(tens);
    return R.fighters_remaining == 0;
}

static void energy_drop(uint8_t i)
{
    R.bf_kill_count++;
    if (R.bf_kill_count >= 4 && !R.energy_on) {
        R.energy_on = 1;
        R.energy_timer = 240;
        R.energy_x = R.bfx[i];
        R.energy_y = R.bfy[i];
        R.bf_kill_count = 0;
    }
}

/* ---------------------------------------------------------------- the ship */

static void apply_thrust(void)
{
    uint8_t a = sin_table[R.angle], most = R.current_level >= 3 ? 190 : 120;
    if (!MINUS(a))
        R.vx_p += a;
    else
        R.vx_m += NEG(a);
    a = cos_table[R.angle];
    if (!MINUS(a))
        R.vy_m += a;
    else
        R.vy_p += NEG(a);
    if (R.vx_p > most)
        R.vx_p = most;
    if (R.vx_m > most)
        R.vx_m = most;
    if (R.vy_p > most)
        R.vy_p = most;
    if (R.vy_m > most)
        R.vy_m = most;
}

static void neutralize(uint8_t *a, uint8_t *b)
{
    uint8_t common = *a < *b ? *a : *b;
    *a -= common;
    *b -= common;
}

static void friction(uint8_t *v)
{
    *v = *v < 2 ? 0 : *v - 1;
}

static void apply_friction(void)
{
    friction(&R.vx_p);
    friction(&R.vx_m);
    friction(&R.vy_p);
    friction(&R.vy_m);
}

/* Whole units to move everything by, in 64ths */
static uint8_t scroll(uint8_t p, uint8_t *acc_p, uint8_t m, uint8_t *acc_m)
{
    uint8_t v = (uint8_t)(p + *acc_p), by = 0;
    *acc_p = v & 63;
    if (v >> 6)
        by = v >> 6;
    v = (uint8_t)(m + *acc_m);
    *acc_m = v & 63;
    if (v >> 6)
        by = NEG(v >> 6);
    return by;
}

static void fire_bullet(void)
{
    for (uint8_t i = 0; i < 4; i++)
        if (!R.blife[i]) {
            R.blife[i] = 60;
            R.bul_x[i] = PX_SCR + 6;
            R.bul_y[i] = PY_SCR + 6;
            R.bul_vx[i] = sin_table[R.angle];
            R.bul_vy[i] = NEG(cos_table[R.angle]);
            R.bcooldown = R.current_level >= 5 ? 8 : R.current_level >= 2 ? 15 : 25;
            return;
        }
}

static void update_bullets(void)
{
    for (uint8_t i = 0; i < 4; i++) {
        if (!R.blife[i])
            continue;
        R.bul_x[i] += R.bul_vx[i];
        if (R.bul_x[i] > 170 && R.bul_x[i] < 240)
            R.blife[i] = 0;
        R.bul_y[i] += R.bul_vy[i];
        if (R.bul_y[i] > 200)
            R.blife[i] = 0;
        if (R.blife[i])
            R.blife[i]--;
    }
}

static void shift_universe(void)
{
    uint8_t x = NEG(R.scroll_x), y = NEG(R.scroll_y);
    for (uint8_t i = 0; i < 4; i++) {
        if (R.elife[i]) {
            move(&R.ex[i], x);
            move(&R.ey[i], y);
        }
        if (R.eblife[i]) {
            R.ebul_x[i] += x;
            R.ebul_y[i] += y;
        }
    }
    for (uint8_t i = 0; i < 2; i++)
        if (R.bflife[i]) {
            move(&R.bfx[i], x);
            move(&R.bfy[i], y);
        }
    if (R.alife) {
        move(&R.ax, x);
        move(&R.ay, y);
    }
    if (R.energy_on) {
        move(&R.energy_x, x);
        move(&R.energy_y, y);
    }
    if (R.boss_state) {
        move(&R.boss_x, x);
        move(&R.boss_y, y);
    }
    if (R.bf_bul_life) {
        R.bf_bul_x += x;
        R.bf_bul_y += y;
    }
}

/* ---------------------------------------------------------------- the fighters */

/* A shot from x, y of the screen, one of eight ways */
static void aim(uint8_t i, uint8_t x, uint8_t y)
{
    R.eblife[i] = 120;
    R.ebul_x[i] = x;
    R.ebul_y[i] = y;
    x = PX_SCR + 8 - x;
    y = PY_SCR + 8 - y;
    R.ebul_vx[i] = MINUS(x) ? 252 : 4;
    R.ebul_vy[i] = MINUS(y) ? 252 : 4;
    x = off(x);
    y = off(y);
    if (x >> 1 > y)
        R.ebul_vy[i] = 0;
    if (y >> 1 > x)
        R.ebul_vx[i] = 0;
}

static void fire_enemy_bullet(uint8_t e)
{
    for (uint8_t i = 0; i < 4; i++)
        if (!R.eblife[i]) {
            if (R.e_on[e]) {
                aim(i, R.ex_scr[e], R.ey_scr[e]);
                R.ecooldown = R.enemy_fire_cooldown;
            }
            return;
        }
}

/* Faster that way, up to 3 */
static void chase(uint8_t *v, uint16_t at, uint8_t to)
{
    if (HI(at) && MINUS((uint8_t)(to - LO(at)))) {
        if (*v > 253 || *v < 128)
            --*v;
    } else if (*v < 3 || *v > 128) {
        ++*v;
    }
}

static void update_enemy(void)
{
    /* The source means them to go round four corners about us in turn, and to fire in turn. But the compiler takes its variable
     * `rand_val` for `rand`: they make for one corner or another by chance, and that's the game that was tuned. */
    for (uint8_t i = 0; i < 4; i++) {
        if (!R.elife[i]) {
            if ((R.frame & 127) > 5)
                continue;
            R.elife[i] = 1;
            R.evx[i] = R.evy[i] = 0;
            R.ex[i] = MINUS(rules_rand()) ? 256 + PX_SCR + 90 : 256 + PX_SCR - 90;
            uint8_t y = rules_rand();
            R.ey[i] = 256 + (y < 10 ? 10 : y > 180 ? 180 : y);
            continue;
        }
        if (R.elife[i] > 1) {   /* it explodes */
            if (--R.elife[i] == 1)
                R.elife[i] = 0;
            continue;
        }
        if (R.frame & R.enemy_move_mask)
            continue;
        uint8_t to = rules_rand() & 1 ? PX_SCR + 30 : PX_SCR - 30;
        if (!(R.frame & 3)) {
            chase(&R.evx[i], R.ex[i], to);
            chase(&R.evy[i], R.ey[i], rules_rand() & 2 ? PY_SCR + 55 : PY_SCR - 55);
        }
        move(&R.ex[i], R.evx[i]);
        move(&R.ey[i], R.evy[i]);
        if (!R.ecooldown && !(rules_rand() & 15))
            fire_enemy_bullet(i);
    }
}

static void update_enemy_bullets(void)
{
    for (uint8_t i = 0; i < 4; i++) {
        if (!R.eblife[i])
            continue;
        R.eblife[i]--;
        R.ebul_x[i] += R.ebul_vx[i];
        R.ebul_y[i] += R.ebul_vy[i];
        if ((R.ebul_x[i] > 165 && R.ebul_x[i] < 240) || R.ebul_y[i] > 200)
            R.eblife[i] = 0;
    }
}

/* ---------------------------------------------------------------- the blue fighters */

static void do_spawn_bf(uint8_t i)
{
    uint8_t y = rules_rand();
    R.bflife[i] = 1;
    R.bfx[i] = 200;
    R.bfy[i] = 256 + (y < 20 ? 20 : y > 172 ? 172 : y);
}

static void spawn_blue_fighter(void)
{
    for (uint8_t i = 0; i < 2; i++)
        if (!R.bflife[i]) {
            do_spawn_bf(i);
            return;
        }
}

static void update_blue_fighters(void)
{
    for (uint8_t i = 0; i < 2; i++) {
        if (!R.bflife[i])
            continue;
        if (R.bflife[i] > 1 && --R.bflife[i] == 1) {
            R.bflife[i] = 0;    /* until then it goes on, and may fire, though it's exploding */
            continue;
        }
        uint8_t x = LO(R.bfx[i]), y = LO(R.bfy[i]);
        if (!R.bf_bul_life && !R.bf_fire_cooldown && HI(R.bfx[i]) && HI(R.bfy[i]) && x <= 152 && y <= 184) {
            R.bf_bul_life = 60;
            R.bf_fire_cooldown = 30;
            R.bf_bul_x = x + 4;
            R.bf_bul_y = y + 4;
            R.bf_bul_vx = PX_SCR > x ? 4 : 252;
            R.bf_bul_vy = PY_SCR > y ? 4 : 252;
        }
        if (HI(R.bfx[i]) && HI(R.bfy[i]) && x > 200)
            do_spawn_bf(i);
        x = R.bfx_acc[i];       /* three quarters of a unit */
        R.bfx_acc[i] += 192;
        if (R.bfx_acc[i] < x)
            move(&R.bfx[i], 1);
        y = R.bfy_acc[i];       /* half of one, up or down */
        R.bfy_acc[i] += 128;
        if (MINUS((uint8_t)(R.frame + (i ? 128 : 0)))) {
            if (R.bfy_acc[i] >= y)
                move(&R.bfy[i], 255);
        } else if (R.bfy_acc[i] < y) {
            move(&R.bfy[i], 1);
        }
    }
}

static void update_bf_bullet(void)
{
    if (!R.bf_bul_life)
        return;
    R.bf_bul_life--;
    R.bf_bul_x += R.bf_bul_vx;
    if (R.bf_bul_x > 165 && R.bf_bul_x < 240)
        R.bf_bul_life = 0;
    R.bf_bul_y += R.bf_bul_vy;
    if (R.bf_bul_y > 195 && R.bf_bul_y < 240)
        R.bf_bul_life = 0;
}

/* ---------------------------------------------------------------- the asteroid: one, for as long as the level lasts */

static void update_asteroid(void)
{
    if (!R.alife) {
        if (R.current_level == 6 || (R.frame & 127) > 5)
            return;
        R.ax = R.ay = 128;
        R.ax_scr = R.ay_scr = 240;
        uint8_t a = (R.frame + PX_SCR + PY_SCR) & 15;
        R.avx = sin_table[a];
        R.avy = cos_table[a];
        if (R.current_level >= 3) {
            R.avx += R.avx;
            R.avy += R.avy;
        }
        R.alife = 1;
    }
    creep(&R.ax, &R.ast_acc_x, R.avx);
    creep(&R.ay, &R.ast_acc_y, R.avy);
    if (R.current_level == 6) {
        if (R.asteroid_timer)
            R.asteroid_timer--;
        if (!R.asteroid_timer && !R.a_on)
            R.alife = 0;
    }
}

/* ---------------------------------------------------------------- the Guardian */

static void teleport_boss(void)
{
    do {
        rules_rand();
        R.boss_x = rules_rand();
        R.boss_x |= (uint16_t)(rules_rand() & 1) << 8;
        R.boss_y = rules_rand();
        R.boss_y |= (uint16_t)(rules_rand() & 1) << 8;
    } while (HI(R.boss_x) && HI(R.boss_y) && (within(LO(R.boss_x) - PX_SCR, 100) || within(LO(R.boss_y) - PY_SCR, 100)));
    R.bvx = R.bvy = 0;
    rules_event(EV_TELEPORT);
}

static void init_boss(void)
{
    if (R.boss_checkpoint) {
        R.boss_hp = 50;
        R.boss_state = 2;
    } else {
        R.boss_hp = 100;
        R.boss_state = 4;
    }
    teleport_boss();
    R.boss_on = 0;
    for (uint8_t i = 0; i < 4; i++)
        R.eblife[i] = 0;
    R.boss_fighter_timer = 60;
    R.boss_asteroid_cooldown = 120;
    rules_event(EV_BOSS);
}

static void boss_spawn_fighter(void)
{
    for (uint8_t i = 0; i < 4; i++)
        if (!R.elife[i]) {
            R.elife[i] = 1;
            R.evx[i] = R.evy[i] = 0;
            R.ex[i] = (R.boss_x + 16) & SPACE;
            R.ey[i] = (R.boss_y + 32) & SPACE;
            R.boss_fighter_timer = 120;
            return;
        }
    R.boss_fighter_timer = 30;
}

/* 5 quarters towards it, if it's more than 10 away. hi:lo is how far */
static uint8_t throw_at(uint8_t lo, uint8_t hi)
{
    if (hi == 1)
        hi = 255;
    if (hi == 254)
        hi = 0;
    if (hi == 0 && lo > 10)
        return 5;
    if (hi == 255 && NEG(lo) > 10)
        return 251;
    return 0;
}

/* The middle of it, from its corner */
uint8_t rules_boss_bx(void)
{
    return R.current_level == 1 || R.current_level == 3 ? 8 : 16;
}

uint8_t rules_boss_by(void)
{
    return R.current_level >= 5 ? 16 : 8;
}

static void boss_special_attack(void)
{
    if (!R.boss_on)
        return;
    if (R.current_level < 6) {
        for (uint8_t i = 0; i < 4; i++)
            if (!R.eblife[i]) {
                aim(i, R.boss_scr_x + rules_boss_bx(), R.boss_scr_y + rules_boss_by());
                R.boss_asteroid_cooldown = R.current_level == 1 ? 40 : R.current_level == 2 ? 25 : 15;
                return;
            }
        return;
    }
    if (R.alife) {
        R.boss_asteroid_cooldown = 30;
        return;
    }
    R.alife = 1;
    R.asteroid_timer = 240;
    R.ax = (R.boss_x + 8) & SPACE;
    R.ay = (R.boss_y + 16) & SPACE;
    uint16_t d = 256 + PX_SCR - R.ax;
    R.avx = throw_at(LO(d), HI(d));
    d = 256 + PY_SCR - R.ay - 8;
    R.avy = throw_at(LO(d), HI(d));
    R.boss_asteroid_cooldown = 120;
}

static void boss_moves(void)
{
    if (R.boss_asteroid_cooldown)
        R.boss_asteroid_cooldown--;
    if (!R.boss_asteroid_cooldown)
        boss_special_attack();
    if (!R.boss_on) {
        R.bvx = R.bvy = 0;
        return;
    }
    uint8_t v = R.current_level >= 5 ? 4 : R.current_level >= 3 ? 3 : 2, x = R.boss_scr_x, y = R.boss_scr_y;
    R.bvy = 0;
    if (++R.boss_move_phase >= 120)
        R.boss_move_phase = 0;
    R.bvx = R.boss_move_phase < 60 ? v : NEG(v);
    /* it stays on the screen */
    if (x > 136 && x < 210)
        R.bvx = 253;
    if (x < 24 || x >= 210)
        R.bvx = 3;
    if (y > 168 && y < 240)
        R.bvy = 253;
    if (y < 24 || y >= 240)
        R.bvy = 3;
    /* and out of our way */
#ifdef AS_7800
    x += 16 - (PX_SCR + 8);     /* as if it were 32 x 64, so one that's just above us dives into us */
    y += 32 - (PY_SCR + 8);
#else
    x += rules_boss_bx() - (PX_SCR + 8);
    y += rules_boss_by() - (PY_SCR + 8);
#endif
    if (within(x, 40) && within(y, 40)) {
        R.bvx = MINUS(x) ? 253 : 3;
        R.bvy = MINUS(y) ? 253 : 3;
    }
    creep(&R.boss_x, &R.boss_acc_x, R.bvx);
    creep(&R.boss_y, &R.boss_acc_y, R.bvy);
}

static void update_boss(void)
{
    if (!R.boss_state)
        return;
    if (R.boss_fighter_timer)
        R.boss_fighter_timer--;
    if (!R.boss_fighter_timer) {
        if (R.current_level >= 2)
            boss_spawn_fighter();
        else
            R.boss_fighter_timer = 60;
        boss_moves();           /* there's no return before the rest there, so it moves twice */
    }
    boss_moves();
}

/* ---------------------------------------------------------------- check_collisions */

static void bullets_hit(void)
{
    uint8_t reach = R.game_difficulty ? 16 : 15;
    for (uint8_t b = 0; b < 4; b++) {
        if (!R.blife[b])
            continue;
        uint8_t x = R.bul_x[b] - 2, y = R.bul_y[b] - 2;
        for (uint8_t i = 0; i < 4; i++) /* it goes through them */
            if (R.e_on[i] && R.elife[i] == 1 && within(x - R.ex_scr[i], reach) && within(y - R.ey_scr[i], reach)) {
                R.blife[b] = 0;
                R.elife[i] = 18;
                if (one_less(10))
                    return;
            }
        for (uint8_t i = 0; i < 2; i++)
            if (R.bf_on[i] && R.bflife[i] == 1 && within(x - R.bfx_scr[i], reach + 3) && within(y - R.bfy_scr[i], reach + 3)) {
                R.blife[b] = 0;
                R.bflife[i] = 18;
                bool last = one_less(25);
                energy_drop(i);
                if (last)
                    return;
                break;
            }
    }
}

/* Away from it, at 2 units a frame. a is where we are from it, as a byte */
static void bounce(bool left, bool up)
{
    R.vx_m = left ? 128 : 0;
    R.vx_p = left ? 0 : 128;
    R.vy_m = up ? 128 : 0;
    R.vy_p = up ? 0 : 128;
}

/* false when the rest isn't looked at */
static bool asteroid_hits(void)
{
    for (uint8_t b = 0; b < 4; b++)
        if (R.blife[b] && within(R.bul_x[b] - R.ax_scr - 6, 12) && within(R.bul_y[b] - R.ay_scr - 6, 22))
            R.blife[b] = 0;
    uint8_t x = PX_SCR - R.ax_scr, y = PY_SCR - R.ay_scr;
    if (within(x, 14) && within(y, 24)) {
        hurt(10);
        if (!R.player_shield)
            return false;
        bounce(MINUS(x), MINUS(y));
        R.avx = MINUS(x) ? 3 : 253;
        R.avy = MINUS(y) ? 3 : 253;
    }
    for (uint8_t i = 0; i < 4; i++)
        if (R.e_on[i] && R.elife[i] == 1 && within(R.ex_scr[i] - R.ax_scr, 14) && within(R.ey_scr[i] - R.ay_scr, 24)) {
            R.elife[i] = 18;
            if (one_less(5))
                return false;
        }
    for (uint8_t i = 0; i < 2; i++)
        if (R.bf_on[i] && R.bflife[i] == 1 && within(R.bfx_scr[i] - R.ax_scr, 14) && within(R.bfy_scr[i] - R.ay_scr, 24)) {
            R.bflife[i] = 18;
            if (one_less(5))
                return false;
        }
    for (uint8_t i = 0; i < 4; i++)
        if (R.eblife[i] && within(R.ebul_x[i] - R.ax_scr, 12) && within(R.ebul_y[i] - R.ay_scr, 22))
            R.eblife[i] = 0;
    return true;
}

static void boss_hits(void)
{
    uint8_t bx = rules_boss_bx(), by = rules_boss_by();
    for (uint8_t b = 0; b < 4; b++) {
        if (!R.blife[b] || !within(R.bul_x[b] - R.boss_scr_x - bx, bx) || !within(R.bul_y[b] - R.boss_scr_y - by, by))
            continue;
        R.blife[b] = 0;
        uint8_t w = 7 - R.current_level;
        R.boss_hp = R.boss_hp < w ? 0 : R.boss_hp - w;
        rules_event(EV_BOSS_HIT);
        rules_score(1);
        if (R.boss_hp <= 75 && R.boss_state == 4) {
            R.boss_state = 3;
            teleport_boss();
        }
        if (R.boss_hp <= 50)
            R.boss_checkpoint = 1;
        if (R.boss_hp <= 50 && R.boss_state == 3) {
            R.boss_state = 2;
            teleport_boss();
        }
        if (R.boss_hp <= 25 && R.boss_state == 2) {
            R.boss_state = 1;
            teleport_boss();
        }
        if (!R.boss_hp) {
            R.boss_state = 5;
            R.boss_on = 0;
            R.fighters_remaining = 0;
            rules_score(500);
            return;
        }
    }
    if (R.current_level < 6 && R.a_on && within(R.ax_scr + 8 - R.boss_scr_x - bx, bx + 8) && within(R.ay_scr + 8 - R.boss_scr_y - by, by + 8))
        teleport_boss();
    if (within(PX_SCR + 8 - R.boss_scr_x - bx, 8 + (bx == 8 ? 6 : 12)) && within(PY_SCR + 8 - R.boss_scr_y - by, 8 + (by == 8 ? 6 : 12))) {
        hurt(20);
        bounce(PX_SCR < R.boss_scr_x, PY_SCR < R.boss_scr_y);
    }
}

static void check_collisions(void)
{
    if (R.energy_on && HI(R.energy_x) && HI(R.energy_y) && within(LO(R.energy_x) - 78, 12) && within(LO(R.energy_y) - 96, 12)) {
        R.energy_on = 0;
        R.player_shield = R.player_shield > 90 ? 100 : R.player_shield + 10;
    }
    bool some = R.fighters_remaining > 0;
    bullets_hit();
    if (some && !R.fighters_remaining)
        return;
    if (!some)                  /* with none left, one that's hit ends it for this frame */
        for (uint8_t i = 0; i < 4; i++)
            if (R.elife[i] == 18 || (i < 2 && R.bflife[i] == 18))
                return;
    if (R.bf_bul_life && within(PX_SCR - R.bf_bul_x + 7, 8) && within(PY_SCR - R.bf_bul_y + 7, 8)) {
        R.bf_bul_life = 0;
        hurt(1);
        if (!R.player_shield)
            return;
    }
    for (uint8_t i = 0; i < 4; i++)
        if (R.e_on[i] && R.elife[i] == 1 && within(PX_SCR - R.ex_scr[i] + 4, 11) && within(PY_SCR - R.ey_scr[i], 11)) {
            R.elife[i] = 18;
            hurt(2);
            if (one_less(10) || !R.player_shield)
                return;
        }
    for (uint8_t i = 0; i < 2; i++)
        if (R.bf_on[i] && R.bflife[i] == 1 && within(PX_SCR - R.bfx_scr[i] + 4, 11) && within(PY_SCR - R.bfy_scr[i], 11)) {
            R.bflife[i] = 18;
            hurt(2);
            bool last = one_less(10);
            energy_drop(i);
            if (last || !R.player_shield)
                return;
        }
    if (R.a_on && !asteroid_hits())
        return;
    for (uint8_t i = 0; i < 4; i++)
        if (R.eblife[i] && within(PX_SCR - R.ebul_x[i] + 7, 8) && within(PY_SCR - R.ebul_y[i] + 7, 8)) {
            R.eblife[i] = 0;
            hurt(1);
            if (!R.player_shield)
                return;
        }
    if (R.boss_state && R.boss_on)
        boss_hits();
}

/* ---------------------------------------------------------------- where it all is on the screen */

/* It's there up to a, to the right or below; or from b, off the left or the top */
static bool seen(uint16_t at, uint8_t a, uint8_t b, uint8_t *scr)
{
    *scr = LO(at);
    return HI(at) ? LO(at) <= a : LO(at) >= b;
}

static void update_render_coords(void)
{
    for (uint8_t i = 0; i < 4; i++)
        R.e_on[i] = R.elife[i] && seen(R.ex[i], 170, 240, &R.ex_scr[i]) && seen(R.ey[i], 210, 240, &R.ey_scr[i]);
    R.a_on = R.alife && seen(R.ax, 170, 230, &R.ax_scr) && seen(R.ay, 192, 192, &R.ay_scr);
    R.boss_on = R.boss_state && seen(R.boss_x, 170, 214, &R.boss_scr_x) && seen(R.boss_y, 192, 192, &R.boss_scr_y);
    for (uint8_t i = 0; i < 2; i++)
        R.bf_on[i] = R.bflife[i] && seen(R.bfx[i], 159, 248, &R.bfx_scr[i]) && seen(R.bfy[i], 191, 248, &R.bfy_scr[i]);
}

/* ---------------------------------------------------------------- main_loop */

static uint8_t rest_of_frame(void)
{
    if (!R.fighters_remaining && !R.boss_state)
        init_boss();
    if (!R.fighters_remaining && R.boss_state == 5)
        return RULES_CLEAR;
    if (!R.player_shield)
        return RULES_LOST;
    apply_friction();
    if (rules_rand() < 25)
        spawn_blue_fighter();
    update_render_coords();
    return RULES_ON;
}

void rules_wait(void)
{
    R.frame++;
    R.scroll_x = R.scroll_y = 0;
    rest_of_frame();
}

uint8_t rules_step(uint8_t joy)
{
    R.frame++;
    if (R.rot_timer)
        R.rot_timer--;
    if (!R.rot_timer && (joy & (JOY_LEFT | JOY_RIGHT))) {
        if (joy & JOY_LEFT)
            R.angle = (R.angle - 1) & 15;
        if (joy & JOY_RIGHT)
            R.angle = (R.angle + 1) & 15;
        R.rot_timer = 4;
    }
    if (joy & JOY_UP)
        apply_thrust();
    if (R.bcooldown)
        R.bcooldown--;
    if ((joy & JOY_FIRE) && !R.bcooldown)
        fire_bullet();
    neutralize(&R.vx_p, &R.vx_m);
    neutralize(&R.vy_p, &R.vy_m);
    if (R.energy_on == 1 && --R.energy_timer == 0)
        R.energy_on = 0;
    R.scroll_x = scroll(R.vx_p, &R.rx, R.vx_m, &R.acc_mx);
    R.scroll_y = scroll(R.vy_p, &R.ry, R.vy_m, &R.acc_my);
    update_blue_fighters();
    shift_universe();
    update_bullets();
    if (R.ecooldown)
        R.ecooldown--;
    update_enemy();
    update_enemy_bullets();
    update_asteroid();
    update_bf_bullet();
    if (R.bf_fire_cooldown)
        R.bf_fire_cooldown--;
    update_boss();
    check_collisions();
    return rest_of_frame();
}

/* ---------------------------------------------------------------- beginnings */

void rules_restart(void)
{
    R.vx_p = R.vx_m = R.vy_p = R.vy_m = 0;
    R.rx = R.ry = R.acc_mx = R.acc_my = 0;
    R.angle = R.rot_timer = 0;
    R.boss_state = R.boss_on = 0;
    R.frame = 0;
    if (R.current_level == 6)
        init_boss();
    memset(R.elife, 0, sizeof(R.elife));
    memset(R.blife, 0, sizeof(R.blife));
    memset(R.eblife, 0, sizeof(R.eblife));
    R.bflife[0] = R.bflife[1] = 0;
    R.bf_bul_life = R.bf_fire_cooldown = 0;
    R.energy_on = R.bf_kill_count = 0;
    spawn_blue_fighter();
    spawn_blue_fighter();
    R.alife = 0;
    R.ax = R.ay = 128;
    R.avx = R.avy = 0;
    R.ax_scr = R.ay_scr = 240;
    update_render_coords();
}

void rules_level(uint8_t level)
{
    static const uint8_t many[6] = {20, 40, 60, 80, 99, 99}, mask[6] = {2, 1, 1, 0, 0, 0}, wait[6] = {60, 45, 30, 25, 20, 20};
    R.boss_checkpoint = 0;
    R.current_level = level;
    level--;
    R.fighters_remaining = many[level];
    R.enemy_move_mask = mask[level] | (R.game_difficulty ? 1 : 0);
    R.enemy_fire_cooldown = wait[level] + (R.game_difficulty ? 10 : 0);
    rules_restart();
}

void rules_new_game(uint8_t level, uint8_t easy)
{
    uint8_t a = R.rand, b = R.rand16;
    memset(&R, 0, sizeof(R));
    R.rand = a | b ? a : 1;     /* it would stay 0 */
    R.rand16 = b;
    R.game_difficulty = easy;
    R.player_shield = 100;
    rules_level(level);
}
