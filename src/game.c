/*
 * Flying and fighting. The numbers in here are the Atari game's, whose space was 512 x 512 units, two pixels wide and one high;
 * ours are in square pixels, between its two. Its frame counter timed much of it, and so does ours.
 */
#include <string.h>
#include "game.h"
#include "input.h"
#include "sfx.h"

body_t ship, shot[SHOTS], eshot[ESHOTS], fighter[FIGHTERS], chaser[CHASERS], rock, orb, spark[SPARKS];
uint8_t heading;
bool ship_there, burning;
uint8_t shot_t[SHOTS], shot_h[SHOTS], eshot_t[ESHOTS], orb_t;
uint8_t fighter_on[FIGHTERS], chaser_on[CHASERS], rock_on;
uint8_t spark_t[SPARKS], spark_pal[SPARKS];
boom_t boom[BOOMS];
uint8_t bubble, shake;
uint8_t sector, shield, lives, left, easy, won;
uint16_t score;
bool demo;

static uint8_t gun_wait, fighter_wait, chaser_wait, safe, turn_wait, chasers_shot, chaser_t;
static uint8_t alarm_t;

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

bool near(const body_t *a, const body_t *b, uint8_t rx, uint8_t ry)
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

/* ---------------------------------------------------------------- points and harm */

void award(uint16_t tens)
{
    if (score < 65000 && !demo)
        score += tens;
}

void hurt(uint8_t by)
{
    if (!ship_there || debug_safe)
        return;
    bubble = 12;
    shake = by >= 10 ? 14 : 5;
    sfx_play(by >= 10 ? SFX_CLANG : SFX_HURT, SFX_PRI_HIT);
    if (shield > by) {
        shield -= by;
        return;
    }
    shield = 0;
    ship_lost();
}

/* Off something solid */
void bounce(const body_t *from)
{
    uint8_t a = dir32((int16_t)(ship.x - from->x), (int16_t)(ship.y - from->y));
    ship.vx = SIN(a) * 3;
    ship.vy = -COS(a) * 3;
    safe = 24;
}

static void kill(const body_t *b, uint8_t sound)
{
    boom_at(b->x, b->y, PAL_FIRE, false);
    spray(b, 5, PAL_FIRE);
    sfx_play(sound, SFX_PRI_LOW);
    if (left > 0 && !boss_on && sector < 5)
        left--;
}

static void kill_fighter(uint8_t i, uint16_t tens)
{
    fighter_on[i] = 0;
    award(tens);
    kill(&fighter[i], SFX_BOOM);
}

static void kill_chaser(uint8_t i, uint16_t tens)
{
    chaser_on[i] = 0;
    award(tens);
    kill(&chaser[i], SFX_BLOW);
    if ((++chasers_shot & 3) == 0 && !orb_t) { /* every fourth leaves some of its energy */
        orb = chaser[i];
        orb.vx = orb.vy = 0;
        orb_t = 240;
    }
}

/* ---------------------------------------------------------------- the ship */

static void steer(void)
{
    static const uint8_t reload[SECTORS] = {25, 15, 15, 15, 8, 8};
    if (turn_wait)
        turn_wait--;
    if (held(IN_LEFT | IN_RIGHT)) {
        if (!turn_wait) {
            if (held(IN_LEFT))
                heading = (heading - 1) & 31;
            if (held(IN_RIGHT))
                heading = (heading + 1) & 31;
            turn_wait = 2;
        }
    } else {
        turn_wait = 0;
    }
    int8_t s = SIN(heading), c = COS(heading);
    burning = held(IN_THRUST | IN_UP);
    if (frame & 1) {
        if (burning) {
            ship.vx += (s * 7 + 16) >> 5;   /* 14 at most */
            ship.vy -= (c * 7 + 16) >> 5;
        }
        /* it wears off, by a part and a little more */
        ship.vx -= (ship.vx >> 6) + (ship.vx > 1 ? 2 : ship.vx < -1 ? -1 : ship.vx);
        ship.vy -= (ship.vy >> 6) + (ship.vy > 1 ? 2 : ship.vy < -1 ? -1 : ship.vy);
        uint16_t ax = size(ship.vx), ay = size(ship.vy), v = ax > ay ? ax + (ay >> 1) - (ay >> 3) : ay + (ax >> 1) - (ax >> 3);
        if (v > (sector < 2 ? 184 : 280)) {
            ship.vx -= ship.vx >> 4;
            ship.vy -= ship.vy >> 4;
        }
    }
    if (burning) {              /* from one engine, then the other */
        int8_t aside = frame & 1 ? 3 : -3, wide = (int8_t)(rnd() & 31) - 16;
        body_t jet = {ship.x - (uint16_t)(s * 12) + (uint16_t)(c * aside), ship.y + (uint16_t)(c * 12) + (uint16_t)(s * aside), 0, 0};
        spark_at(&jet, ship.vx - s * 2 + wide, ship.vy + c * 2 - wide, 13, PAL_ICE);
    }
    fly(&ship);

    if (gun_wait)
        gun_wait--;
    if (held(IN_FIRE) && !gun_wait) {
        for (uint8_t i = 0; i < SHOTS; i++)
            if (!shot_t[i]) {
                shot[i].x = ship.x + (uint16_t)(s * 14);
                shot[i].y = ship.y - (uint16_t)(c * 14);
                shot[i].vx = ship.vx + s * 7;
                shot[i].vy = ship.vy - c * 7;
                shot_h[i] = heading;
                shot_t[i] = 30;
                gun_wait = reload[sector];
                sfx_play(SFX_LASER, SFX_PRI_LOW);
                break;
            }
    }
}

/* ---------------------------------------------------------------- theirs */

/* One of eight ways; straight on, if we're much more one way than the other */
static void aim(body_t *b, const body_t *from, uint16_t speed)
{
    int16_t dx = (int16_t)(ship.x - from->x), dy = (int16_t)(ship.y - from->y);
    uint16_t ax = size(dx), ay = size(dy);
    int16_t v = (int16_t)speed;
    if (ax >> 1 >= ay) {
        ay = 0;
    } else if (ay >> 1 >= ax) {
        ax = 0;
    } else {
        v -= v >> 2;
    }
    b->x = from->x;
    b->y = from->y;
    b->vx = ax == 0u ? 0 : dx < 0 ? -v : v;
    b->vy = ay == 0u ? 0 : dy < 0 ? -v : v;
}

void fire_at_ship(const body_t *from)
{
    for (uint8_t i = 0; i < ESHOTS - 1; i++)
        if (!eshot_t[i]) {
            aim(&eshot[i], from, PX(4));
            eshot_t[i] = 110;
            sfx_at(SFX_ZAP, SFX_PRI_LOW, pan_of(from));
            return;
        }
}

void launch(const body_t *from)
{
    for (uint8_t i = 0; i < FIGHTERS; i++)
        if (!fighter_on[i]) {
            fighter[i] = *from;
            fighter[i].vx = fighter[i].vy = 0;
            fighter_on[i] = 1;
            return;
        }
}

/* Each has a corner about us that it makes for, and the corners change hands */
static void fighters(void)
{
    static const uint8_t top[SECTORS] = {134, 134, 134, 255, 255, 255};
    static const uint8_t reload[SECTORS] = {60, 45, 30, 25, 20, 20};
    static const uint8_t gray[4] = {0, 1, 3, 2};
    if (fighter_wait)
        fighter_wait--;
    uint8_t most = top[sector];
    if (easy)
        most = sector ? 134 : 67;
    int16_t push = (int16_t)(most >> 4);
    static uint8_t rounds;
    if (!frame)
        rounds += 2;            /* frame / 128, but for its low bit */
    bool come = !boss_on && left > 0 && (frame & 127) <= 5;
    for (uint8_t i = 0; i < FIGHTERS; i++) {
        body_t *b = &fighter[i];
        if (!fighter_on[i]) {
            if (come && i < left) {
                b->x = ship.x + (uint16_t)(rnd() & 1 ? PX(184) : PX(-184));
                b->y = ship.y + (uint16_t)PX((int16_t)(rnd() % 171) - 85);
                b->vx = b->vy = 0;
                fighter_on[i] = 1;
            }
            continue;
        }
        uint8_t k = gray[(uint8_t)(rounds + (frame >> 7) + i) & 3];
        int16_t dx = (int16_t)(ship.x + (uint16_t)(k & 1 ? PX(60) : PX(-60)) - b->x), dy = (int16_t)(ship.y + (uint16_t)(k & 2 ? PX(55) : PX(-55)) - b->y);
        b->vx += dx < 0 ? -push : push;
        b->vy += dy < 0 ? -push : push;
        if (b->vx > most)
            b->vx = most;
        if (b->vx < -(int16_t)most)
            b->vx = -(int16_t)most;
        if (b->vy > most)
            b->vy = most;
        if (b->vy < -(int16_t)most)
            b->vy = -(int16_t)most;
        fly(b);
        if (!fighter_wait && ((frame + i) & 15) == 0 && in_view(b)) {
            fire_at_ship(b);
            fighter_wait = reload[sector] + (easy ? 10 : 0);
        }
        if (near(b, &ship, 20, 16)) {
            kill_fighter(i, 10);
            hurt(2);
        }
    }
}

/* Interceptors cross from left to right, weaving */
static void chasers(void)
{
    if (chaser_wait)
        chaser_wait--;
    chaser_t++;
    for (uint8_t i = 0; i < CHASERS; i++) {
        body_t *b = &chaser[i];
        if (!chaser_on[i]) {
            if (left > 0 && !boss_on && sector < 5 && rnd() < 25) {
                b->x = ship.x - (uint16_t)PX(256);
                b->y = ship.y + (uint16_t)PX((int16_t)(rnd() % 152) - 70);
                b->vx = 96;
                chaser_on[i] = 1;
            }
            continue;
        }
        b->vy = (uint8_t)(chaser_t + (i ? 128 : 0)) & 128 ? -32 : 32;
        fly(b);
        if ((int16_t)(b->x - ship.x) > PX(256)) {
            chaser_on[i] = 0;
            continue;
        }
        if (!chaser_wait && !eshot_t[ESHOTS - 1] && in_view(b)) {
            body_t *s = &eshot[ESHOTS - 1]; /* always aslant */
            s->x = b->x;
            s->y = b->y;
            s->vx = (int16_t)(ship.x - b->x) < 0 ? PX(-3) : PX(3);
            s->vy = (int16_t)(ship.y - b->y) < 0 ? PX(-3) : PX(3);
            eshot_t[ESHOTS - 1] = 60;
            chaser_wait = 30;
            sfx_at(SFX_ZAP, SFX_PRI_LOW, pan_of(b));
        }
        if (near(b, &ship, 20, 16)) {
            kill_chaser(i, 10);
            hurt(2);
        }
    }
}

/* It can't be broken, and it's nobody's friend */
static void asteroid(void)
{
    if (!rock_on) {
        if (sector < 5 && (frame & 127) <= 5) {
            uint8_t a = rnd();
            int16_t s = SIN(a), c = COS(a);
            int16_t k = frame & 16 ? 3 : 2; /* half as fast again, half of the time */
            rock.vx = (s * k) >> 1;
            rock.vy = -((c * k) >> 1);
            if (sector >= 2) {
                rock.vx *= 2;
                rock.vy *= 2;
            }
            int8_t aside = (int8_t)rnd() >> 1; /* from behind where it goes, and up to a screen's width aside */
            rock.x = ship.x - (uint16_t)PX(s * 3) - (uint16_t)PX(((int16_t)c * aside) >> 6);
            rock.y = ship.y + (uint16_t)PX(c * 3) - (uint16_t)PX(((int16_t)s * aside) >> 6);
            rock_on = 1;
        }
        return;
    }
    fly(&rock);
    if (rock_on > 1 && !in_view(&rock) && !--rock_on)
        return;
    if (!near(&rock, &ship, 255, 250)) {
        rock_on = 0;
        return;
    }
    if (!safe && near(&rock, &ship, 25, 25)) {
        bounce(&rock);
        rock.vx = -ship.vx;
        rock.vy = -ship.vy;
        hurt(10);
    }
    for (uint8_t i = 0; i < FIGHTERS; i++)
        if (fighter_on[i] && near(&rock, &fighter[i], 22, 20))
            kill_fighter(i, 5);
    for (uint8_t i = 0; i < CHASERS; i++)
        if (chaser_on[i] && near(&rock, &chaser[i], 22, 20))
            kill_chaser(i, 5);
    if (sector < 5 && boss_hit(&rock, 10))
        boss_teleport();
}

/* ---------------------------------------------------------------- shots */

static void shots(void)
{
    uint8_t more = easy ? 2 : 0;
    for (uint8_t i = 0; i < SHOTS; i++) {
        body_t *b = &shot[i];
        if (!shot_t[i])
            continue;
        shot_t[i]--;
        fly(b);
        if (rock_on && near(b, &rock, 18, 18)) {
            shot_t[i] = 0;
            spray(b, 2, PAL_FIRE);
            sfx_at(SFX_TICK, SFX_PRI_LOW, pan_of(b));
            continue;
        }
        for (uint8_t k = 0; k < FIGHTERS && shot_t[i]; k++)
            if (fighter_on[k] && near(b, &fighter[k], 16 + more, 13 + more)) {
                shot_t[i] = 0;
                kill_fighter(k, 10);
            }
        for (uint8_t k = 0; k < CHASERS && shot_t[i]; k++)
            if (chaser_on[k] && near(b, &chaser[k], 18 + more, 15 + more)) {
                shot_t[i] = 0;
                kill_chaser(k, 25);
            }
        if (shot_t[i] && boss_hit(b, 4)) {
            shot_t[i] = 0;
            spray(b, 3, PAL_FIRE);
            boss_damage();
        }
    }
    for (uint8_t i = 0; i < ESHOTS; i++) {
        body_t *b = &eshot[i];
        if (!eshot_t[i])
            continue;
        eshot_t[i]--;
        fly(b);
        if (rock_on && near(b, &rock, 18, 18)) {
            eshot_t[i] = 0;
            spray(b, 1, PAL_FIRE);
        } else if (ship_there && near(b, &ship, 11, 11)) {
            eshot_t[i] = 0;
            spray(b, 3, PAL_ICE);
            hurt(1);
        }
    }
}

void space_clear(void)
{
    memset(shot_t, 0, sizeof(shot_t));
    memset(eshot_t, 0, sizeof(eshot_t));
    memset(fighter_on, 0, sizeof(fighter_on));
    memset(chaser_on, 0, sizeof(chaser_on));
    memset(spark_t, 0, sizeof(spark_t));
    memset(boom, 0, sizeof(boom));
    rock_on = orb_t = bubble = shake = safe = gun_wait = 0;
    ship.vx = ship.vy = 0;
    burning = false;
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
    if (!ship_there || state == ST_CLEAR) { /* they fly on without us */
        for (uint8_t i = 0; i < FIGHTERS; i++) {
            fighter[i].vx += fighter[i].vx < 0 ? -2 : 2;
            fly(&fighter[i]);
            if (!in_view(&fighter[i]))
                fighter_on[i] = 0;
        }
        for (uint8_t i = 0; i < CHASERS; i++) {
            fly(&chaser[i]);
            if (!in_view(&chaser[i]))
                chaser_on[i] = 0;
        }
        for (uint8_t i = 0; i < ESHOTS; i++)
            if (eshot_t[i]) {
                eshot_t[i]--;
                fly(&eshot[i]);
            }
        fly(&rock);
        if (!in_view(&rock))
            rock_on = 0;
    }
    if (bubble)
        bubble--;
    if (shake)
        shake--;
}

void play_step(void)
{
    if (safe)
        safe--;
    steer();
    fighters();
    if (ship_there)
        chasers();
    if (ship_there)
        asteroid();
    if (orb_t) {
        orb_t--;
        if (near(&orb, &ship, 20, 20)) {
            orb_t = 0;
            shield = shield > 90 ? 100 : shield + 10;
            spray(&orb, 6, PAL_BOLT);
            sfx_play(SFX_ORB, SFX_PRI_HIT);
        }
    }
    if (ship_there)
        shots();
    boss_step();
    if (ship_there && !safe && !boss_dying && boss_hit(&ship, 6)) {
        bounce(&boss);
        hurt(20);
    }
    if (alarm_t)
        alarm_t--;
    if (ship_there && shield < 20 && !alarm_t) {
        sfx_play(SFX_ALARM, SFX_PRI_LOW);
        alarm_t = 90;
    }
    space_move();
    if (left == 0 && !boss_on && ship_there && state == ST_PLAY)
        boss_enter();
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
    if (rock_on && near(&rock, &ship, 80, 80)) { /* out of its way */
        uint8_t away = (dir32((int16_t)(rock.x - ship.x), (int16_t)(rock.y - ship.y)) + 10 - heading) & 31;
        return (away == 0 ? 0 : away < 16 ? IN_RIGHT : IN_LEFT) | IN_THRUST | IN_FIRE;
    }
    if (!to)
        return frame & 64 ? IN_THRUST : 0;
    /* where it'll be when a shot gets there: in so many 1/8 seconds */
    uint8_t t = best > 12000 ? 6 : (uint8_t)(best >> 11) + 1;
    int16_t dx = (int16_t)(to->x - ship.x) + (to->vx - ship.vx) * t * 4, dy = (int16_t)(to->y - ship.y) + (to->vy - ship.vy) * t * 4;
    uint8_t turn = (dir32(dx, dy) - heading) & 31, what = 0;
    if (turn)
        what = turn < 16 ? IN_RIGHT : IN_LEFT;
    bool ahead = turn < 2 || turn > 30;
    if (ahead && near(to, &ship, 190, 160))
        what |= IN_FIRE;
    if ((turn < 4 || turn > 28) && !near(to, &ship, 110, 90))
        what |= IN_THRUST;
    return what;
}
