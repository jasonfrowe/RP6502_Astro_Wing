#ifndef INPUT_H
#define INPUT_H

#include <stdbool.h>
#include <stdint.h>

/* From a gamepad or the keyboard */
enum { IN_UP = 1, IN_DOWN = 2, IN_LEFT = 4, IN_RIGHT = 8, IN_FIRE = 16, IN_THRUST = 32, IN_START = 64, IN_QUIT = 128 };

void input_init(void);
void input_update(void);     /* once a step */
void input_pretend(uint8_t what); /* for this step: the demo's pilot */
bool held(uint8_t what);
bool pressed(uint8_t what);  /* down in this step and not the last */

#endif
