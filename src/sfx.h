#ifndef SFX_H
#define SFX_H

#include <stdbool.h>
#include <stdint.h>
#include "gen/sfx_ids.h"

/* Priorities within a lane (gen/sfx_ids.h), and among the samples: a lower one never cuts
 * off a higher one. */
#define SFX_PRI_LOW   1
#define SFX_PRI_HIT   3
#define SFX_PRI_EVENT 4
#define SFX_PRI_TOP   5

extern bool sfx_quiet; /* the demo makes no sound */
void sfx_init(void);
void sfx_stop_pcm(void); /* before a long load, or it starves */
void sfx_engine(bool on);  /* once a frame */
void sfx_at(uint8_t id, uint8_t priority, int8_t pan); /* -60 left to 60 right; the samples are always in the middle */
void sfx_play(uint8_t id, uint8_t priority);
void sfx_update(void);

#endif /* SFX_H */
