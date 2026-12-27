/*
 * A frame of the game: rules.c plays it, and here it's shown and heard. The 7800's 160 x 192 units fill our 320 x 240, so one is 2
 * pixels wide and 1.25 high, and what's on its screen is on ours. It moved things by whole units, and we show where they are between.
 * Nothing in here may change the rules' numbers.
 */
#include <string.h>
#include "game.h"
#include "input.h"
#include "sfx.h"

body_t ship, shot[SHOTS], eshot[ESHOTS], fighter[FIGHTERS], chaser[CHASERS], rock, orb, spark[SPARKS];
uint8_t heading;
bool ship_there, burning;
bool shot_on[SHOTS], eshot_on[ESHOTS], orb_on;
uint8_t shot_h[SHOTS];
bool fighter_on[FIGHTERS], chaser_on[CHASERS], rock_on;
uint8_t spark_t[SPARKS], spark_pal[SPARKS];
boom_t boom[BOOMS];
uint8_t bubble, shake;
uint8_t sector, lives, easy, won;
uint16_t score;
bool demo;

uint8_t joy;
static uint8_t alarm_t;
static int8_t turned;
static uint8_t blife[SHOTS], eblife[ESHOTS]; /* as they were */

const int8_t sin32[32] = {0, 12, 24, 36, 45, 53, 59, 63, 64, 63, 59, 53, 45, 36, 24, 12, 0, -12, -24, -36, -45, -53, -59, -63, -64, -63, -59, -53, -45, -36, -24, -12};

uint8_t rnd(void)
{
    static uint16_t r = 0xACE1;
    r ^= r << 7;
    r ^= r >> 9;
    r ^= r << 8;
    return (uint8_t)r;
}

static uint16_t size(int16_t d)
{
    return d < 0 ? (uint16_t)-d : (uint16_t)d;
}

/* The heading from here to there */
uint8_t dir32(int16_t dx, int16_t dy)
{
    uint16_t ax = size(dx), ay = size(dy);
    while ((ax | ay) >= 256) {
        ax >>= 1;
        ay >>= 1;
    }
    bool wide = ax > ay;
    uint8_t big = (uint8_t)(wide ? ax : ay), small = (uint8_t)(wide ? ay : ax);
    uint16_t s = (uint16_t)small * 64;
    uint8_t a = s < (uint16_t)big * 6 ? 0 : s < (uint16_t)big * 19 ? 1 : s < (uint16_t)big * 34 ? 2 : s < (uint16_t)big * 53 ? 3 : 4;
    if (wide)
        a = 8 - a;              /* from up, to the right */
    if (dy > 0)
        a = 16 - a;
    if (dx < 0)
        a = 32 - a;
    return a & 31;
}

static bool near(const body_t *a, const body_t *b, uint8_t rx, uint8_t ry)
{
    return size((int16_t)(a->x - b->x)) < (uint16_t)rx * 64 && size((int16_t)(a->y - b->y)) < (uint16_t)ry * 64;
}

bool in_view(const body_t *b)
{
    return near(b, &ship, 160, 120);
}

int8_t pan_of(const body_t *b)
{
    int16_t d = (int16_t)(b->x - ship.x) >> 8; /* -128 to 127, 4 pixels each */
    return d > 48 ? 48 : d < -48 ? -48 : (int8_t)d;
}

static void fly(body_t *b)
{
    b->x += (uint16_t)b->vx;
    b->y += (uint16_t)b->vy;
}

/* ---------------------------------------------------------------- what's only to look at */

void boom_at(uint16_t x, uint16_t y, uint8_t pal, bool big)
{
    uint8_t best = 0;           /* a free one, or the oldest */
    for (uint8_t i = 0; i < BOOMS; i++) {
        if (!boom[i].t) {
            best = i;
            break;
        }
        if (boom[i].t > boom[best].t)
            best = i;
    }
    boom[best].x = x;
    boom[best].y = y;
    boom[best].t = 1;
    boom[best].pal = pal;
    boom[best].big = big;
}

static void spark_at(const body_t *b, int16_t vx, int16_t vy, uint8_t t, uint8_t pal)
{
    static uint8_t next;
    if (++next >= SPARKS)
        next = 0;
    spark[next].x = b->x;
    spark[next].y = b->y;
    spark[next].vx = vx;
    spark[next].vy = vy;
    spark_t[next] = t;
    spark_pal[next] = pal;
}

void spray(const body_t *b, uint8_t n, uint8_t pal)
{
    while (n--) {
        uint8_t a = rnd(), v = rnd();
        int16_t k = 1 + (v & 1) + ((v >> 1) & 1);
        spark_at(b, SIN(a) * k + (b->vx >> 1), -COS(a) * k + (b->vy >> 1), 10 + (v >> 4), pal);
    }
}

/* ---------------------------------------------------------------- where the rules have things */

#define U8(v) ((int8_t)(v))
static int16_t rest_x, rest_y; /* what the universe has yet to be moved by, in 1/64 pixel */

/* A thing so many units from the middle of the ship, and quarters of one more: 1/64 pixel, 128 for a unit across and 80 down */
static void put_at(body_t *b, int16_t dx, int16_t dy, int8_t qx, int8_t qy)
{
    b->x = ship.x + ((uint16_t)dx << 7) + (uint16_t)(qx * 32) - (uint16_t)rest_x;
    b->y = ship.y + ((uint16_t)dy << 6) + ((uint16_t)dy << 4) + (uint16_t)(qy * 20) - (uint16_t)rest_y;
}

/* The short way round space, from the ship's middle, for a thing whose middle is mx, my from its corner */
static int16_t apart(uint16_t at, uint8_t middle, uint8_t ship_scr)
{
    int16_t d = (int16_t)((at + middle - 256 - ship_scr - 8) & SPACE);
    return d > 255 ? d - 512 : d;
}

static void place_at(body_t *b, uint16_t x, uint16_t y, uint8_t mx, uint8_t my, int8_t qx, int8_t qy)
{
    put_at(b, apart(x, mx, PX_SCR), apart(y, my, PY_SCR), qx, qy);
}

/* On the screen: a byte, that's off its left or top from 206 on */
static void place_scr(body_t *b, uint8_t x, uint8_t y)
{
    put_at(b, (int16_t)(x > 205 ? (int16_t)x - 256 : x) + 2 - PX_SCR - 8, (int16_t)(y > 205 ? (int16_t)y - 256 : y) + 2 - PY_SCR - 8, 0, 0);
}

static int8_t left_over(uint8_t v, uint8_t acc)
{
    return v >= 128 ? -(int8_t)acc : (int8_t)acc;
}

/* A shot that's gone, and still on the screen: it hit something */
static void splash(const body_t *b, uint8_t x, uint8_t y, uint8_t pal)
{
    if (x <= 165 && y <= 195)
        spray(b, 2, pal);
}

void space_show(void)
{
    /* The fighters move by up to 3 units, in one frame of 1, 2 or 4: between those we go on at that speed. In quarters of a move */
    static const int8_t late_by[4][4] = {{0, 0, 0, 0}, {0, 2, 0, 2}, {0, -2, 0, 2}, {-1, 0, 1, 2}};
    static const uint8_t slow[4] = {0, 1, 1, 2};
    ship.vx = ((int16_t)R.vx_p - R.vx_m) * 2;
    ship.vy = ((int16_t)R.vy_p - R.vy_m) * 5 >> 2;
    rest_x = ((int16_t)R.rx - R.acc_mx) * 2;
    rest_y = ((int16_t)R.ry - R.acc_my) * 5 >> 2;
    heading = R.angle * 2;

    int8_t k = late_by[R.enemy_move_mask][R.frame & 3];
    uint8_t by = slow[R.enemy_move_mask];
    for (uint8_t i = 0; i < FIGHTERS; i++) {
        body_t *b = &fighter[i];
        bool was = fighter_on[i];
        fighter_on[i] = R.elife[i] == 1;
        if (!R.elife[i])
            continue;
        if (fighter_on[i]) {
            int8_t vx = U8(R.evx[i]), vy = U8(R.evy[i]);
            place_at(b, R.ex[i], R.ey[i], 4, 4, vx * k, vy * k);
            b->vx = vx * 128 >> by;
            b->vy = vy * 80 >> by;
        } else if (was) {
            boom_at(b->x, b->y, PAL_FIRE, false);
            spray(b, 5, PAL_FIRE);
            sfx_at(SFX_BOOM, SFX_PRI_LOW, pan_of(b));
        }
    }
    for (uint8_t i = 0; i < CHASERS; i++) {
        body_t *b = &chaser[i];
        bool was = chaser_on[i];
        chaser_on[i] = R.bflife[i] == 1;
        if (chaser_on[i]) {
            place_at(b, R.bfx[i], R.bfy[i], 4, 4, (int8_t)(R.bfx_acc[i] >> 6), (int8_t)(R.bfy_acc[i] >> 6));
            b->vx = 96;
            b->vy = (uint8_t)(R.frame + (i ? 128 : 0)) & 128 ? -40 : 40;
        } else if (was && R.bflife[i]) {
            boom_at(b->x, b->y, PAL_FIRE, false);
            spray(b, 5, PAL_FIRE);
            sfx_at(SFX_BLOW, SFX_PRI_LOW, pan_of(b));
        }
    }
    bool was_on = rock_on;
    rock_on = R.alife;
    if (rock_on) {
        place_at(&rock, R.ax, R.ay, 8, 8, /* the middle of what it hits */ left_over(R.avx, R.ast_acc_x), left_over(R.avy, R.ast_acc_y));
        rock.vx = U8(R.avx) * 32;
        rock.vy = U8(R.avy) * 20;
        if (!was_on && sector == 5)
            sfx_at(SFX_LOB, SFX_PRI_HIT, pan_of(&rock));
    }
    was_on = orb_on;
    orb_on = R.energy_on;
    if (orb_on) {
        place_at(&orb, R.energy_x, R.energy_y, 2, 2, 0, 0);
    } else if (was_on && R.energy_timer) {
        spray(&orb, 6, PAL_BOLT);
        sfx_play(SFX_ORB, SFX_PRI_HIT);
    }
    was_on = boss_on;
    boss_on = R.boss_state && R.boss_state < 5;
    if (boss_on) {
        static bool up;
        if (R.bvy)
            up = R.bvy >= 128;
        place_at(&boss, R.boss_x, R.boss_y, rules_boss_bx(), rules_boss_by(), left_over(R.bvx, R.boss_acc_x), up ? -(int8_t)R.boss_acc_y : (int8_t)R.boss_acc_y);
        boss_way(apart(R.boss_x, rules_boss_bx(), PX_SCR), apart(R.boss_y, rules_boss_by(), PY_SCR));
        boss.vx = U8(R.bvx) * 32;
        boss.vy = U8(R.bvy) * 20;
    }
    if (!boss_on)
        way_x = way_y = 0;
    boss_show();

    for (uint8_t i = 0; i < ESHOTS; i++) {
        bool last = i == ESHOTS - 1;
        uint8_t t = last ? R.bf_bul_life : R.eblife[i], x = last ? R.bf_bul_x : R.ebul_x[i], y = last ? R.bf_bul_y : R.ebul_y[i];
        eshot_on[i] = t;
        if (t) {
            place_scr(&eshot[i], x, y);
            if (t > eblife[i])
                sfx_at(SFX_ZAP, SFX_PRI_LOW, pan_of(&eshot[i]));
        } else if (eblife[i] > 1) {
            splash(&eshot[i], x, y, PAL_ICE);
        }
        eblife[i] = t;
    }
    rest_x = rest_y = 0;        /* ours aren't moved with the universe */
    for (uint8_t i = 0; i < SHOTS; i++) {
        uint8_t t = R.blife[i];
        shot_on[i] = t;
        if (t) {
            place_scr(&shot[i], R.bul_x[i], R.bul_y[i]);
            shot[i].vx = U8(R.bul_vx[i]) * 128;
            shot[i].vy = U8(R.bul_vy[i]) * 80;
            if (t > blife[i]) {
                shot_h[i] = heading;
                sfx_play(SFX_LASER, SFX_PRI_LOW);
            }
        } else if (blife[i] > 1) {
            splash(&shot[i], R.bul_x[i], R.bul_y[i], PAL_FIRE);
        }
        blife[i] = t;
    }
}

/* ---------------------------------------------------------------- what the rules ask of us */

void rules_score(uint16_t tens)
{
    if (score < 65000 && !demo)
        score += tens;
}

bool rules_harm(uint8_t by)
{
    if (debug_safe)
        return false;
    if (bubble < 6)             /* the asteroid does it in every frame */
        sfx_play(by >= 10 ? SFX_CLANG : SFX_HURT, SFX_PRI_HIT);
    bubble = 12;
    shake = by >= 10 ? 14 : 5;
    return true;
}

/* ---------------------------------------------------------------- a step */

/* From one engine, then the other */
static void flame(void)
{
    int8_t s = SIN(heading), c = COS(heading);
    int8_t aside = frame & 1 ? 2 : -2, wide = (int8_t)(rnd() & 31) - 16;
    body_t jet = {ship.x - (uint16_t)(s * 9) + (uint16_t)(c * aside), ship.y + (uint16_t)(c * 9) + (uint16_t)(s * aside), 0, 0};
    spark_at(&jet, ship.vx - s * 2 + wide, ship.vy + c * 2 - wide, 13, PAL_ICE);
}

void space_clear(void)
{
    memset(blife, 0, sizeof(blife));
    memset(eblife, 0, sizeof(eblife));
    memset(shot_on, 0, sizeof(shot_on));
    memset(eshot_on, 0, sizeof(eshot_on));
    memset(fighter_on, 0, sizeof(fighter_on));
    memset(chaser_on, 0, sizeof(chaser_on));
    memset(spark_t, 0, sizeof(spark_t));
    memset(boom, 0, sizeof(boom));
    rock_on = orb_on = boss_on = burning = false;
    bubble = shake = boss_dying = boss_flash = 0;
}

void space_move(void)
{
    for (uint8_t i = 0; i < SPARKS; i++)
        if (spark_t[i]) {
            spark_t[i]--;
            fly(&spark[i]);
        }
    for (uint8_t i = 0; i < BOOMS; i++)
        if (boom[i].t && ++boom[i].t > (boom[i].big ? 32 : 16))
            boom[i].t = 0;
    if (bubble)
        bubble--;
    if (shake)
        shake--;
}

/* With nobody at the controls */
void ship_drift(void)
{
    fly(&ship);
    ship.vx -= ship.vx >> 5;
    ship.vy -= ship.vy >> 5;
}

void play_step(void)
{
    if (boss_dying) {
        burning = false;
        ship_drift();
        boss_dying_step();
        space_move();
        return;
    }
    burning = held(IN_THRUST | IN_UP);
    joy = (held(IN_LEFT) ? JOY_LEFT : 0) | (held(IN_RIGHT) ? JOY_RIGHT : 0) | (burning ? JOY_UP : 0) | (held(IN_FIRE) ? JOY_FIRE : 0);
    uint8_t was = R.angle, end = rules_step(joy);
    fly(&ship);
    space_show();
    if (R.angle != was)
        turned = (R.angle - was) & 8 ? 1 : -1;
    if (R.rot_timer < 3)
        turned = 0;
    heading = (heading + turned) & 31; /* half way there, for the eye */
    if (burning)
        flame();
    space_move();
    if (end == RULES_CLEAR) {
        boss_dies();
        return;
    }
    if (end == RULES_LOST) {
        ship_lost();
        return;
    }
    if (alarm_t)
        alarm_t--;
    if (R.player_shield < 20 && !alarm_t) {
        sfx_play(SFX_ALARM, SFX_PRI_LOW);
        alarm_t = 90;
    }
}

/* ---------------------------------------------------------------- the demo's pilot */

uint8_t bot(void)
{
    const body_t *to = 0;
    uint16_t best = 0xFFFF;
    for (uint8_t i = 0; i < FIGHTERS + CHASERS + 1; i++) {
        const body_t *b = i < FIGHTERS ? &fighter[i] : i < FIGHTERS + CHASERS ? &chaser[i - FIGHTERS] : &boss;
        if (!(i < FIGHTERS ? fighter_on[i] : i < FIGHTERS + CHASERS ? chaser_on[i - FIGHTERS] : boss_on))
            continue;
        uint16_t d = (size((int16_t)(b->x - ship.x)) >> 1) + (size((int16_t)(b->y - ship.y)) >> 1);
        if (b == &boss)
            d = d > 2000 ? d - 2000 : 0;
        if (d < best) {
            best = d;
            to = b;
        }
    }
    if (rock_on && near(&rock, &ship, 90, 90)) { /* out of its way */
        uint8_t away = (dir32((int16_t)(rock.x - ship.x), (int16_t)(rock.y - ship.y)) + 10 - R.angle * 2) & 31;
        return (away < 2 || away > 30 ? 0 : away < 16 ? IN_RIGHT : IN_LEFT) | IN_THRUST | IN_FIRE;
    }
    if (!to)
        return frame & 64 ? IN_THRUST : 0;
    /* where it'll be when a shot gets there: in so many 1/8 seconds */
    uint8_t t = best > 12000 ? 6 : (uint8_t)(best >> 11) + 1;
    int16_t dx = (int16_t)(to->x - ship.x) + (to->vx - ship.vx) * t * 4, dy = (int16_t)(to->y - ship.y) + (to->vy - ship.vy) * t * 4;
    uint8_t turn = (dir32(dx, dy) - R.angle * 2) & 31, what = 0;
    if (turn > 1 && turn < 31)
        what = turn < 16 ? IN_RIGHT : IN_LEFT;
    bool ahead = turn < 2 || turn > 30;
    if (ahead && near(to, &ship, 190, 160))
        what |= IN_FIRE;
    if ((turn < 4 || turn > 28) && !near(to, &ship, 110, 90))
        what |= IN_THRUST;
    return what;
}
