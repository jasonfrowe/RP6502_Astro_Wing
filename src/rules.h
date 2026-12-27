#ifndef RULES_H
#define RULES_H

/*
 * The Atari 7800 game's rules, from its astrowing.bas, with its own names, numbers, order and 8-bit arithmetic. They aren't to be
 * improved: the test `rules` runs them against recordings of the real game, which must agree in every frame.
 *
 * Its space is 512 x 512 units and wraps round; a unit is a 160A pixel wide and a line high. The ship is always at 72, 90 of the
 * screen, which is at 256, 256 of space, and everything else is moved instead. A thing's place is its top left corner.
 * One thing isn't as it was, unless AS_7800 is defined: a Guardian keeps away from us by where its middle is, not by where it was
 * when they were all bigger.
 * Its shots (bul) are the screen's, and aren't moved.
 */

#include <stdbool.h>
#include <stdint.h>

enum { JOY_LEFT = 1, JOY_RIGHT = 2, JOY_UP = 4, JOY_FIRE = 8 };
enum { RULES_ON, RULES_LOST, RULES_CLEAR };
enum { EV_BOSS, EV_TELEPORT, EV_BOSS_HIT };

#define PX_SCR 72
#define PY_SCR 90
#define SPACE 511

typedef struct
{
    /* the ship */
    uint8_t angle, rot_timer, vx_p, vx_m, vy_p, vy_m, rx, ry, acc_mx, acc_my, bcooldown;
    uint8_t player_shield, frame;
    uint8_t bul_x[4], bul_y[4], bul_vx[4], bul_vy[4], blife[4];
    /* the fighters */
    uint16_t ex[4], ey[4];
    uint8_t evx[4], evy[4], elife[4], ex_scr[4], ey_scr[4], e_on[4], ecooldown;
    uint8_t ebul_x[4], ebul_y[4], ebul_vx[4], ebul_vy[4], eblife[4];
    /* the blue ones, which are green here */
    uint16_t bfx[2], bfy[2];
    uint8_t bflife[2], bfx_scr[2], bfy_scr[2], bf_on[2], bfx_acc[2], bfy_acc[2];
    uint8_t bf_bul_x, bf_bul_y, bf_bul_vx, bf_bul_vy, bf_bul_life, bf_fire_cooldown, bf_kill_count;
    uint16_t energy_x, energy_y;
    uint8_t energy_on, energy_timer;
    /* the asteroid */
    uint16_t ax, ay;
    uint8_t avx, avy, alife, a_on, ax_scr, ay_scr, ast_acc_x, ast_acc_y, asteroid_timer;
    /* the Guardian */
    uint16_t boss_x, boss_y;
    uint8_t boss_hp, boss_state, bvx, bvy, boss_scr_x, boss_scr_y, boss_on, boss_fighter_timer, boss_asteroid_cooldown, boss_move_phase;
    uint8_t boss_acc_x, boss_acc_y, boss_checkpoint;
    /* the game */
    uint8_t current_level, fighters_remaining, game_difficulty; /* 1 to 6; 1 is easy */
    uint8_t enemy_move_mask, enemy_fire_cooldown;
    uint8_t rand, rand16;
    uint8_t scroll_x, scroll_y; /* what this frame moved everything by */
} rules_t;
extern rules_t R;

void rules_new_game(uint8_t level, uint8_t easy);
void rules_level(uint8_t level);  /* the next one, or the first */
void rules_restart(void);         /* it, from its beginning, but for the enemies that are gone */
void rules_wait(void);            /* a frame of waiting for the button */
uint8_t rules_step(uint8_t joy);  /* a frame of the game */
uint8_t rules_rand(void);
uint8_t rules_boss_bx(void);      /* from its corner to its middle */
uint8_t rules_boss_by(void);

/* The rest of the program has these */
void rules_event(uint8_t what);
void rules_score(uint16_t tens);
bool rules_harm(uint8_t by);      /* may it? */

#endif
