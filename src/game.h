#ifndef GAME_H
#define GAME_H

/*
 * What the modules share. The rules and their numbers are the Atari 7800 game's. A step is a frame, 60 a second. Space is
 * 1024 x 1024 pixels and wraps round: a place is a uint16_t in 1/64 pixel, so the distance between two is (int16_t)(a - b),
 * the short way. y is down. The ship is always in the middle of the screen. A heading is 1/32 of a turn, clockwise from up.
 */

#include <stdbool.h>
#include <stdint.h>
#include "gen/assets.h"

#define NOINLINE __attribute__((noinline))
#define PX(n) ((int16_t)((n) * 64))
#define SECTORS 6

/* ---- main.c ---- */

extern uint8_t frame;             /* they go round */
extern uint16_t late, pictures;   /* the tests read these: pictures that took more than a frame, and all of them */
extern volatile uint8_t debug_sector, debug_bot, debug_safe; /* and poke these: the sector a game starts at; the ship flies itself; nothing hurts it */
void breathe(void);               /* in a long load: keeps the sound going */

/* ---- things in space (game.c) ---- */

#define SHOTS 4
#define ESHOTS 5      /* the last one's the interceptors' */
#define FIGHTERS 4
#define CHASERS 2     /* the interceptors */
#define BOOMS 10
#define SPARKS 32

typedef struct
{
    uint16_t x, y;
    int16_t vx, vy;
} body_t;

extern body_t ship, shot[SHOTS], eshot[ESHOTS], fighter[FIGHTERS], chaser[CHASERS], rock, orb, spark[SPARKS];
extern uint8_t heading;
extern bool ship_there, burning;
extern uint8_t shot_t[SHOTS], shot_h[SHOTS], eshot_t[ESHOTS], orb_t; /* steps left */
extern uint8_t fighter_on[FIGHTERS], chaser_on[CHASERS], rock_on;
extern uint8_t spark_t[SPARKS], spark_pal[SPARKS];
typedef struct
{
    uint16_t x, y;
    uint8_t t, pal; /* t: steps, from 1; 0 when there's none */
    bool big;
} boom_t;
extern boom_t boom[BOOMS];
extern uint8_t bubble; /* steps left of the shield's flash */
extern uint8_t shake;

extern uint8_t sector;       /* 0 to 5 */
extern uint8_t shield, lives;
extern uint8_t left;         /* enemies to go before the Guardian */
extern uint16_t score;       /* in tens */
extern uint8_t easy;
extern uint8_t won;          /* relics */
extern bool demo;

extern const int8_t sin32[32]; /* times 64 */
#define SIN(h) sin32[(h) & 31]
#define COS(h) sin32[((h) + 8) & 31]
uint8_t rnd(void);
uint8_t dir32(int16_t dx, int16_t dy);
bool near(const body_t *a, const body_t *b, uint8_t rx, uint8_t ry);
bool in_view(const body_t *b);
int8_t pan_of(const body_t *b);
void boom_at(uint16_t x, uint16_t y, uint8_t pal, bool big);
void spray(const body_t *b, uint8_t n, uint8_t pal);
void award(uint16_t tens);
void hurt(uint8_t by);
void bounce(const body_t *from);
void fire_at_ship(const body_t *from);
void launch(const body_t *from);  /* a fighter */
void space_clear(void);           /* nothing's there but the ship */
void space_move(void);            /* what flies on when nobody's playing */
void play_step(void);
uint8_t bot(void);                /* what the demo's pilot holds */

/* ---- the Guardians (boss.c) ---- */

extern body_t boss;
extern bool boss_on, boss_half;   /* half: it was hit that hard before we lost a ship */
extern uint8_t boss_hp, boss_flash, boss_dying, boss_frame;
void boss_enter(void);
void boss_step(void);
bool boss_hit(const body_t *b, uint8_t more);
void boss_damage(void);
void boss_teleport(void);

/* ---- the game's course (screens.c) ---- */

enum { ST_TITLE, ST_SCORES, ST_READY, ST_PLAY, ST_DEAD, ST_CLEAR, ST_SCENE, ST_OVER, ST_ENTRY, ST_VICTORY, ST_PAUSE };
extern uint8_t state;
extern uint16_t st_t;             /* steps in it */
void title_enter(void);
void ship_lost(void);
void boss_beaten(void);
void game_step(void);

/* ---- the picture (gfx.c) ---- */

enum { PIC_HERO, PIC_FLAGSHIP, PIC_ACTION };
void gfx_init(void);
void gfx_sector(void);            /* loads this sector, and shows it */
void gfx_painting(uint8_t which); /* loads one, and lets it open */
void gfx_draw(void);              /* the next picture */
void gfx_show(void);              /* right after a vsync */
void gfx_banner_load(uint8_t id);
void gfx_banner_at(int16_t x, uint8_t y);
void gfx_icons(uint8_t hearts, uint8_t relics, bool on);
extern bool painted;
extern uint8_t circling;          /* relics that go round, on a painting */

/* ---- the text (hud.c) ---- */

/* tools/lettering.py has them: those under C_WHITE are panels' */
enum { C_NONE, C_TOP, C_ROW1, C_ROW2, C_BASE, C_CAP_TOP, C_CAP_END, C_PILL, C_WHITE, C_YELLOW, C_RED, C_CYAN, C_GREEN, C_GREY, C_TROUGH, C_TROUGH_END };
void text_clear(void);
void text_rows_clear(uint8_t row, uint8_t rows);
void text_panel(uint8_t row, uint8_t rows, uint8_t col, uint8_t w);
void text_put(uint8_t row, uint8_t col, const char *s, uint8_t colour); /* these, on a panel */
void text_mid(uint8_t row, const char *s, uint8_t colour);
void text_num(uint8_t row, uint8_t col, uint16_t v, uint8_t digits, char pad, uint8_t colour);
void text_score(uint8_t row, uint8_t col, uint16_t tens, uint8_t colour); /* 6 wide */
void text_char(uint8_t row, uint8_t col, char c, uint8_t colour);
void hud_start(void);
void hud_step(void);
extern const char *const sector_names[SECTORS];

#define BANNER_STAY 255
void banner(uint8_t id, uint8_t y, uint8_t frames);
void banner_off(void);
void banner_step(void);

/* ---- the scores (save.c) ---- */

#define SCORES 5
typedef struct
{
    uint16_t magic;
    uint16_t score[SCORES]; /* in tens */
    char name[SCORES][4];
    uint8_t sum;
} save_t;
extern save_t saved[2];     /* Pro's and Easy's */
void save_load(void);
void save_store(void);

#endif
