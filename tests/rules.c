/*
 * Holds src/rules.c up to what the 7800 did, for tests/run.py. On stdin, a record for every frame.
 *
 *   rules 7800   joy, poked, then RAM 0040-0041, 0140-01af and 2540-25ff at the frame's end
 *   rules port   joy, then the port's own R, as it was on the 6502
 *
 * Each frame starts from what the record before it had, and must end as its own. joy is what's held in the frame after it.
 */
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "rules.h"

void rules_event(uint8_t what) { (void)what; }
bool rules_harm(uint8_t by) { (void)by; return true; }
static unsigned points;
void rules_score(uint16_t tens) { points += tens; }

static uint8_t ram[0x2600];
static const struct
{
    const char *name;
    size_t at;
    int n, lo, hi, when; /* hi: of a 9 bit place. when: it counts only if that isn't 0 */
} vars[] = {
#define V(f, lo) {#f, offsetof(rules_t, f), sizeof(R.f), lo, 0, 0}
#define W(f, lo, when) {#f, offsetof(rules_t, f), sizeof(R.f), lo, 0, when}
#define P(f, lo, hi, when) {#f, offsetof(rules_t, f), sizeof(R.f) / 2, lo, hi, when}
    V(angle, 0x148), V(rot_timer, 0x14a), V(vx_p, 0x142), V(vx_m, 0x143), V(vy_p, 0x144), V(vy_m, 0x145), V(rx, 0x146), V(ry, 0x147),
    V(acc_mx, 0x18e), V(acc_my, 0x18f), V(bcooldown, 0x150), V(player_shield, 0x2549), V(frame, 0x14d),
    V(blife, 0x162), W(bul_x, 0x152, 0x162), W(bul_y, 0x156, 0x162), W(bul_vx, 0x15a, 0x162), W(bul_vy, 0x15e, 0x162),
    V(elife, 0x178), P(ex, 0x168, 0x18a, 0x178), P(ey, 0x16c, 0x2540, 0x178), W(evx, 0x170, 0x178), W(evy, 0x174, 0x178),
    V(e_on, 0x259d), W(ex_scr, 0x2593, 0x259d), W(ey_scr, 0x2597, 0x259d), V(ecooldown, 0x188),
    V(eblife, 0x2564), W(ebul_x, 0x17c, 0x2564), W(ebul_y, 0x180, 0x2564), W(ebul_vx, 0x184, 0x2564), W(ebul_vy, 0x2560, 0x2564),
    V(bflife, 0x25dc), P(bfx, 0x25d8, 0x25de, 0x25dc), P(bfy, 0x25da, 0x25e0, 0x25dc), V(bfx_acc, 0x25ea), V(bfy_acc, 0x25ec),
    V(bf_on, 0x25e8), W(bfx_scr, 0x25e4, 0x25e8), W(bfy_scr, 0x25e6, 0x25e8), V(bf_fire_cooldown, 0x25f3), V(bf_kill_count, 0x25f9),
    V(bf_bul_life, 0x25f2), W(bf_bul_x, 0x25ee, 0x25f2), W(bf_bul_y, 0x25ef, 0x25f2), W(bf_bul_vx, 0x25f0, 0x25f2), W(bf_bul_vy, 0x25f1, 0x25f2),
    V(energy_on, 0x25f8), P(energy_x, 0x25f4, 0x25f6, 0x25f8), P(energy_y, 0x25f5, 0x25f7, 0x25f8), W(energy_timer, 0x25fa, 0x25f8),
    V(alife, 0x2554), P(ax, 0x2550, 0x2555, 0x2554), P(ay, 0x2551, 0x2556, 0x2554), W(avx, 0x2552, 0x2554), W(avy, 0x2553, 0x2554),
    W(ast_acc_x, 0x255b, 0x2554), W(ast_acc_y, 0x255c, 0x2554), V(asteroid_timer, 0x2559), V(a_on, 0x25a1), W(ax_scr, 0x259b, 0x25a1), W(ay_scr, 0x259c, 0x25a1),
    V(boss_state, 0x25b3), P(boss_x, 0x25b0, 0x25b6, 0x25b3), P(boss_y, 0x25b1, 0x25b7, 0x25b3), W(boss_hp, 0x25b2, 0x25b3), W(bvx, 0x25b4, 0x25b3), W(bvy, 0x25b5, 0x25b3),
    W(boss_acc_x, 0x256a, 0x25b3), W(boss_acc_y, 0x256b, 0x25b3), W(boss_move_phase, 0x25bc, 0x25b3), W(boss_fighter_timer, 0x25bb, 0x25b3),
    W(boss_asteroid_cooldown, 0x255a, 0x25b3), V(boss_on, 0x25ba), W(boss_scr_x, 0x25b8, 0x25ba), W(boss_scr_y, 0x25b9, 0x25ba), V(boss_checkpoint, 0x256c),
    V(current_level, 0x25a4), V(fighters_remaining, 0x2548), V(game_difficulty, 0x2558), V(enemy_move_mask, 0x25a2), V(enemy_fire_cooldown, 0x25a3),
    V(rand, 0x40), V(rand16, 0x41),
};
#define VARS (int)(sizeof(vars) / sizeof(vars[0]))

static int frames, wrong, said;

static void check(const char *name, int i, int is, int want)
{
    if (is != want && said++ < 6)
        printf("frame %d: %s[%d] is %d, and should be %d\n", frames, name, i, is, want);
}

/* R from the 7800's RAM; or is it the same? */
static void ram_7800(bool load)
{
    for (int k = 0; k < VARS; k++)
        for (int i = 0; i < vars[k].n; i++) {
            if (!load && vars[k].when && !ram[vars[k].when + i])
                continue;
            uint8_t *p = (uint8_t *)&R + vars[k].at;
            int v = ram[vars[k].lo + i];
            if (vars[k].hi) {
                uint16_t w = (uint16_t)(v | (ram[vars[k].hi + i] & 1) << 8);
                if (load)
                    memcpy(p + 2 * i, &w, 2);
                else
                    check(vars[k].name, i, p[2 * i] | p[2 * i + 1] << 8, w);
            } else if (load) {
                p[i] = (uint8_t)v;
            } else {
                check(vars[k].name, i, p[i], v);
            }
        }
}

static unsigned score_7800(void)
{
    unsigned v = 0;
    for (int i = 0; i < 3; i++)
        v = v * 100 + (ram[0x1a6 + i] >> 4) * 10u + (ram[0x1a6 + i] & 15);
    return v;
}

int main(int argc, char **argv)
{
    bool old = argc > 1 && !strcmp(argv[1], "7800");
    int joy, next, poked = 0, lost = 0, guardian = 0, slow = 0;
    static rules_t was;
    for (joy = -1; (next = getchar()) != EOF; joy = next) {
        unsigned had = score_7800();
        uint8_t clock = ram[0x14d];
        if (old) {
            poked = getchar();
            if (fread(ram + 0x40, 2, 1, stdin) + fread(ram + 0x140, 0x70, 1, stdin) + fread(ram + 0x2540, 0xc0, 1, stdin) != 3)
                return 2;
        } else if (fread(&was, sizeof(was), 1, stdin) != 1) {
            return 2;
        }
        if (joy >= 0) {
            int s = R.player_shield, before = said;
            frames++;
            points = 0;
            /* A few times it was late, and the record was made half way through its frame: that isn't one to compare */
            if (old && (ram[0x14d] == clock || slow)) {
                slow = !slow;
            } else {
                rules_step((uint8_t)joy);
                lost += R.player_shield < s ? s - R.player_shield : 0;
                guardian += R.boss_on;
                if (old && !poked) {
                    ram_7800(false);
                    check("points", 0, (int)points * 10, (int)(score_7800() - had));
                } else if (!old && memcmp(&R, &was, sizeof(R))) {
                    for (size_t i = 0; i < sizeof(R); i++)
                        check("byte", (int)i, ((uint8_t *)&R)[i], ((uint8_t *)&was)[i]);
                }
            }
            wrong += said > before;
        }
        if (old)
            ram_7800(true);
        else
            R = was;
    }
    printf("%d of %d frames differ; the Guardian was there for %d, and %d shield was lost\n", wrong, frames, guardian, lost);
    return wrong > 0 || frames < 100;
}
