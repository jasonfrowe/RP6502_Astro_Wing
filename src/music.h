#ifndef MUSIC_H
#define MUSIC_H

#include <stdbool.h>
#include <stdint.h>

enum { SONG_1, SONG_2, SONG_3, SONG_BOSS, SONG_NONE = 255 }; /* as the 7800 game has them */

void music_init(void);
void music_play(uint8_t song); /* nothing, if it's playing already */
void music_stop(void);
void music_pause(bool on);
void music_update(uint8_t frames);

#endif
