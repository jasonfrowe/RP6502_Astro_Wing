/* RP6502 XRAM Mapping */

#ifndef XRAM_H
#define XRAM_H

#include <rp6502.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "gen/assets.h"
#include "gen/sfx_ids.h"

/* Snippets from the docs, copied unchanged. */
/* https://picocomputer.github.io/sdk.html#xram-memory-map */

/* RIA Keyboard */

#define KEYBOARD_NO_KEY 0
#define KEYBOARD_NUM_LOCK 1
#define KEYBOARD_CAPS_LOCK 2
#define KEYBOARD_SCROLL_LOCK 3

#define KEYBOARD_PRESSED(keys, code) ((keys)[(code) >> 3] & (1 << ((code) & 7)))

#define xreg_ria_keyboard(...) xreg(0, 0, 0, __VA_ARGS__)

typedef struct
{
    uint8_t keys[32];
} keyboard_t; /* layout */

/* RIA Gamepads */

#define GAMEPAD_PLAYERS 4

#define xreg_ria_gamepad(...) xreg(0, 0, 2, __VA_ARGS__)

typedef struct
{
    uint8_t dpad;
    uint8_t sticks;
    uint8_t btn0;
    uint8_t btn1;
    int8_t lx;
    int8_t ly;
    int8_t rx;
    int8_t ry;
    uint8_t l2;
    uint8_t r2;
} gamepad_player_t;

typedef struct
{
    gamepad_player_t player[GAMEPAD_PLAYERS];
} gamepad_t; /* layout */

/* RIA OPL2 */

#define xreg_ria_opl(...) xreg(0, 1, 1, __VA_ARGS__)

typedef struct
{
    uint8_t reg[256];
} opl_t; /* layout */

/* RIA PSG */

#define PSG_CHANNELS 8

#define PSG_WAVE_SINE 0x00
#define PSG_WAVE_SQUARE 0x10
#define PSG_WAVE_SAWTOOTH 0x20
#define PSG_WAVE_TRIANGLE 0x30
#define PSG_WAVE_NOISE 0x40

#define PSG_GATE 0x01

#define PSG_FREQ_HZ(hz) ((hz) * 3u)
#define PSG_PAN(pan) ((uint8_t)((pan) * 2))

#define xreg_ria_psg(...) xreg(0x0, 0x1, 0x00, __VA_ARGS__)

typedef struct
{
    uint16_t freq;
    uint8_t duty;
    uint8_t attack;
    uint8_t decay;
    uint8_t release_wave;
    uint8_t pan_gate;
    uint8_t reserved;
} psg_channel_t;

typedef struct
{
    psg_channel_t channel[PSG_CHANNELS];
} psg_t; /* layout */

/* VGA Canvas */

#define xreg_vga_canvas(...) xreg(1, 0, 0, __VA_ARGS__)

#define CANVAS_CONSOLE 0
#define CANVAS_320X240 1
#define CANVAS_320X180 2
#define CANVAS_640X480 3
#define CANVAS_640X360 4

/* VGA Mode 1: Character */

#define xreg_vga_mode1(...) xreg(1, 0, 1, 1, __VA_ARGS__)

#define MODE1_1BPP 0x00
#define MODE1_4BPPR 0x01
#define MODE1_4BPP 0x02
#define MODE1_8BPP 0x03
#define MODE1_16BPP 0x04

#define MODE1_8X8 0x00
#define MODE1_8X16 0x08

typedef struct
{
    bool x_wrap;
    bool y_wrap;
    int16_t x_pos_px;
    int16_t y_pos_px;
    int16_t width_chars;
    int16_t height_chars;
    uint16_t xram_data_ptr;
    uint16_t xram_palette_ptr;
    uint16_t xram_font_ptr;
} mode1_config_t; /* layout */

typedef struct
{
    uint8_t glyph_code;
    uint8_t bg_fg_index;
} mode1_4bpp_data_t; /* layout */

/* VGA Mode 2: Tile */

#define xreg_vga_mode2(...) xreg(1, 0, 1, 2, __VA_ARGS__)

#define MODE2_1BPP 0x00
#define MODE2_2BPP 0x01
#define MODE2_4BPP 0x02
#define MODE2_8BPP 0x03

#define MODE2_8X8 0x00
#define MODE2_16X16 0x08

typedef struct
{
    bool x_wrap;
    bool y_wrap;
    int16_t x_pos_px;
    int16_t y_pos_px;
    int16_t width_tiles;
    int16_t height_tiles;
    uint16_t xram_data_ptr;
    uint16_t xram_palette_ptr;
    uint16_t xram_tile_ptr;
} mode2_config_t; /* layout */

/* VGA Mode 4: Sprite */

#define xreg_vga_mode4(...) xreg(1, 0, 1, 4, __VA_ARGS__)

#define MODE4_AFFINE_BIT 0x01

#define MODE4_AFFINE_A00 0
#define MODE4_AFFINE_A01 1
#define MODE4_AFFINE_B0 2
#define MODE4_AFFINE_A10 3
#define MODE4_AFFINE_A11 4
#define MODE4_AFFINE_B1 5
#define MODE4_AFFINE_ONE 0x0100

typedef struct
{
    int16_t transform[6];
    int16_t x_pos_px;
    int16_t y_pos_px;
    uint16_t xram_sprite_ptr;
    uint8_t log_size;
    bool has_opacity_metadata;
} mode4_asprite_t; /* layout */

/* VGA Mode 5: Sprite */

#define xreg_vga_mode5(...) xreg(0x1, 0x0, 0x01, 5, __VA_ARGS__)

#define MODE5_2BPP 0x01
#define MODE5_4BPP 0x02
#define MODE5_CUSTOM 0x38
#define MODE5_SIZE(w, h) (uint8_t)(((((h) / 4) - 1) << 4) | (((w) / 4) - 1))

typedef struct
{
    int16_t x_pos_px;
    int16_t y_pos_px;
    uint16_t xram_sprite_ptr;
    uint16_t palette_ptr;
    uint8_t width_height;
    uint8_t attributes;
} mode5_csprite_t; /* layout */

/* VGA Mode 3: Bitmap */

#define xreg_vga_mode3(...) xreg(1, 0, 1, 3, __VA_ARGS__)

#define MODE3_1BPP 0x00
#define MODE3_2BPP 0x01
#define MODE3_4BPP 0x02

typedef struct
{
    bool x_wrap;
    bool y_wrap;
    int16_t x_pos_px;
    int16_t y_pos_px;
    int16_t width_px;
    int16_t height_px;
    uint16_t xram_data_ptr;
    uint16_t xram_palette_ptr;
} mode3_config_t; /* layout */

/* ------------------------------------------------------------------ */
/* Astro Wing's XRAM.                                                 */
/* ------------------------------------------------------------------ */

#define SPRITES 96          /* a picture's, on plane 1 */
#define TXT_COLS 40
#define TXT_ROWS 30
#define BANNER_SPR (BANNER_W / 64 * (BANNER_H / 4))
#define HEARTS 4
#define RELICS 5
#define TOP_SPR (BANNER_SPR + HEARTS + RELICS)
#define BANNER_BYTES (BANNER_W / 4 * BANNER_H)
#define PCM_BUFFER 768
#define SONG_BUFFER 512
#define PAINT_ROWS 120      /* a painting has a palette for every two lines */

typedef struct
{
    uint16_t c[16];
} palette_t;

/* After PAL_FIXED: the sector's */
enum { PAL_NEBULA = PAL_FIXED, PAL_PLANET, PAL_BOSS, PAL_COUNT };

/* A line of the text's font, which is 256 glyphs' to mode 1. We have 128, and room for other things */
typedef struct
{
    uint8_t glyph[128];
    palette_t pal;
    mode1_config_t config;   /* what shows this line of every row */
    uint8_t spare[80];
} font_line_t;
_Static_assert(sizeof(font_line_t) == 256, "font_line_t must match gen_art.py");

typedef struct
{
    uint8_t map[NEB_W / 8 * (NEB_H / 8)];
    uint8_t tiles[8192];
    uint8_t planet[PLANET * PLANET / 2]; /* four quarters */
    uint8_t boss[BOSS_BYTES];            /* its left half */
} sector_t;

/* A painting is where the ships and the sector would be */
typedef struct
{
    mode3_config_t line[PAINT_ROWS];
    palette_t pal[PAINT_ROWS];
    uint8_t px[240u * 160];
} painting_t;

typedef struct
{
    /* First, so the OPL2 registers start on a page boundary; and the PSG's 64 bytes must stay in one page. */
    opl_t opl;
    palette_t pal[PAL_COUNT];
    psg_t psg;
    keyboard_t keyboard;
    gamepad_t gamepad;
    mode2_config_t nebula_config, stars_config;
    mode5_csprite_t spr[2][SPRITES];
    mode5_csprite_t top_spr[TOP_SPR];
    uint16_t banner_pal[BANNER_H / 4][4];
    uint8_t pad[2];
    font_line_t font[8];
    mode1_4bpp_data_t txt[TXT_ROWS][TXT_COLS];
    uint8_t song[SONG_BUFFER];
    uint8_t pcm[PCM_BUFFER];
    uint8_t sfx_data[SFX_BLOB_SIZE];
    uint8_t star_tiles[512];
    uint8_t star_map[1024];
    uint8_t banner[BANNER_BYTES];

    uint8_t art[ART_BYTES];
    sector_t sector;
} xram_layout_t;

#define XRAM_OPL offsetof(xram_layout_t, opl)
#define XRAM_PAL offsetof(xram_layout_t, pal)
#define XRAM_PSG offsetof(xram_layout_t, psg)
_Static_assert((XRAM_OPL & 0xFF) == 0, "The OPL2 registers must start on a page boundary.");
_Static_assert((XRAM_PSG >> 8) == ((XRAM_PSG + sizeof(psg_t) - 1) >> 8), "The PSG must be in one page.");
_Static_assert(sizeof(xram_layout_t) <= 0xFF00u, "Too much XRAM.");

#define XRAM_KEYBOARD offsetof(xram_layout_t, keyboard)
#define XRAM_GAMEPAD offsetof(xram_layout_t, gamepad)
#define XRAM_NEBULA_CONFIG offsetof(xram_layout_t, nebula_config)
#define XRAM_STARS_CONFIG offsetof(xram_layout_t, stars_config)
#define XRAM_SPR offsetof(xram_layout_t, spr)
#define XRAM_TOP_SPR offsetof(xram_layout_t, top_spr)
#define XRAM_BANNER_PAL offsetof(xram_layout_t, banner_pal)
#define XRAM_FONT offsetof(xram_layout_t, font)
#define XRAM_TXT offsetof(xram_layout_t, txt)
#define XRAM_SONG offsetof(xram_layout_t, song)
#define XRAM_PCM offsetof(xram_layout_t, pcm)
#define XRAM_SFX_DATA offsetof(xram_layout_t, sfx_data)
#define XRAM_STARS offsetof(xram_layout_t, star_tiles)
#define XRAM_BANNER offsetof(xram_layout_t, banner)
#define XRAM_ART offsetof(xram_layout_t, art)
#define XRAM_NEBULA offsetof(xram_layout_t, sector.map)
#define XRAM_TILES offsetof(xram_layout_t, sector.tiles)
#define XRAM_PLANET offsetof(xram_layout_t, sector.planet)
#define XRAM_BOSS offsetof(xram_layout_t, sector.boss)
#define XRAM_PAINTING ((XRAM_ART + ART_KEEP + 1) & ~1u)
_Static_assert(XRAM_PAINTING + sizeof(painting_t) <= sizeof(xram_layout_t), "A painting doesn't fit.");

#endif
