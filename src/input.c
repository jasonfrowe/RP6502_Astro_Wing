/* The controls: the keyboard, and any of the gamepads. */
#include <rp6502.h>
#include "game.h"
#include "input.h"
#include "usb_hid_keys.h"
#include "xram.h"

static uint8_t keys[32];
static gamepad_t pads;
static uint8_t now, last;

#define DPAD_CONNECTED 0x80
#define BTN0_A 0x01
#define BTN0_B 0x02
#define BTN0_X 0x08
#define BTN1_L2 0x01
#define BTN1_R2 0x02
#define BTN1_START 0x08
#define DEAD 48 /* of the stick's 127 */

static bool key(uint8_t code)
{
    return KEYBOARD_PRESSED(keys, code);
}

void input_init(void)
{
    xram0_set(XRAM_KEYBOARD, 0, sizeof(keyboard_t));
    xram0_set(XRAM_GAMEPAD, 0, sizeof(gamepad_t));
    xreg_ria_keyboard(XRAM_KEYBOARD);
    xreg_ria_gamepad(XRAM_GAMEPAD);
}

static uint8_t pad_held(const gamepad_player_t *g)
{
    if (!(g->dpad & DPAD_CONNECTED))
        return 0;
    uint8_t v = g->dpad & 15; /* up, down, left, right: as ours */
    if (g->ly < -DEAD)
        v |= IN_UP;
    if (g->ly > DEAD)
        v |= IN_DOWN;
    if (g->lx < -DEAD)
        v |= IN_LEFT;
    if (g->lx > DEAD)
        v |= IN_RIGHT;
    if (g->btn0 & BTN0_A)
        v |= IN_FIRE;
    if ((g->btn0 & BTN0_X) || (g->btn1 & (BTN1_L2 | BTN1_R2)))
        v |= IN_THRUST;
    if (g->btn1 & BTN1_START)
        v |= IN_START;
    if (g->btn0 & BTN0_B)
        v |= IN_BACK;
    return v;
}

/* Enter and Esc pause the game, and on a menu they choose and go back. A key is what it was when it went down: or the one that
 * pauses would, still held, be the one that goes on */
static uint8_t key_as(uint8_t code, uint8_t *as, uint8_t menu)
{
    if (!key(code))
        *as = 0;
    else if (!*as)
        *as = state == ST_PLAY ? IN_START : menu;
    return *as;
}

void input_update(void)
{
    static uint8_t enter, esc;
    xram0_read(keys, XRAM_KEYBOARD, sizeof(keys));
    xram0_read(&pads, XRAM_GAMEPAD, sizeof(pads));
    last = now;
    now = (key(KEY_UP) || key(KEY_W) ? IN_UP : 0) | (key(KEY_DOWN) || key(KEY_S) ? IN_DOWN : 0) | (key(KEY_LEFT) || key(KEY_A) ? IN_LEFT : 0) |
          (key(KEY_RIGHT) || key(KEY_D) ? IN_RIGHT : 0) | (key(KEY_SPACE) || key(KEY_RIGHTCTRL) || key(KEY_LEFTCTRL) ? IN_FIRE : 0) |
          (key(KEY_P) ? IN_START : 0) | (key(KEY_BACKSPACE) ? IN_BACK : 0);
    now |= key_as(KEY_ENTER, &enter, IN_FIRE) | key_as(KEY_ESC, &esc, IN_BACK);
    for (uint8_t i = 0; i < GAMEPAD_PLAYERS; i++)
        now |= pad_held(&pads.player[i]);
}

void input_pretend(uint8_t what)
{
    now = what;
}

bool held(uint8_t what)
{
    return (now & what) != 0;
}

bool pressed(uint8_t what)
{
    return (now & what) && !(last & what);
}
