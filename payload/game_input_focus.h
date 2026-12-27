/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once

#include "pad_types.h"
#include "wireless_ds4.h"

#define POORDS4_PAD_INTERCEPTED UINT32_C(0x80000000)
/* SceShellCoreUtilPowerControl, distinct from the app focus ID. */
#define POORDS4_IMPOSE_OVERLAY UINT64_C(0x04000000)

/* Supervisor only. Keep the source reader, game ABI and Sony's own input
 * (including the system menu and native DualSense) out of this filter. */
typedef struct {
    uint32_t buttons;
    uint8_t left, right, l2, r2, touch, reset_held;
    uint8_t needs_release, simulated, count, fed, await_menu_sample;
    uint32_t last_sequence;
    unsigned missed, write_failures;
    uint64_t timestamp;
} GameFocusSlot;

typedef struct {
    uint32_t app_id;
    int background, overlay, blocked;
    unsigned neutral_packets, menu_buttons;
    int writer_failed;
    int intercepted_fallback;
    GameFocusSlot slots[POORDS4_MAX_SLOTS];
} GameInputFocus;

/* The same physical report must have the same geometry in every slot. */
static inline void
normalize_ds4_sample(ScePadData *sample)
{
    ScePadData pad = *sample;
    if (pad.touchData.fingers == 0) {
        pad.touchData.touch[0].finger |= 0x80;
        pad.touchData.touch[1].finger |= 0x80;
    } else {
        for (unsigned int f = 0; f < 2; ++f) {
            if ((pad.touchData.touch[f].finger & 0x80) == 0) {
                uint32_t y = pad.touchData.touch[f].y;
                if (y < 942u) {
                    y = (y * 1080u + 471u) / 942u;
                    if (y > 1079u)
                        y = 1079u;
                    pad.touchData.touch[f].y = (uint16_t)y;
                }
            }
        }
    }
    /* DualShock 4 potentiometer resting snap: eliminate mechanical deadband drift
     * within +/- 12 of 128 so menus and sensitive controls remain rock-solid. */
    if (pad.leftStick.x >= 116 && pad.leftStick.x <= 140)
        pad.leftStick.x = 128;
    if (pad.leftStick.y >= 116 && pad.leftStick.y <= 140)
        pad.leftStick.y = 128;
    if (pad.rightStick.x >= 116 && pad.rightStick.x <= 140)
        pad.rightStick.x = 128;
    if (pad.rightStick.y >= 116 && pad.rightStick.y <= 140)
        pad.rightStick.y = 128;
    *sample = pad;
}

static inline int
focus_stick_active(uint8_t x, uint8_t y)
{
    return x < 116 || x > 140 || y < 116 || y > 140;
}

/* Keep only release masks across a reader restart. Reader counters,
 * publication state and failures belong to the old stream. */
static inline GameFocusSlot
game_focus_release_mask(const GameFocusSlot *s, int shortcut)
{
    GameFocusSlot mask = {.buttons=s->buttons, .left=s->left, .right=s->right,
                          .l2=s->l2, .r2=s->r2, .touch=s->touch,
                          .await_menu_sample=s->await_menu_sample};
    if (shortcut && s->reset_held) {
        mask.buttons |= 0xf00u;
        mask.l2 = mask.r2 = 1;
    }
    return mask;
}

/* Remember only controls held at the end of menu navigation. A held Cross
 * must not also confirm in-game. Other controls resume independently. */
static inline void
filter_returning_controls(GameFocusSlot *slot, ScePadData *pad, int blocked)
{
    if (blocked) {
        slot->buttons = pad->buttons;
        slot->left = focus_stick_active(pad->leftStick.x, pad->leftStick.y);
        slot->right = focus_stick_active(pad->rightStick.x, pad->rightStick.y);
        slot->l2 = pad->analogButtons.l2 > 0;
        slot->r2 = pad->analogButtons.r2 > 0;
        slot->touch = pad->touchData.fingers > 0;
        return;
    }
    slot->buttons &= pad->buttons;
    pad->buttons &= ~slot->buttons;
    if (slot->left) {
        slot->left = focus_stick_active(pad->leftStick.x, pad->leftStick.y);
        pad->leftStick.x = pad->leftStick.y = 128;
    }
    if (slot->right) {
        slot->right = focus_stick_active(pad->rightStick.x, pad->rightStick.y);
        pad->rightStick.x = pad->rightStick.y = 128;
    }
    if (slot->l2) {
        slot->l2 = pad->analogButtons.l2 > 0;
        pad->analogButtons.l2 = 0;
    }
    if (slot->r2) {
        slot->r2 = pad->analogButtons.r2 > 0;
        pad->analogButtons.r2 = 0;
    }
    if (slot->touch) {
        slot->touch = pad->touchData.fingers > 0;
        pad->touchData = (ScePadTouchData){0};
        pad->touchData.touch[0].finger = pad->touchData.touch[1].finger = 0x80;
    }
}
