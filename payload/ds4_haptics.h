/* SPDX-License-Identifier: GPL-3.0-or-later */
/* DualShock 4 rumble: from a game's haptic audio to two motor values.
 * Supervisor side, optional. The figures come from haptic_tap_game.h.
 *
 * A DualShock 4 has two motors with an unbalanced weight: a large one on the
 * left and a small one on the right. They have a speed and nothing else, so
 * neither the texture nor the pitch of a haptic effect can be played. What
 * can be kept is when something happens, how strong it is and on which side.
 *
 * A DualSense plays fine textures, such as the road in a car, softly in the
 * background, and that all the time. A motor cannot: even a slow one is easy to
 * feel. In GTA VI at the wheel that made a steady rumble in which hits were
 * lost, at every strength. So:
 *  - What lasts fades to 30 % of its level within a second or so. A hit does
 *    not, and stands out.
 *  - What would need next to no speed is left out. So a lower strength also
 *    means that the motors run for less of the time.
 *  - A motor takes a while to get to its speed, about 70 ms are assumed here.
 *    While it is behind it gets a little more, and less while it is ahead.
 * The speed is in proportion to the level. How strong a speed feels is only
 * known from the motor test of ds4_rumble.h, with one DualShock 4: every value
 * from 5 on was felt with either motor, and the small one was felt to be weaker
 * than the large one at the same value. The least value used is 25; with it GTA
 * VI felt right at strength 25. (The pad's own motion sensor was tried as a
 * measure. What it told did not grow with the value.)
 *
 * CREDIT. From Raid-evel, who tried them at a console (branch
 * ds4-rumble-0.3.0, commits 696b2ea and 1034ddf, GPL-3.0-or-later): lows to
 * the large motor and highs to the small one, the gate, and one-sided effects on
 * that side's motor. Different here: the rules above, and the stronger side
 * counts, not the mean of both, in which opposite phases cancel.
 *
 * The length of a block is not only measured but also proved from outside
 * before the game's side reads that much.
 *
 * No console calls in here, so tests/checks/check_ds4_haptics.py can run all of
 * it on a computer. */
#ifndef POORDS4_DS4_HAPTICS_H
#define POORDS4_DS4_HAPTICS_H

#include "haptic_tap_game.h"

#include <string.h>

#define HAP_GATE        2949    /* 9 % of full scale: below it nothing moves */
#define HAP_START       25      /* the least value; felt with either motor */
#define HAP_LAG         19      /* of 256, each entry of 5.33 ms: how a motor follows */
#define HAP_HOLD        9       /* entries: a peak counts for 48 ms, also half a slow wave */
#define HAP_FADE        874     /* of 65536, each entry: 400 ms until a level counts as lasting */
#define HAP_KEPT        30      /* percent of a lasting level that stay */
#define HAP_PUSH        7864    /* of 65535, 12 %: the most that a motor gets on top */
#define HAP_LEAST       655     /* 1 %: from here on a motor turns, */
#define HAP_LEAST_ON    459     /* and until here it goes on */
#define HAP_PLAIN       2u      /* ordinary vibration: GTA VI seldom asks for more than a quarter */
#define HAP_OTHER_SIDE  1638    /* 5 % */
#define HAP_SILENT_MS   60u     /* and the length of a block: the game stopped */
#define HAP_WINDOW_MS   1000u   /* counts blocks for so long */
#define HAP_PROOFS      4u      /* good copies needed for a length */
#define HAP_ODD_MAX     8u      /* entries that were no audio before it is given up */
#define HAP_BAD_MAX     200u    /* copies that failed before it is given up */

#define HAP_LEVELS      6u      /* classes of the log, by hap_class */

enum { HAP_LOW, HAP_HIGH, HAP_LEFT, HAP_RIGHT, HAP_PEAKS };

typedef struct {
    int32_t speed;              /* about how fast it turns, 65535 = most */
    int32_t lasting;            /* the level that it has got used to */
    int on;
} HapMotor;

typedef struct {
    uint32_t handle;            /* the game's port, 0: none yet */
    uint32_t blocks, head;      /* the last ones seen */
    uint64_t block_at;
    /* the length of a block */
    uint32_t frames;            /* what the game's side was told */
    uint64_t window_at;
    uint32_t window_blocks, measured, wanted;
    unsigned proofs, bad;
    int given_up;
    /* the motors */
    HapMotor motor[2];          /* large, small */
    uint16_t peak[HAP_HOLD][HAP_PEAKS];
    unsigned peak_at;
    int both, values[2];
    uint32_t strongest, recent; /* sample, since the session began and since the last log line */
    uint32_t levels[HAP_LEVELS];        /* entries of each class since then */
    uint64_t band_sum[2], value_sum[2]; /* lows and highs, and the motor values, of all these entries */
} HapPort;

static uint32_t
hap_root(uint32_t value)
{
    uint32_t result = 0, bit = UINT32_C(1) << 30;
    for (; bit; bit >>= 2) {
        if (value >= result + bit) {
            value -= result + bit;
            result = (result >> 1) + bit;
        } else {
            result >>= 1;
        }
    }
    return result;
}

/* The level of a sample, 0 to 65535: how much of it is above the gate. */
static uint32_t
hap_level(uint32_t sample)
{
    return sample <= HAP_GATE ? 0 : (sample - HAP_GATE) * 65535u / (32767u - HAP_GATE);
}

/* A speed as a motor value. */
static int
hap_value(uint32_t speed)
{
    return speed ? HAP_START + (int)(speed * (255u - HAP_START) / 65535u) : 0;
}

/* One entry for one motor: what to write. percent: the strength setting. */
static int
hap_motor(HapMotor *m, uint32_t level, unsigned percent)
{
    int32_t now = (int32_t)level;
    m->lasting += (int32_t)((int64_t)(now - m->lasting) * HAP_FADE / 65536);
    int32_t kept = now * HAP_KEPT / 100, fresh = now - m->lasting * (100 - HAP_KEPT) / 100;
    int32_t target = (fresh > kept ? fresh : kept) * (int32_t)percent / 100;
    m->on = target >= (m->on ? HAP_LEAST_ON : HAP_LEAST);
    int32_t drive = 0;
    if (m->on) {
        int32_t behind = target - m->speed;
        drive = target + (behind > HAP_PUSH ? HAP_PUSH : behind);
        drive = drive < 1 ? 1 : drive > 65535 ? 65535 : drive;
    }
    m->speed += (drive - m->speed) * HAP_LAG / 256;
    return hap_value((uint32_t)drive);
}

/* A game's ordinary vibration at the same strength setting. Nothing is left
 * out: a game asks for it on purpose and for a short time. */
static uint8_t
hap_plain(uint8_t value, unsigned percent)
{
    uint32_t speed = value * 257u * HAP_PLAIN;
    speed = (speed > 65535u ? 65535u : speed) * percent / 100u;
    return (uint8_t)hap_value(speed);
}

/* The class of a sample for the log: up to 3, 9, 20, 40, 70 and 100 %. */
static unsigned
hap_class(uint32_t sample)
{
    uint32_t percent = sample * 100u / 32767u;
    return percent < 3u ? 0 : sample <= HAP_GATE ? 1u : percent < 20u ? 2u :
           percent < 40u ? 3u : percent < 70u ? 4u : 5u;
}

static void
hap_rest(HapPort *p)
{
    memset(p->motor, 0, sizeof p->motor);
    memset(p->peak, 0, sizeof p->peak);
    p->both = 0;
    p->values[0] = p->values[1] = 0;
}

/* One reading of a port. now in ms. The motor values are in p->values. */
static void
hap_convert(HapPort *p, const PoorDS4HapticPort *port, uint64_t now, unsigned percent)
{
    uint32_t head = port->head, fresh = head - p->head;
    int value[2] = {0, 0};
    if (now - p->block_at > HAP_SILENT_MS + p->frames / 48u) {
        p->head = head;
        hap_rest(p);
        return;
    }
    if (!fresh)
        return;                 /* as before */
    if (fresh > POORDS4_HAPTIC_RING - 2u)       /* the oldest may be written just now */
        fresh = POORDS4_HAPTIC_RING - 2u;
    for (uint32_t at = head - fresh; at != head; ++at) {
        const volatile PoorDS4HapticLevel *entry = &port->ring[at % POORDS4_HAPTIC_RING];
        uint32_t low[2] = {entry->low[0], entry->low[1]}, high[2] = {entry->high[0], entry->high[1]};
        uint32_t peak[HAP_PEAKS] = {0};
        uint16_t *now_peak = p->peak[p->peak_at];
        uint32_t most = 0;
        for (unsigned i = 0; i < 2; ++i) {
            /* The two bands of one tone are a quarter turn apart. */
            uint32_t all = hap_root(low[i] * low[i] + high[i] * high[i]);
            all = all > 32767u ? 32767u : all;
            most = all > most ? all : most;
            now_peak[HAP_LEFT + i] = (uint16_t)all;
        }
        now_peak[HAP_LOW] = (uint16_t)(low[0] > low[1] ? low[0] : low[1]);
        now_peak[HAP_HIGH] = (uint16_t)(high[0] > high[1] ? high[0] : high[1]);
        if (most > p->strongest)
            p->strongest = most;
        if (most > p->recent)
            p->recent = most;
        p->levels[hap_class(most)]++;
        p->band_sum[0] += now_peak[HAP_LOW];
        p->band_sum[1] += now_peak[HAP_HIGH];
        p->peak_at = (p->peak_at + 1u) % HAP_HOLD;
        for (unsigned i = 0; i < HAP_HOLD; ++i)
            for (unsigned k = 0; k < HAP_PEAKS; ++k)
                if (p->peak[i][k] > peak[k])
                    peak[k] = p->peak[i][k];
        uint32_t left = peak[HAP_LEFT], right = peak[HAP_RIGHT];
        int only = left > HAP_GATE && right * 4u <= left && right <= HAP_OTHER_SIDE ? 1 :
                   right > HAP_GATE && left * 4u <= right && left <= HAP_OTHER_SIDE ? 2 : 0;
        /* What has been on both sides stays so until it is over: when a shot
         * dies away, one side falls first. */
        if (left <= HAP_GATE && right <= HAP_GATE)
            p->both = 0;
        else if (!only)
            p->both = 1;
        uint32_t large = peak[HAP_LOW], small = peak[HAP_HIGH];
        if (only && !p->both) {
            large = only == 1 ? left : 0;
            small = only == 2 ? right : 0;
        }
        int l = hap_motor(&p->motor[0], hap_level(large), percent);
        int s = hap_motor(&p->motor[1], hap_level(small), percent);
        p->value_sum[0] += (unsigned)l;
        p->value_sum[1] += (unsigned)s;
        if (l > value[0])
            value[0] = l;
        if (s > value[1])
            value[1] = s;
    }
    p->head = head;
    p->values[0] = value[0];
    p->values[1] = value[1];
}

/* What the game's side may read of a block, 0 to 2048 frames. Called with
 * every reading, before hap_convert. When it returns a number, a copy of so
 * many frames of the last block is needed; give the result to hap_proof.
 *
 * Every block has at least 256 frames, so that much is read as soon as it is
 * proved. How many there really are follows from how often blocks come. */
static uint32_t
hap_length(HapPort *p, const PoorDS4HapticPort *port, uint64_t now)
{
    if (p->handle != port->port) {      /* new, or the session began again */
        *p = (HapPort){.handle = port->port, .blocks = port->blocks, .head = port->head,
                       .frames = port->frames, .wanted = POORDS4_HAPTIC_FRAMES,
                       .window_at = now, .window_blocks = port->blocks,
                       .block_at = now};
        return 0;
    }
    if (port->odd > HAP_ODD_MAX || p->bad > HAP_BAD_MAX)
        p->given_up = 1;
    if (p->given_up) {
        p->frames = 0;
        return 0;
    }
    if (port->blocks == p->blocks) {
        if (now - p->block_at > HAP_SILENT_MS + p->frames / 48u) {      /* a pause is no measure */
            p->window_at = now;
            p->window_blocks = port->blocks;
            p->measured = 0;
        }
        return 0;
    }
    p->blocks = port->blocks;
    p->block_at = now;
    uint64_t time = now - p->window_at;
    uint32_t count = port->blocks - p->window_blocks;
    /* More sound than time has passed: the blocks are shorter. */
    if (p->frames > POORDS4_HAPTIC_FRAMES && count > 2u &&
        (uint64_t)(count - 2u) * p->frames > (time + 100u) * 53u) {
        p->frames = p->wanted = POORDS4_HAPTIC_FRAMES;
        p->measured = 0;
        p->proofs = 0;
        p->window_at = now;
        p->window_blocks = port->blocks;
        return 0;
    }
    if (time >= HAP_WINDOW_MS) {
        uint32_t frames = (uint32_t)(time * 48u / count);
        uint32_t near = (frames + POORDS4_HAPTIC_FRAMES / 2u) / POORDS4_HAPTIC_FRAMES * POORDS4_HAPTIC_FRAMES;
        uint32_t off = frames > near ? frames - near : near - frames;
        if (!near || near > POORDS4_HAPTIC_FRAMES_MAX || off * 25u > near)      /* 4 % */
            near = 0;
        if (near && near == p->measured && near != p->wanted) {     /* twice the same */
            p->wanted = near;
            p->proofs = 0;
        }
        p->measured = near;
        p->window_at = now;
        p->window_blocks = port->blocks;
    }
    return p->wanted != p->frames ? p->wanted : 0;
}

/* samples: the copy that hap_length asked for, NULL when it failed. */
static void
hap_proof(HapPort *p, const uint32_t *samples)
{
    uint32_t odd = 0;
    for (uint32_t i = 0; samples && i < p->wanted * 2u; ++i)
        (void)poords4_haptic_sample(samples[i], &odd);
    if (!samples || odd) {
        p->proofs = 0;
        p->bad++;
    } else if (++p->proofs >= HAP_PROOFS) {
        p->frames = p->wanted;
        p->proofs = 0;
        p->bad = 0;
    }
}
#endif
