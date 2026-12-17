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
    uint8_t left, right, l2, r2, touch;
    uint8_t needs_release, simulated, count;
    uint64_t timestamp;
} GameFocusSlot;

typedef struct {
    uint32_t app_id;
    int background, overlay, blocked;
    unsigned neutral_packets, menu_buttons;
    GameFocusSlot slots[POORDS4_MAX_SLOTS];
} GameInputFocus;

static inline int
focus_stick_active(uint8_t x, uint8_t y)
{
    return x < 112 || x > 144 || y < 112 || y > 144;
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
