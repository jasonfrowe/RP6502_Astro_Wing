/*
 * The screen. In space, plane 0 has a nebula and plane 1 the stars, both tiles that scroll, and over the stars all the sprites,
 * in two lists that take turns. Plane 2 has the text, the big letters and the icons. A painting has planes 0 and 1 to itself: it's
 * 120 pictures, two lines high, each with 16 colours of its own.
 */
#define ASSET_TABLES
#include <fcntl.h>
#include <rp6502.h>
#include <unistd.h>
#include "game.h"
#include "xram.h"

const char *const sector_names[SECTORS] = {sector_name[0], sector_name[1], sector_name[2], sector_name[3], sector_name[4], sector_name[5]};
bool painted;
uint8_t circling;

static bool art_there;          /* a painting covers it */
static uint8_t list, count;     /* the one being drawn, and how many are in it */
static uint8_t opening;         /* pairs of a painting's rows shown */
static int32_t neb_x, neb_y, planet_x, planet_y; /* 1/512 pixel */

#define NEB_WRAP_X ((int32_t)NEB_W * 512)
#define NEB_WRAP_Y ((int32_t)NEB_H * 512)
#define SKY_W 640L              /* the planet comes round after this much */
#define SKY_H 448L

/* ---------------------------------------------------------------- loading */

static void load(int fd, uint16_t to, uint16_t n)
{
    while (n > 0u) {
        uint16_t k = n > 2048 ? 2048 : n;
        int got = read_xram(to, k, fd);
        if (got <= 0)
            return;
        to += (uint16_t)got;
        n -= (uint16_t)got;
        breathe();
    }
}

static void load_file(const char *name, uint16_t to, uint16_t n)
{
    int fd = open(name, O_RDONLY);
    if (fd >= 0) {
        load(fd, to, n);
        close(fd);
    }
}

/* ---------------------------------------------------------------- the planes */

static void text_program(void)
{
    for (uint8_t l = 0; l < 8; l++) {
        uint16_t line = XRAM_FONT + (uint16_t)l * sizeof(font_line_t);
        mode1_config_t t = {false, false, 0, 0, TXT_COLS, TXT_ROWS, XRAM_TXT, line + offsetof(font_line_t, pal), XRAM_FONT};
        xram0_write(line + offsetof(font_line_t, config), &t, sizeof(t));
    }
    for (uint8_t v = 0; v < 240; v++) {
        uint16_t line = XRAM_FONT + (uint16_t)(v & 7) * sizeof(font_line_t);
        xreg_vga_mode1(MODE1_4BPP | MODE1_8X8, line + offsetof(font_line_t, config), 2, v, v + 1);
    }
    xreg_vga_mode5(MODE5_CUSTOM, XRAM_TOP_SPR, TOP_SPR, 2, 0, 240);
}

static void off(void)
{
    xreg_vga_canvas(CANVAS_320X240); /* turns every plane off */
}

void gfx_init(void)
{
    off();
    load_file("ROM:art.bin", XRAM_ART, ART_BYTES);
    art_there = true;
    xram0_set(XRAM_TXT, 0, TXT_ROWS * TXT_COLS * 2);
    xram0_set(XRAM_TOP_SPR, 0, sizeof(mode5_csprite_t) * TOP_SPR);
    gfx_banner_at(1000, 0);
    gfx_icons(0, 0, false);
}

static void scroll(void)
{
    xram0_poke16(XRAM_NEBULA_CONFIG + offsetof(mode2_config_t, x_pos_px), (uint16_t)-(int16_t)(neb_x >> 9));
    xram0_poke16(XRAM_NEBULA_CONFIG + offsetof(mode2_config_t, y_pos_px), (uint16_t)-(int16_t)(neb_y >> 9));
    xram0_poke16(XRAM_STARS_CONFIG + offsetof(mode2_config_t, x_pos_px), (uint16_t)-(int16_t)(ship.x >> 7 & 255)); /* half as fast as we go */
    xram0_poke16(XRAM_STARS_CONFIG + offsetof(mode2_config_t, y_pos_px), (uint16_t)-(int16_t)(ship.y >> 7 & 255));
}

void gfx_sector(void)
{
    off();
    painted = false;
    circling = 0;
    if (!art_there) {
        load_file("ROM:art.bin", XRAM_ART, ART_BYTES);
        art_there = true;
    }
    static char name[] = "ROM:sector1.bin";
    name[10] = (char)('1' + sector);
    int fd = open(name, O_RDONLY);
    if (fd >= 0) {
        load(fd, XRAM_NEBULA, sizeof(((sector_t *)0)->map) + sizeof(((sector_t *)0)->tiles));
        load(fd, XRAM_PAL + PAL_NEBULA * sizeof(palette_t), 3 * sizeof(palette_t));
        load(fd, XRAM_PLANET, PLANET * PLANET / 2 + BOSS_BYTES);
        close(fd);
    }
    neb_x = neb_y = 0;
    planet_x = 48L * 512;
    planet_y = 24L * 512;
    mode2_config_t n = {true, true, 0, 0, NEB_W / 8, NEB_H / 8, XRAM_NEBULA, XRAM_PAL + PAL_NEBULA * sizeof(palette_t), XRAM_TILES};
    xram0_write(XRAM_NEBULA_CONFIG, &n, sizeof(n));
    mode2_config_t s = {true, true, 0, 0, 32, 32, XRAM_STARS + 512, XRAM_BANNER_PAL + sizeof(uint16_t[BANNER_H / 4][4]), XRAM_STARS};
    s.xram_palette_ptr = XRAM_FONT + 128 + sizeof(palette_t) + sizeof(mode1_config_t); /* room in the font's first page */
#define RGB(r, g, b) (uint16_t)((r) | (g) << 6 | (b) << 11 | 0x20)
    static const uint16_t pal[4] = {0, RGB(9, 10, 16), RGB(17, 19, 25), RGB(31, 31, 31)};
    xram0_write(s.xram_palette_ptr, pal, sizeof(pal));
    xram0_write(XRAM_STARS_CONFIG, &s, sizeof(s));
    scroll();
    xreg_vga_mode2(MODE2_4BPP | MODE2_8X8, XRAM_NEBULA_CONFIG, 0, 0, 240);
    xreg_vga_mode2(MODE2_2BPP | MODE2_8X8, XRAM_STARS_CONFIG, 1, 0, 240);
    count = 0;
    text_program();
}

void gfx_painting(uint8_t which)
{
    static const char *const files[] = {"ROM:pic_hero.bin", "ROM:pic_flagship.bin", "ROM:pic_action.bin"};
    off();
    painted = true;
    art_there = false;
    circling = 0;
    load_file(files[which], XRAM_PAINTING + offsetof(painting_t, pal), sizeof(painting_t) - offsetof(painting_t, pal));
    mode3_config_t c = {false, false, 0, 0, 320, 2, XRAM_PAINTING + offsetof(painting_t, px), XRAM_PAINTING + offsetof(painting_t, pal)};
    uint16_t at = XRAM_PAINTING;
    for (uint8_t i = 0; i < PAINT_ROWS; i++) {
        xram0_write(at, &c, sizeof(c));
        at += sizeof(c);
        c.y_pos_px += 2;
        c.xram_data_ptr += 320;
        c.xram_palette_ptr += sizeof(palette_t);
    }
    opening = 0;
    count = 0;
    text_program();
}

static void open_row(uint8_t i)
{
    xreg_vga_mode3(MODE3_4BPP, XRAM_PAINTING + (uint16_t)i * sizeof(mode3_config_t), 0, i * 2, i * 2 + 2);
}

/* ---------------------------------------------------------------- the sprites */

#define FLIP_X 0x10
#define FLIP_Y 0x20
#define DOUBLE 0xC0

/* Straight to XRAM: nothing else may use RW0 while a list is written */
static NOINLINE void put(int16_t x, int16_t y, uint16_t img, uint8_t pal, uint8_t size, uint8_t attr)
{
    if (count >= SPRITES)
        return;
    count++;
    uint16_t p = XRAM_PAL + (uint16_t)pal * sizeof(palette_t);
    RIA.rw0 = (uint8_t)x;
    RIA.rw0 = (uint8_t)(x >> 8);
    RIA.rw0 = (uint8_t)y;
    RIA.rw0 = (uint8_t)(y >> 8);
    RIA.rw0 = (uint8_t)img;
    RIA.rw0 = (uint8_t)(img >> 8);
    RIA.rw0 = (uint8_t)p;
    RIA.rw0 = (uint8_t)(p >> 8);
    RIA.rw0 = size;
    RIA.rw0 = attr;
}

static int16_t sx, sy;          /* where place() found it */
static int8_t jolt_x, jolt_y;

/* On the screen, or up to 64 pixels off it? */
static NOINLINE bool place(uint16_t x, uint16_t y)
{
    int16_t dx = (int16_t)(x - ship.x), dy = (int16_t)(y - ship.y);
    if (dx > PX(224) || dx < PX(-224) || dy > PX(184) || dy < PX(-184))
        return false;
    sx = 160 + jolt_x + (dx >> 6);
    sy = 120 + jolt_y + (dy >> 6);
    return true;
}

#define SPR(img, pal, w, h, attr) put(sx - (w) / 2, sy - (h) / 2, XRAM_ART + (img), pal, MODE5_SIZE(w, h), attr)

static void draw_planet(void)
{
    int16_t x = (int16_t)(planet_x >> 9), y = (int16_t)(planet_y >> 9);
    uint16_t img = XRAM_PLANET;
    for (uint8_t i = 0; i < 4; i++) {
        int16_t px = i & 1 ? x + 64 : x, py = i & 2 ? y + 64 : y;
        if (px < 320 && py < 240)
            put(px, py, img, PAL_PLANET, MODE5_SIZE(64, 64), MODE5_4BPP);
        img += 2048;
    }
}

/* Specks that go by as fast as we fly; and in the Asteroid Belt, rocks farther off */
#define DUST 16
static void draw_dust(void)
{
    static const uint16_t at_x[DUST] = {20, 61, 97, 130, 171, 208, 244, 283, 317, 352, 380, 411, 437, 466, 489, 508};
    static const uint8_t at_y[DUST] = {31, 200, 118, 236, 60, 160, 8, 96, 220, 140, 44, 180, 84, 250, 20, 126};
    uint16_t x0 = ship.x >> 6;
    uint8_t y0 = (uint8_t)(ship.y >> 6);
    for (uint8_t i = 0; i < DUST; i++) {
        uint16_t x = (at_x[i] - x0) & 511;
        if (x < 328)
            put((int16_t)x - 8, (int16_t)(uint8_t)(at_y[i] - y0) - 8, XRAM_ART + ART_PUFF + (i & 3 ? 3 : 2) * ART_PUFF_SIZE, i & 1 ? PAL_GHOST : PAL_ICE, MODE5_SIZE(8, 8), MODE5_4BPP);
    }
    if (sector != 2)
        return;
    x0 = ship.x >> 7;
    y0 = (uint8_t)(ship.y >> 7);
    for (uint8_t i = 0; i < 12; i++) {
        uint16_t x = (at_x[15 - i] - x0) & 511;
        if (x < 336)
            put((int16_t)x - 16, (int16_t)(uint8_t)(at_y[i] - y0) - 16, XRAM_ART + ART_PEBBLE + (uint16_t)(i % 3) * ART_PEBBLE_SIZE, PAL_PEBBLE, MODE5_SIZE(16, 16),
                i & 1 ? MODE5_4BPP | FLIP_X : MODE5_4BPP);
    }
}

static void draw_boss(void)
{
    if (!boss_on || !place(boss.x, boss.y))
        return;
    uint8_t w = boss_w[sector] / 2, h = boss_h[sector], pal = boss_flash ? PAL_FLASH : PAL_BOSS;
    if (boss_dying && (frame & 4))
        pal = PAL_FIRE;
    uint16_t img = XRAM_BOSS + (uint16_t)w * h / 2 * boss_frame;
    int16_t y = sy - h / 2;
    while (h) {                 /* 64 lines at most; and the right half is the left one's reflection */
        uint8_t part = h > 64 ? 64 : h;
        put(sx - w, y, img, pal, MODE5_SIZE(w, part), MODE5_4BPP);
        put(sx, y, img, pal, MODE5_SIZE(w, part), MODE5_4BPP | FLIP_X);
        img += (uint16_t)w * 32;
        y += part;
        h -= part;
    }
}

/* At the edge of the screen, the way to the Guardian, for as long as we can't see it */
#define EDGE_X 144
#define EDGE_Y 88
bool arrow_on;
int16_t arrow_x __attribute__((used)), arrow_y __attribute__((used)); /* from the middle */
static void draw_arrow(void)
{
    static uint8_t d;           /* sixteenths of a turn */
    uint16_t ax = (uint16_t)(way_x < 0 ? -way_x : way_x) * 2, ay = (uint16_t)(way_y < 0 ? -way_y : way_y) * 5 >> 2;
    /* A good part of it has to be on the screen; and once it is, almost all of it has to go before the arrow's back */
    uint8_t part = arrow_on ? 14 : 4;
    arrow_on = boss_on && !boss_dying && ship_there && (ax + part > 160 + boss_w[sector] / 2 || ay + part > 104 + boss_h[sector] / 2);
    if (!arrow_on)
        return;
    uint8_t to = dir32(way_x * 2, way_y + (way_y >> 2)), off = (to - d * 2) & 31;
    if (off > 1 && off < 31)    /* it doesn't dither between two */
        d = ((to + 1) & 31) >> 1;
    /* where a line to it meets the edge */
    if (ax * (EDGE_Y / 8) > ay * (EDGE_X / 8)) {
        ay = ay * EDGE_X / ax;
        ax = EDGE_X;
    } else {
        ax = ax * EDGE_Y / ay;
        ay = EDGE_Y;
    }
    arrow_x = way_x < 0 ? -(int16_t)ax : (int16_t)ax;
    arrow_y = way_y < 0 ? -(int16_t)ay : (int16_t)ay;
    uint8_t k = d, attr = MODE5_2BPP;
    if (k > 12) {
        k = 16 - k;
        attr |= FLIP_X;
    } else if (k > 8) {
        k -= 8;
        attr |= FLIP_X | FLIP_Y;
    } else if (k > 4) {
        k = 8 - k;
        attr |= FLIP_Y;
    }
    int8_t beat = frame & 16 ? 1 : -1; /* it's never off, but it moves */
    put(152 + arrow_x + (SIN(d * 2) * beat >> 5), 112 + arrow_y - (COS(d * 2) * beat >> 5), XRAM_ART + ART_ARROW + (uint16_t)k * ART_ARROW_SIZE, PAL_ARROW, MODE5_SIZE(16, 16), attr);
}

static void draw_ship(void)
{
    if (!ship_there)
        return;
    sx = 160 + jolt_x;
    sy = 120 + jolt_y;
    bool flip = heading > 16;
    uint8_t h = flip ? 32 - heading : heading;
    SPR(ART_SHIP + (uint16_t)h * ART_SHIP_SIZE, R.player_shield < 20 && (frame & 8) ? PAL_ALERT : PAL_SHIP, 24, 24, flip ? MODE5_4BPP | FLIP_X : MODE5_4BPP);
    if (bubble)
        SPR(ART_BUBBLE + (bubble < 6 ? ART_BUBBLE_SIZE : 0), PAL_BUBBLE, 40, 40, MODE5_2BPP);
}

static void draw_space(void)
{
    jolt_x = jolt_y = 0;
    if (shake) {
        jolt_x = (int8_t)(rnd() & 3) - 1;
        jolt_y = (int8_t)(rnd() & 3) - 1;
    }
    draw_planet();
    draw_dust();
    for (uint8_t i = 0; i < SPARKS; i++)
        if (spark_t[i] && place(spark[i].x, spark[i].y)) {
            uint8_t t = spark_t[i];
            SPR(ART_PUFF + (t > 15 ? 0 : t > 9 ? 1 : t > 4 ? 2 : 3) * ART_PUFF_SIZE, spark_pal[i], 8, 8, MODE5_4BPP);
        }
    draw_arrow();               /* while there's sure to be room in the list */
    if (orb_on && (R.energy_timer > 60 || (frame & 4)) && place(orb.x, orb.y))
        SPR(ART_ORB + (uint16_t)(frame >> 2 & 3) * ART_ORB_SIZE, PAL_PRIZE, 16, 16, MODE5_4BPP);
    draw_boss();
    if (rock_on && place(rock.x, rock.y)) {
        static uint8_t turn, step;
        if (++step > 3) {
            step = 0;
            if (++turn >= ROCK_TURNS)
                turn = 0;
        }
        SPR(ART_ROCK + (uint16_t)turn * ART_ROCK_SIZE, PAL_ROCK, 40, 40, MODE5_4BPP);
    }
    uint8_t lamp = frame >> 3 & 3;
    for (uint8_t i = 0; i < FIGHTERS; i++)
        if (fighter_on[i] && place(fighter[i].x, fighter[i].y))
            SPR(ART_GOLD + (uint16_t)lamp * ART_GOLD_SIZE, PAL_GOLD, 16, 12, MODE5_4BPP);
    for (uint8_t i = 0; i < CHASERS; i++)
        if (chaser_on[i] && place(chaser[i].x, chaser[i].y))
            SPR(ART_GREEN + (uint16_t)lamp * ART_GREEN_SIZE, PAL_GREEN, 20, 12, MODE5_4BPP);
    for (uint8_t i = 0; i < SHOTS; i++)
        if (shot_on[i] && place(shot[i].x, shot[i].y)) {
            uint8_t h = shot_h[i] & 15; /* half a turn is the same */
            bool flip = h > 8;
            if (flip)
                h = 16 - h;
            SPR(ART_BOLT + (uint16_t)(sector ? h + 9 : h) * ART_BOLT_SIZE, PAL_BOLT, 12, 12, flip ? MODE5_4BPP | FLIP_X : MODE5_4BPP);
        }
    draw_ship();
    for (uint8_t i = 0; i < ESHOTS; i++)
        if (eshot_on[i] && place(eshot[i].x, eshot[i].y))
            SPR(ART_SHOT + (frame & 4 ? ART_SHOT_SIZE : 0), i == ESHOTS - 1 ? PAL_WARP : PAL_FIRE, 8, 8, MODE5_4BPP);
    for (uint8_t i = 0; i < BOOMS; i++)
        if (boom[i].t && place(boom[i].x, boom[i].y)) {
            uint16_t img = XRAM_ART + ART_BOOM + (uint16_t)((uint8_t)(boom[i].t - 1) >> (boom[i].big ? 2 : 1)) * ART_BOOM_SIZE;
            if (boom[i].big)
                put(sx - 32, sy - 32, img, boom[i].pal, MODE5_SIZE(32, 32), MODE5_4BPP | DOUBLE);
            else
                put(sx - 16, sy - 16, img, boom[i].pal, MODE5_SIZE(32, 32), i & 1 ? MODE5_4BPP | FLIP_X : MODE5_4BPP);
        }
}

/* The relics, round the middle of a painting */
static void draw_circle(void)
{
    static uint8_t turn;
    turn += frame & 1;
    for (uint8_t i = 0; i < circling; i++) {
        uint8_t a = turn + i * 51, k = a >> 3, f = a & 7;
        int16_t s = SIN(k) * (8 - f) + SIN(k + 1) * f, c = COS(k) * (8 - f) + COS(k + 1) * f; /* 512 */
        put(152 + (s >> 2), 116 + (c >> 3), XRAM_ART + ART_RELIC + (uint16_t)i * ART_RELIC_SIZE, PAL_PRIZE, MODE5_SIZE(16, 16), MODE5_4BPP);
    }
}

static int32_t wrapped(int32_t v, int32_t n)
{
    return v < 0 ? v + n : v >= n ? v - n : v;
}

void gfx_draw(void)
{
    if (!painted && state != ST_PAUSE) {
        neb_x = wrapped(neb_x + ship.vx, NEB_WRAP_X);
        neb_y = wrapped(neb_y + ship.vy, NEB_WRAP_Y);
        planet_x -= ship.vx;    /* its corner: from -128 */
        planet_y -= ship.vy;
        if (planet_x < -128L * 512)
            planet_x += SKY_W * 512;
        else if (planet_x >= (SKY_W - 128) * 512)
            planet_x -= SKY_W * 512;
        if (planet_y < -128L * 512)
            planet_y += SKY_H * 512;
        else if (planet_y >= (SKY_H - 128) * 512)
            planet_y -= SKY_H * 512;
    }
    count = 0;
    RIA.addr0 = XRAM_SPR + (uint16_t)list * sizeof(mode5_csprite_t[SPRITES]);
    RIA.step0 = 1;
    if (painted)
        draw_circle();
    else
        draw_space();
}

void gfx_show(void)
{
    /* The list is changed at once, and the scrolling before the beam gets to the picture */
    xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR + (uint16_t)list * sizeof(mode5_csprite_t[SPRITES]), count, 1, 0, 240);
    list ^= 1;
    if (!painted) {
        scroll();
    } else {
        for (uint8_t i = 0; i < 2 && opening < PAINT_ROWS / 2; i++, opening++) {
            open_row(PAINT_ROWS / 2 - 1 - opening);
            open_row(PAINT_ROWS / 2 + opening);
        }
    }
}

/* ---------------------------------------------------------------- plane 2: the big letters, and the icons */

void gfx_banner_load(uint8_t id)
{
    static int fd = -1;
    if (fd < 0)
        fd = open("ROM:banners.bin", O_RDONLY);
    lseek(fd, (long)id * (long)(48 + BANNER_BYTES), 0);
    read_xram(XRAM_BANNER_PAL, 48, fd);
    read_xram(XRAM_BANNER, BANNER_BYTES, fd);
}

void gfx_banner_at(int16_t x, uint8_t y)
{
    uint16_t at = XRAM_TOP_SPR, img = XRAM_BANNER;
    for (uint8_t k = 0; k < BANNER_H / 4; k++, y += 4)
        for (uint8_t i = 0; i < BANNER_W / 64; i++) {
            mode5_csprite_t s = {x + i * 64, y, img, XRAM_BANNER_PAL + k * 8, MODE5_SIZE(64, 4), MODE5_2BPP};
            xram0_write(at, &s, sizeof(s));
            at += sizeof(s);
            img += 64;
        }
}

void gfx_icons(uint8_t hearts, uint8_t relics, bool on)
{
    uint16_t at = XRAM_TOP_SPR + BANNER_SPR * sizeof(mode5_csprite_t);
    for (uint8_t i = 0; i < HEARTS; i++) {
        mode5_csprite_t s = {262 + i * 13, on && i < hearts ? 6 : 300, XRAM_ART + ART_HEART, XRAM_PAL + PAL_PRIZE * sizeof(palette_t), MODE5_SIZE(12, 12), MODE5_4BPP};
        xram0_write(at, &s, sizeof(s));
        at += sizeof(s);
    }
    for (uint8_t i = 0; i < RELICS; i++) {
        mode5_csprite_t s = {228 + i * 17, on ? 219 : 300, XRAM_ART + ART_RELIC + i * ART_RELIC_SIZE,
                             XRAM_PAL + (i < relics ? PAL_PRIZE : PAL_GHOST) * sizeof(palette_t), MODE5_SIZE(16, 16), MODE5_4BPP};
        xram0_write(at, &s, sizeof(s));
        at += sizeof(s);
    }
}
