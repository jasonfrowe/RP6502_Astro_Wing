/*
 * The text, 40 columns, straight to XRAM, and the banners. A colour is another one on each line of a character
 * (tools/lettering.py), which shades the letters and makes the panels' edges.
 */
#include <rp6502.h>
#include <string.h>
#include "game.h"
#include "xram.h"

/* The font's own codes, as in tools/lettering.py */
#define G_BAR 1 /* to 9: an eighth more each */
#define G_CORNER 19

static uint8_t back; /* the colour behind the text, shifted up */

static void at(uint8_t row, uint8_t col)
{
    RIA.addr0 = XRAM_TXT + ((uint16_t)row * 40 + col) * 2;
    RIA.step0 = 1;
}

static void behind(uint8_t colour)
{
    back = (uint8_t)(colour << 4);
}

static void put(uint8_t c, uint8_t colour)
{
    RIA.rw0 = c;
    RIA.rw0 = colour | back;
}

void text_char(uint8_t row, uint8_t col, char c, uint8_t colour)
{
    behind(C_PILL);
    at(row, col);
    put((uint8_t)c, colour);
}

void text_put(uint8_t row, uint8_t col, const char *s, uint8_t colour)
{
    behind(C_PILL);
    at(row, col);
    while (*s)
        put((uint8_t)*s++, colour);
}

/* n cells of a row, of one colour */
static void fill(uint8_t row, uint8_t col, uint8_t n, uint8_t colour)
{
    behind(colour);
    at(row, col);
    while (n--)
        put(' ', 0);
}

void text_clear(void)
{
    text_rows_clear(0, TXT_ROWS);
}

void text_rows_clear(uint8_t row, uint8_t rows)
{
    for (; rows; rows--)
        fill(row++, 0, 40, C_NONE);
}

/* A row of a panel's edge, with round corners */
static void edge(uint8_t row, uint8_t col, uint8_t w, uint8_t colour, uint8_t corner)
{
    fill(row, col + 1, w - 2, colour);
    behind(C_NONE);
    at(row, col);
    put(corner, colour);
    at(row, col + w - 1);
    put(corner + 1, colour);
}

/* A dark panel for rows of text; its edges are in the row above and the row below */
void text_panel(uint8_t row, uint8_t rows, uint8_t col, uint8_t w)
{
    edge(row - 1, col, w, C_CAP_TOP, G_CORNER);
    for (; rows; rows--)
        fill(row++, col, w, C_PILL);
    edge(row, col, w, C_CAP_END, G_CORNER + 2);
}

void text_mid(uint8_t row, const char *s, uint8_t colour)
{
    text_put(row, (uint8_t)(40 - strlen(s)) / 2, s, colour);
}

void text_num(uint8_t row, uint8_t col, uint16_t v, uint8_t digits, char pad, uint8_t colour)
{
    static const uint16_t tens[5] = {10000, 1000, 100, 10, 1};
    behind(C_PILL);
    at(row, col);
    bool any = false;
    for (uint8_t i = 5 - digits; i < 5; i++) {
        char d = '0';
        while (v >= tens[i]) {
            v -= tens[i];
            d++;
        }
        any |= d != '0' || i == 4;
        put((uint8_t)(any ? d : pad), colour);
    }
}

void text_score(uint8_t row, uint8_t col, uint16_t tens, uint8_t colour)
{
    text_num(row, col, tens, 5, ' ', colour);
    put('0', colour);
    if (tens == 0u)
        text_char(row, col + 4, ' ', colour);
}

/* ---- banners: a line of big letters, that slides in, stays a while, and slides out ---- */

#define SLIDE 9
static const int16_t slide[SLIDE] = {0, 4, 14, 32, 60, 100, 154, 224, 320};
static struct
{
    uint8_t in, hold, out, y;
    bool on;
} big;

void banner(uint8_t id, uint8_t y, uint8_t hold)
{
    gfx_banner_at(1000, 0);
    gfx_banner_load(id);
    big.in = SLIDE;
    big.hold = hold;
    big.out = SLIDE;
    big.y = y;
    big.on = true;
}

void banner_off(void)
{
    if (big.on)
        gfx_banner_at(1000, 0);
    big.on = false;
}

void banner_step(void)
{
    if (!big.on)
        return;
    int16_t x;
    if (big.in) {
        x = slide[--big.in];
    } else if (big.hold) {
        if (big.hold != BANNER_STAY)
            big.hold--;
        return;
    } else if (big.out) {
        x = -slide[SLIDE - big.out];
        big.out--;
    } else {
        banner_off();
        return;
    }
    gfx_banner_at(32 + x, big.y);
}

/* ---- in the game ---- */

static struct
{
    uint16_t score;
    uint8_t shield, lives, left, won, boss;
} shown;
static bool hud_on;

/* So many eighths, in n cells */
static void bar(uint8_t row, uint8_t col, uint8_t n, uint8_t full, uint8_t colour)
{
    behind(C_TROUGH);
    at(row, col);
    for (; n; n--) {
        uint8_t k = full > 8 ? 8 : full;
        full -= k;
        put(G_BAR + k, colour);
    }
}

void hud_start(void)
{
    text_clear();
    text_panel(1, 1, 0, 8);
    text_panel(1, 1, 10, 21);
    text_panel(1, 1, 32, 8);
    text_panel(28, 1, 0, 19);
    text_panel(28, 1, 28, 12);
    text_put(28, 1, "SHIELD", C_GREY);
    memset(&shown, 254, sizeof(shown));
    hud_on = true;
}

void hud_step(void)
{
    if (painted) {
        if (hud_on)
            gfx_icons(0, 0, false);
        hud_on = false;
        return;
    }
    if (!hud_on)
        return;
    if (shown.score != score) {
        shown.score = score;
        text_score(1, 1, score, C_YELLOW);
    }
    if (shown.shield != R.player_shield) {
        shown.shield = R.player_shield;
        bar(28, 8, 10, (uint8_t)((uint16_t)R.player_shield * 4 / 5), R.player_shield < 20 ? C_RED : R.player_shield < 50 ? C_YELLOW : C_CYAN);
    }
    if (shown.lives != lives || shown.won != won) {
        shown.lives = lives;
        shown.won = won;
        gfx_icons(lives, won, true);
    }
    uint8_t b = boss_on ? R.boss_hp : 255;
    if (shown.boss != b) {
        if (b == 255 || shown.boss > 100)
            text_put(1, 11, b == 255 ? "SECTOR   ENEMIES   " : "GUARDIAN           ", C_GREY);
        if (b == 255) {
            text_char(1, 18, (char)('1' + sector), C_WHITE);
            shown.left = 254;
        } else {
            bar(1, 20, 10, (uint8_t)((uint16_t)b * 4 / 5), C_RED);
        }
        shown.boss = b;
    }
    if (b == 255 && shown.left != R.fighters_remaining) {
        shown.left = R.fighters_remaining;
        text_num(1, 28, R.fighters_remaining, 2, ' ', C_WHITE);
    }
}
