#ifndef MUSIC_H
#define MUSIC_H

#include <stdbool.h>
#include <stdint.h>

enum { SONG_TITLE, SONG_PICKET, SONG_PATROL, SONG_BELT, SONG_BOSS, SONG_OVER, SONG_CLEAR, SONG_VICTORY, SONG_NONE = 255 };

void music_init(void);
void music_play(uint8_t song); /* nothing, if it's playing already */
void music_play_once(uint8_t song);
void music_stop(void);
void music_pause(bool on);
void music_update(uint8_t frames);

#endif
