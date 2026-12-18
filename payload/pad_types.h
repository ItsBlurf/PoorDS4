/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once

#include <stdint.h>

typedef struct {
    uint16_t x;
    uint16_t y;
    uint8_t finger;
    uint8_t reserved[3];
} ScePadTouch;

typedef struct {
    uint8_t fingers;
    uint8_t reserved0[3];
    uint32_t reserved1;
    ScePadTouch touch[2];
} ScePadTouchData;

typedef struct {
    uint32_t buttons;
    struct { uint8_t x; uint8_t y; } leftStick;
    struct { uint8_t x; uint8_t y; } rightStick;
    struct { uint8_t l2; uint8_t r2; } analogButtons;
    uint16_t reserved0;
    struct { float x, y, z, w; } quat;
    struct { float x, y, z; } velocity;
    struct { float x, y, z; } acceleration;
    ScePadTouchData touchData;
    uint8_t connected;
    uint8_t reserved1[3];
    uint64_t timestamp;
    uint8_t extension[16];
    uint8_t count;
    uint8_t reserved2[15];
} ScePadData;

/* Local to one reader lifetime. Arm only after a release so a held gesture
 * cannot restart every new reader. Count source reports, never game polls. */
typedef struct {
    uint64_t timestamp;
    uint16_t ticks;
    uint8_t armed;
} PoorDS4ResetHold;

static __attribute__((always_inline)) inline int
poords4_reset_held(const ScePadData *pad)
{
    return (pad->buttons & 0xc00u) == 0xc00u &&
        ((pad->buttons & 0x100u) || pad->analogButtons.l2 >= 32) &&
        ((pad->buttons & 0x200u) || pad->analogButtons.r2 >= 32);
}

static __attribute__((always_inline)) inline int
poords4_reset_sample(PoorDS4ResetHold *hold, const ScePadData *pad)
{
    if (!pad->connected || (pad->buttons & UINT32_C(0x80000000))) {
        hold->ticks = 0;
        hold->armed = 0;
        return 0;
    }
    if (pad->timestamp && hold->timestamp == pad->timestamp) return 0;
    hold->timestamp = pad->timestamp;
    if (!poords4_reset_held(pad)) {
        hold->armed = 1;
        if (hold->ticks) --hold->ticks;
    } else if (hold->armed && ++hold->ticks >= 45u) {
        hold->armed = 0;
        hold->ticks = 0;
        return 1;
    }
    return 0;
}
