/* The course of a game: the title and its demo, a sector's start and end, the end of it all, and the high scores. */
#include <stdlib.h>
#include <string.h>
#include "game.h"
#include "input.h"
#include "music.h"
#include "sfx.h"

uint8_t state;
uint16_t st_t;
static bool fresh;            /* a game has just begun */
static uint8_t place_, letter; /* in the table, and of the name */
static uint8_t title_song = SONG_1;
static uint8_t bonus;         /* what a sector's end adds to the shield */

static void set_state(uint8_t s)
{
    state = s;
    st_t = 0;
}

static bool go(void)
{
    return pressed(IN_FIRE | IN_START);
}

/* ---------------------------------------------------------------- the title */

static bool second; /* the menu's other row: QUIT on the title, TITLE SCREEN in the pause */

bool launched; /* QUIT is there only if a launcher started us: without one, exit() stops a MiSTer, a Pocket, RetroArch or a web page for good */

static void menu_row(uint8_t row, uint8_t col, const char *name, bool chosen)
{
    text_put(row, col, chosen ? ">" : " ", C_RED);
    text_put(row, col + 2, name, chosen ? C_WHITE : C_GREY);
}

static void title_text(void)
{
    text_rows_clear(26, 4);
    text_panel(27, 2, 4, 32);
    menu_row(27, 5, "START", !second);
    if (launched)
        menu_row(28, 5, "QUIT", second);
    text_put(27, 14, easy ? "< EASY >" : "< PRO >", easy ? C_GREEN : C_RED);
    text_put(27, 25, "HIGH SCORE", C_GREY);
    text_score(28, 29, saved[easy].score[0], C_YELLOW);
}

void title_enter(void)
{
    sfx_quiet = false;
    sfx_engine(false);
    banner_off();
    text_clear();
    gfx_painting(PIC_HERO);
    if (demo && ++title_song > SONG_3) /* they take turns, each time round */
        title_song = SONG_1;
    music_play(title_song);
    demo = false;
    second = false;
    title_text();
    set_state(ST_TITLE);
}

static void table(uint8_t col, uint8_t which)
{
    text_panel(9, 8, col, 17);
    text_put(9, col + (which ? 6 : 7), which ? "EASY" : "PRO", which ? C_GREEN : C_RED);
    for (uint8_t i = 0; i < SCORES; i++) {
        text_num(11 + i, col + 2, i + 1, 1, ' ', C_GREY);
        text_put(11 + i, col + 4, saved[which].name[i], C_WHITE);
        text_score(11 + i, col + 9, saved[which].score[i], C_YELLOW);
    }
}

static void scores_enter(void)
{
    table(2, 0);
    table(21, 1);
    banner(BANNER_HIGH_SCORES, 28, BANNER_STAY);
    set_state(ST_SCORES);
}

/* ---------------------------------------------------------------- a sector */

static uint8_t song(void)
{
    static const uint8_t songs[SECTORS] = {SONG_2, SONG_1, SONG_3, SONG_2, SONG_1, SONG_BOSS};
    return songs[sector];
}

static void ready_enter(void)
{
    space_clear();
    ship_there = true;
    heading = 0;
    space_show();
    hud_start();
    set_state(ST_READY);
    if (demo)
        return;
    music_play(song());
    banner(BANNER_SECTOR_1 + sector, 32, BANNER_STAY);
    text_panel(8, 3, 9, 22);
    text_mid(8, sector_names[sector], C_WHITE);
    if (sector == 5) {
        text_mid(10, "DESTROY THE FLAGSHIP", C_CYAN);
    } else {
        text_put(10, 13, "ENEMIES LEFT", C_CYAN);
        text_num(10, 26, R.fighters_remaining, 2, ' ', C_YELLOW);
    }
    text_panel(20, 1, 9, 22);
    text_mid(20, "PRESS FIRE TO START", C_YELLOW);
}

static void sector_enter(uint8_t n)
{
    sector = n;
    sfx_stop_pcm();
    text_clear();
    ship.x = ship.y = 0;
    ship.vx = ship.vy = 0;
    gfx_sector();
    if (fresh)
        rules_new_game(n + 1, easy);
    else
        rules_level(n + 1);
    fresh = false;
    ready_enter();
}

static void scene_enter(void)
{
    banner_off();
    text_clear();
    gfx_painting(PIC_FLAGSHIP);
    text_panel(27, 2, 2, 36);
    text_mid(27, "ALL FIVE RELICS ARE RECOVERED. NOW", C_WHITE);
    text_mid(28, "THE FLAGSHIP COMES TO TAKE THEM BACK", C_RED);
    music_play(SONG_BOSS);
    set_state(ST_SCENE);
}

static void new_game(bool demo_)
{
    demo = demo_;
    sfx_quiet = demo;
    score = 0;
    lives = 3;
    won = 0;
    fresh = true;
    uint8_t from = demo ? rules_rand() % 5 : debug_sector;
    won = demo ? 0 : from;
    if (!demo)
        sfx_play(SFX_START, SFX_PRI_TOP);
    sector_enter(from);
    if (demo) {
        banner_off();
        text_panel(24, 1, 13, 14);
        text_mid(24, "DEMO", C_CYAN);
        set_state(ST_PLAY);
    }
}

static void play_enter(void)
{
    banner_off();
    text_rows_clear(7, 16);
    set_state(ST_PLAY);
}

void ship_lost(void)
{
    ship_there = false;
    burning = false;
    ship.vx = ship.vy = 0;      /* all is still */
    boom_at(ship.x, ship.y, PAL_FIRE, true);
    boom_at(ship.x, ship.y, PAL_ICE, false);
    spray(&ship, 14, PAL_FIRE);
    spray(&ship, 6, PAL_ICE);
    shake = 40;
    sfx_play(SFX_WRECK, SFX_PRI_TOP);
    if (!demo)
        music_stop();           /* until the next ship */
    if (lives > 0)
        lives--;
    if (!demo && lives)
        banner(BANNER_SHIP_DESTROYED, 32, 110);
    set_state(ST_DEAD);
}

static const char *const rewards[5] = {"INCREASED FIREPOWER", "INCREASED SPEED", "MAX HEALTH UP", "FASTER RECHARGE", "EXTRA LIFE"};
static const char *const relics[5] = {"THE SEAL", "THE CROWN", "THE CHALICE", "THE STAR", "THE IDOL"};

void boss_beaten(void)
{
    if (demo) {
        set_state(ST_DEAD);
        return;
    }
    burning = false;
    if (sector < 5) {
        won = sector + 1;
        banner(BANNER_SECTOR_CLEAR, 32, BANNER_STAY);
        text_panel(8, 4, 8, 24);
        text_mid(8, relics[sector], C_YELLOW);
        text_mid(9, "IS RECOVERED", C_WHITE);
        text_mid(11, rewards[sector], C_GREEN);
        bonus = easy || sector == 2 ? 100 : 50;
        if (sector == 4 && lives < 4) {
            lives++;
            sfx_play(SFX_EXTRA, SFX_PRI_EVENT);
        }
    }
    set_state(ST_CLEAR);
}

/* ---------------------------------------------------------------- the end */

static const char *rank(void)
{
    return score >= 10000 ? "ACE" : score >= 5000 ? "COMMANDER" : score >= 2500 ? "CAPTAIN" : score >= 1000 ? "PILOT" : "CADET";
}

static void result(uint8_t row)
{
    text_put(row, 11, "SCORE", C_GREY);
    text_score(row, 23, score, C_YELLOW);
    text_put(row + 1, 11, "RANK", C_GREY);
    text_put(row + 1, 29 - (uint8_t)strlen(rank()), rank(), C_CYAN);
}

static void over_enter(void)
{
    banner(BANNER_GAME_OVER, 48, BANNER_STAY);
    text_panel(11, 6, 8, 24);
    text_mid(11, "YOUR FATE AWAITS", C_RED);
    text_put(13, 11, "SECTOR", C_GREY);
    text_num(13, 23, sector + 1, 1, ' ', C_WHITE);
    text_put(13, 25, "OF 6", C_GREY);
    result(15);
    music_stop();
    set_state(ST_OVER);
}

static void victory_enter(void)
{
    text_clear();
    banner_off();
    gfx_painting(PIC_ACTION);
    circling = 5;
    banner(BANNER_VICTORY, 6, BANNER_STAY);
    text_panel(5, 2, 7, 26);
    text_mid(5, "THE RELICS ARE RECOVERED", C_YELLOW);
    text_mid(6, "THE GALAXY IS SAFE", C_WHITE);
    text_panel(25, 4, 8, 24);
    result(25);
    text_mid(28, "THANKS FOR PLAYING", C_GREEN);
    music_play(title_song);
    set_state(ST_VICTORY);
}

static void show_name(void)
{
    save_t *t = &saved[easy];
    for (uint8_t i = 0; i < SCORES; i++) {
        text_num(12 + i, 11, i + 1, 1, ' ', C_GREY);
        for (uint8_t k = 0; k < 3; k++)
            text_char(12 + i, 14 + k, t->name[i][k] ? t->name[i][k] : ' ', i != place_ ? C_WHITE : k == letter && (st_t & 16) ? C_RED : C_CYAN);
        text_score(12 + i, 22, t->score[i], i == place_ ? C_YELLOW : C_WHITE);
    }
}

/* A place in the table, or back to the title */
static void entry_enter(void)
{
    save_t *t = &saved[easy];
    for (place_ = 0; place_ < SCORES; place_++)
        if (score > t->score[place_])
            break;
    if (place_ == SCORES || score == 0) {
        title_enter();
        return;
    }
    for (uint8_t i = SCORES - 1; i > place_; i--) {
        t->score[i] = t->score[i - 1];
        memcpy(t->name[i], t->name[i - 1], 4);
    }
    t->score[place_] = score;
    memcpy(t->name[place_], "AAA", 4);
    letter = 0;
    circling = 0;
    text_rows_clear(3, 24);
    text_panel(12, 7, 8, 24);
    text_mid(18, "TURN, THEN FIRE", C_GREY);
    banner(BANNER_NEW_HIGH_SCORE, 48, BANNER_STAY);
    music_play(title_song);
    set_state(ST_ENTRY);
    show_name();
}

static void entry_step(void)
{
    char *c = &saved[easy].name[place_][letter];
    static uint8_t again;
    if (held(IN_UP | IN_DOWN | IN_LEFT | IN_RIGHT)) {
        if (!again) {
            again = pressed(IN_UP | IN_DOWN | IN_LEFT | IN_RIGHT) ? 16 : 6;
            if (held(IN_UP | IN_RIGHT))
                *c = *c == 'Z' ? ' ' : *c == ' ' ? 'A' : (char)(*c + 1);
            else
                *c = *c == 'A' ? ' ' : *c == ' ' ? 'Z' : (char)(*c - 1);
            sfx_play(SFX_TALLY, SFX_PRI_LOW);
        }
        again--;
    } else {
        again = 0;
    }
    if (go()) {
        sfx_play(SFX_SELECT, SFX_PRI_HIT);
        if (++letter == 3) {
            save_store();
            title_enter();
            return;
        }
    }
    if ((st_t & 7) == 0 || again)
        show_name();
}

/* ---------------------------------------------------------------- a step */

static void pause_text(void)
{
    menu_row(20, 13, "RESUME", !second);
    menu_row(21, 13, "TITLE SCREEN", second);
}

static void pause_enter(void)
{
    banner(BANNER_PAUSED, 32, BANNER_STAY);
    text_panel(20, 2, 11, 18);
    second = false;
    pause_text();
    music_pause(true);
    set_state(ST_PAUSE);
}

/* Back to the monitor, or a launcher */
static void quit(void)
{
    sfx_engine(false);
    music_stop();
    exit(0);
}

/* On the title and over the scores. True if a game has begun */
static bool title_menu(void)
{
    rules_rand();               /* no two games are alike */
    if (go()) {
        if (second)
            quit();
        new_game(false);
        return true;
    }
    if (launched && pressed(IN_UP | IN_DOWN))
        second = !second;
    else if (launched && pressed(IN_BACK))  /* it only points there: nobody leaves by accident */
        second = true;
    else if (pressed(IN_LEFT | IN_RIGHT))
        easy ^= 1;
    else
        return false;
    sfx_play(SFX_SELECT, SFX_PRI_HIT);
    title_text();
    st_t = 0;
    return false;
}

void game_step(void)
{
    if (st_t < 60000)
        st_t++;
    if (debug_bot && (state == ST_PLAY || state == ST_READY || state == ST_CLEAR || state == ST_SCENE))
        input_pretend(state == ST_PLAY ? bot() : st_t > 60 ? IN_FIRE : 0);
    switch (state) {
    case ST_TITLE:
        if (!title_menu() && st_t > 600)
            scores_enter();
        break;
    case ST_SCORES:
        if (!title_menu() && st_t > 480)
            new_game(true);
        break;
    case ST_READY:
        rules_wait();
        space_move();
        if (go()) {
            sfx_play(SFX_SELECT, SFX_PRI_HIT);
            play_enter();
        }
        break;
    case ST_PLAY:
        if (demo) {
            if (go() || pressed(IN_BACK) || st_t > 1500) {
                title_enter();
                break;
            }
            input_pretend(bot());
        } else if (pressed(IN_START)) {
            pause_enter();
            break;
        }
        play_step();
        break;
    case ST_DEAD:
        if (demo && go()) {
            title_enter();
            break;
        }
        space_move();
        if (st_t > 130) {
            if (demo)
                title_enter();
            else if (lives) {
                R.player_shield = 100;
                rules_restart();
                ready_enter();
            }
            else
                over_enter();
        }
        break;
    case ST_CLEAR:
        ship_drift();
        space_move();
        if (bonus && (st_t & 1)) { /* the shield fills */
            bonus--;
            if (R.player_shield < 100) {
                R.player_shield++;
                if ((R.player_shield & 7) == 0)
                    sfx_play(SFX_TALLY, SFX_PRI_LOW);
            }
        }
        if (sector == 5) {
            if (st_t > 100)
                victory_enter();
        } else if (st_t > 480 || (st_t > 90 && go())) {
            R.player_shield = R.player_shield + bonus > 100 ? 100 : R.player_shield + bonus;
            bonus = 0;
            banner_off();
            if (sector == 4)
                scene_enter();
            else
                sector_enter(sector + 1);
        }
        break;
    case ST_SCENE:
        if (st_t > 60 && go()) {
            sfx_play(SFX_START, SFX_PRI_TOP);
            sector_enter(5);
        }
        break;
    case ST_OVER:
        space_move();
        if ((st_t & 15) == 0) {  /* what's left of us, burning */
            body_t b = ship;
            b.x += (uint16_t)PX((int16_t)(rnd() & 63) - 32);
            b.y += (uint16_t)PX((int16_t)(rnd() & 63) - 32);
            spray(&b, 2, rnd() & 1 ? PAL_FIRE : PAL_ICE);
        }
        if ((st_t > 60 && go()) || st_t > 1200)
            entry_enter();
        break;
    case ST_ENTRY:
        entry_step();
        break;
    case ST_VICTORY:
        if (st_t > 120 && go())
            entry_enter();
        break;
    case ST_PAUSE:
        if (pressed(IN_UP | IN_DOWN)) {
            second = !second;
            pause_text();
            sfx_play(SFX_SELECT, SFX_PRI_HIT);
        } else if (pressed(IN_START | IN_BACK) || (pressed(IN_FIRE) && !second)) {
            music_pause(false);
            play_enter();
        } else if (pressed(IN_FIRE)) {
            music_pause(false);
            title_enter();
        }
        break;
    }
    sfx_engine(state == ST_PLAY && burning);
}
