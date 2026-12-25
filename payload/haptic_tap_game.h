/* SPDX-License-Identifier: GPL-3.0-or-later */
/* DualShock 4 rumble: the part that runs inside the game. Optional.
 *
 * Many PS5 games do not call scePadSetVibration for their effects. They play
 * haptic audio for the DualSense: a stereo stream of 32-bit floats at 48 kHz
 * on a sceAudioOut2 port of type 6, one channel for each side. This measures
 * how strong that stream is, block by block, and leaves the figures for the
 * supervisor, which turns them into two motor values (ds4_haptics.h).
 *
 * CREDIT. Hooking sceAudioOut2PortSetAttributes, the meaning of its
 * arguments, the integer conversion of the samples and the split at 160 Hz
 * are Raid-evel's (branch ds4-rumble-0.3.0, commit 696b2ea, GPL-3.0-or-later).
 * The split follows an idea by HamsterCL in KytyPS5 pull request 1397.
 *
 * Some games ask first whether the pad has haptics, and send silence when it
 * has none: GTA VI does, by what sceAudioOut2PortGetState says about that port
 * (read from the game by hadobedo, NOTES.md of FruityMusic). While a DualShock
 * 4 is served, the answer is changed to what a DualSense would give.
 *
 * Different here:
 *  - Only measuring happens in the game. The shaping is in the supervisor,
 *    where a mistake cannot stop a game.
 *  - Not one sample is read before the supervisor has looked at a block from
 *    outside: that all of it can be read, and that it holds floats. Until
 *    then blocks are only counted. A block is 256 to 2048 frames, a multiple
 *    of 256, and the call does not tell which.
 *  - Every port has its own state, and left and right are measured apart.
 *
 * This is copied into the game with the pad callbacks and must stay position
 * independent: integers only, no tables, no calls, no globals. Without the
 * barrier in poords4_haptic_more, clang joins left and right into vector code
 * whose constants are not copied. tools/check_copied_code.py --kind game
 * checks the final machine code.
 */
#ifndef POORDS4_HAPTIC_TAP_GAME_H
#define POORDS4_HAPTIC_TAP_GAME_H

#include <stdint.h>
#include <sys/types.h>

#define POORDS4_HAPTIC_MAGIC  UINT32_C(0x33504148) /* "HAP3" */
#define POORDS4_HAPTIC_PORTS  4u
#define POORDS4_HAPTIC_RING   32u   /* entries of 256 frames, 5.33 ms each */
#define POORDS4_HAPTIC_FRAMES 256u
#define POORDS4_HAPTIC_FRAMES_MAX 2048u
#define POORDS4_HAPTIC_SPLIT  679   /* 1 - exp(-2 pi 160 / 48000), * 32768 */

/* The strongest samples of 256 frames, 32767 = full scale. */
typedef struct { uint16_t low[2], high[2]; } PoorDS4HapticLevel;     /* left, right */

/* The game's audio thread writes everything but frames. */
typedef struct {
    volatile uint32_t port;     /* the game's handle for it, 0: not used */
    volatile uint32_t frames;   /* set by the supervisor: read that many of a block, 0: none */
    volatile uint64_t block;    /* where the last block was */
    volatile uint32_t blocks;   /* how many there were */
    volatile uint32_t head;     /* entries written so far */
    volatile uint32_t odd;      /* entries with samples that cannot be audio */
    volatile int32_t split[2];  /* low pass, sample * 256 */
    uint32_t reserved;
    volatile PoorDS4HapticLevel ring[POORDS4_HAPTIC_RING];
} PoorDS4HapticPort;

typedef struct {
    uint32_t magic, hooks;      /* import slots redirected */
    intptr_t fp_set_attributes; /* Sony's functions */
    intptr_t fp_get_state;
    uint32_t state_hooks;       /* import slots redirected for the second one */
    volatile uint32_t connect;  /* set by the supervisor: say that the pad has haptics */
    volatile uint32_t asked, changed;   /* questions about such a port, and answers changed */
    volatile uint32_t said[2];  /* what the console answered last */
    volatile int32_t said_result;
    uint32_t reserved;
    PoorDS4HapticPort port[POORDS4_HAPTIC_PORTS];
} PoorDS4HapticTap;

/* The state of a port, as far as it is used here: 16 bits output, 8 bits
 * number of channels, 8 unused; 16 bits volume, 16 bits a counter. Output 4 is
 * the controller. */
#define POORDS4_HAPTIC_OUTPUT 4u

/* The supervisor's access to it, in wireless_ds4.c. Call enable before a game
 * is served; without it the import is left alone. The others return 0 when
 * they worked: read the whole of it, set frames of one port, set connect, and
 * copy a piece of the game's memory, which fails when any of it is not there. */
void wireless_ds4_haptic_enable(int on);
int wireless_ds4_haptic_read(pid_t pid, intptr_t args, PoorDS4HapticTap *out);
int wireless_ds4_haptic_frames(pid_t pid, intptr_t args, unsigned port, uint32_t frames);
int wireless_ds4_haptic_connect(pid_t pid, intptr_t args, uint32_t connect);
int wireless_ds4_haptic_copy(pid_t pid, intptr_t args, uint64_t from, void *to, size_t size);

/* The bits of a 32-bit float as a sample, 1.0 = 32768, at most 32767. *odd is
 * set for 8.0 and more, infinities and NaN. */
static __attribute__((always_inline)) inline int32_t
poords4_haptic_sample(uint32_t bits, uint32_t *odd)
{
    uint32_t exponent = (bits >> 23) & 0xFFu;
    uint32_t mantissa = (bits & UINT32_C(0x7FFFFF)) | UINT32_C(0x800000);
    uint32_t level = 0;
    if (exponent >= 130u)
        *odd = 1;
    else if (exponent > 126u)
        level = 32767u;
    else if (exponent > 111u)
        level = mantissa >> (135u - exponent);
    return (bits >> 31) ? -(int32_t)level : (int32_t)level;
}

static __attribute__((always_inline)) inline uint32_t
poords4_haptic_more(uint32_t peak, int32_t sample)
{
    uint32_t level = sample < 0 ? (uint32_t)-sample : (uint32_t)sample;
    __asm__ volatile("" : "+r"(level));
    if (level > 32767u)
        level = 32767u;
    return level > peak ? level : peak;
}

/* A block that the game is about to play on this port. Only reads it. */
static __attribute__((always_inline)) inline void
poords4_haptic_block(PoorDS4HapticPort *port, const volatile uint32_t *samples)
{
    uint32_t frames = port->frames;
    port->block = (uint64_t)(uintptr_t)samples;
    if (frames && frames <= POORDS4_HAPTIC_FRAMES_MAX && !(frames % POORDS4_HAPTIC_FRAMES)) {
        for (uint32_t at = 0; at < frames; at += POORDS4_HAPTIC_FRAMES) {
            uint32_t low[2], high[2], odd = 0, head = port->head;
            int32_t split[2];
            low[0] = 0; low[1] = 0; high[0] = 0; high[1] = 0;
            split[0] = port->split[0]; split[1] = port->split[1];
            for (uint32_t i = 0; i < POORDS4_HAPTIC_FRAMES; ++i) {
                for (uint32_t side = 0; side < 2u; ++side) {
                    int32_t sample = poords4_haptic_sample(samples[2u * (at + i) + side], &odd);
                    split[side] += (int32_t)(((int64_t)(sample * 256 - split[side]) * POORDS4_HAPTIC_SPLIT) >> 15);
                    int32_t deep = split[side] / 256;
                    low[side] = poords4_haptic_more(low[side], deep);
                    high[side] = poords4_haptic_more(high[side], sample - deep);
                }
            }
            if (odd) {              /* not audio: count it as silence */
                low[0] = 0; low[1] = 0; high[0] = 0; high[1] = 0;
                split[0] = 0; split[1] = 0;
                port->odd = port->odd + 1u;
            }
            port->split[0] = split[0]; port->split[1] = split[1];
            volatile PoorDS4HapticLevel *entry = &port->ring[head % POORDS4_HAPTIC_RING];
            entry->low[0] = (uint16_t)low[0]; entry->low[1] = (uint16_t)low[1];
            entry->high[0] = (uint16_t)high[0]; entry->high[1] = (uint16_t)high[1];
            __atomic_store_n(&port->head, head + 1u, __ATOMIC_RELEASE);
        }
    }
    __atomic_store_n(&port->blocks, port->blocks + 1u, __ATOMIC_RELEASE);
}

/* The state of a port. A new one takes a free place. */
static __attribute__((always_inline)) inline PoorDS4HapticPort *
poords4_haptic_port(PoorDS4HapticTap *tap, uint32_t handle)
{
    for (uint32_t i = 0; i < POORDS4_HAPTIC_PORTS; ++i) {
        PoorDS4HapticPort *port = &tap->port[i];
        uint32_t taken = __atomic_load_n(&port->port, __ATOMIC_ACQUIRE);
        if (!taken && __atomic_compare_exchange_n(&port->port, &taken, handle, 0,
                                                  __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
            return port;
        if (taken == handle)
            return port;
    }
    return 0;
}

/* sceAudioOut2PortSetAttributes(port, list, count). An entry of the list is
 * 24 bytes: id, padding, pointer to the value, size of the value. Entry id 0
 * is the sound: its value is the address of the block. A handle is
 * type << 16 | number, and type 6 is the pad's haptics. */
static __attribute__((always_inline)) inline void
poords4_haptic_call(PoorDS4HapticTap *tap, uint32_t handle, uint64_t list, uint32_t count)
{
    typedef struct { uint32_t id, reserved; uint64_t value, size; } Entry;
    const uint64_t lowest = 0x10000u, highest = UINT64_C(0x0000800000000000);
    if ((handle >> 16) != 6u || list < lowest || list >= highest || count > 16u)
        return;
    const volatile Entry *entry = (const volatile Entry *)(uintptr_t)list;
    for (uint32_t i = 0; i < count; ++i) {
        uint64_t value = entry[i].value;
        if (entry[i].id != 0u || entry[i].size < 8u || value < lowest || value >= highest)
            continue;
        uint64_t block = *(const volatile uint64_t *)(uintptr_t)value;
        if (block < lowest || block >= highest || (block & 3u))
            continue;
        PoorDS4HapticPort *port = poords4_haptic_port(tap, handle);
        if (port)
            poords4_haptic_block(port, (const volatile uint32_t *)(uintptr_t)block);
    }
}

/* sceAudioOut2PortGetState(port, state) has answered with result. A port of
 * the pad's haptics that nothing is connected to becomes one with a pad on it.
 * An error stays one, and so does every answer that is already good. */
static __attribute__((always_inline)) inline void
poords4_haptic_state(PoorDS4HapticTap *tap, uint32_t handle, uint64_t state, int32_t result)
{
    const uint64_t lowest = 0x10000u, highest = UINT64_C(0x0000800000000000);
    if ((handle >> 16) != 6u)
        return;
    tap->asked = tap->asked + 1u;
    tap->said_result = result;
    if (result || state < lowest || state >= highest || (state & 3u))
        return;
    volatile uint32_t *word = (volatile uint32_t *)(uintptr_t)state;
    uint32_t first = word[0], second = word[1];
    tap->said[0] = first;
    tap->said[1] = second;
    if (!tap->connect || ((first & POORDS4_HAPTIC_OUTPUT) && (first & 0xFF0000u) && (second & 0xFFFFu)))
        return;
    if (!(first & POORDS4_HAPTIC_OUTPUT))
        first = (first & 0xFFFF0000u) | POORDS4_HAPTIC_OUTPUT;
    if (!(first & 0xFF0000u))
        first |= 2u << 16;      /* left and right */
    if (!(second & 0xFFFFu))
        second |= 127u;         /* full volume */
    word[0] = first;
    word[1] = second;
    tap->changed = tap->changed + 1u;
}
#endif
