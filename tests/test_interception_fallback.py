# SPDX-License-Identifier: GPL-3.0-or-later
"""Model per-player interception when the optional overlay observer is absent."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function


ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))


class InterceptionFallback(unittest.TestCase):
    def test_intercepted_return_and_player_isolation(self):
        source = (ROOT / "payload/game_pad_bridge_main.c").read_text()
        program = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "game_input_focus.h"
#define POORDS4_EVENT_WAITMODE_OR 2u
typedef struct {uint32_t app_id;} app_info_t;
static const uint32_t app=0x4018;
static intptr_t g_app_focus_flag=5,g_overlay_flag;
static uint64_t g_app_focus_pattern;
static int g_app_focus_poll_result,failures;
static ScePadData packets[POORDS4_MAX_SLOTS];
static unsigned writes[POORDS4_MAX_SLOTS],checks;
static void poords4_log(const char *format,...) {(void)format;}
static int sceKernelGetAppInfo(pid_t pid,app_info_t *info) {
    info->app_id=app;return pid==31?0:-1;
}
static void poll_app_focus(void) {g_app_focus_pattern=app;g_app_focus_poll_result=0;}
static int sceKernelPollEventFlag(intptr_t flag,uint64_t mask,unsigned mode,uint64_t *bits) {
    *bits=0;
    return flag==6 && mask==UINT64_MAX && mode==POORDS4_EVENT_WAITMODE_OR?0:-1;
}
int wireless_ds4_game_bridge_update_slot(pid_t pid,intptr_t args,unsigned slot,
    const void *data,uint32_t size,int simulated,int native) {
    if(pid!=31 || args!=17 || slot>=POORDS4_MAX_SLOTS ||
       size!=sizeof(ScePadData) || simulated || native)return -1;
    memcpy(&packets[slot],data,size);writes[slot]++;return 0;
}
''' + "static void " + function(source, "make_neutral_connected_pad") + "\n"
        program += "static void " + function(source, "update_game_focus") + "\n"
        program += "static int " + function(source, "publish_game_pad") + r'''
#define CHECK(e) do {checks++;if(!(e)){failures++;fprintf(stderr, \
    "observer=%d player=%u controls=%u line=%d check=%s\n",observer,player,controls,__LINE__,#e);}}while(0)
/* Model a runtime publication boundary and enforce the supervisor caller's
 * bounded-slot contract. An indirect call avoids GCC 13's constprop warning
 * about a nonexistent loop-exit call with index four; warnings stay enabled. */
static int (*volatile publish_production)(GameInputFocus *,pid_t,intptr_t,
    unsigned,const ScePadData *,int)=publish_game_pad;
static int publish_checked(GameInputFocus *focus,unsigned slot,const ScePadData *pad) {
    if(slot>=POORDS4_MAX_SLOTS)return -99;
    return publish_production(focus,31,17,slot,pad,0);
}
static int is_neutral(const ScePadData *actual,const ScePadData *source) {
    ScePadData expected;make_neutral_connected_pad(&expected);
    expected.timestamp=source->timestamp;expected.count=source->count;
    return !memcmp(actual,&expected,sizeof expected);
}
int main(void) {
    /* The present observer is a control for established foreground behavior.
     * No global neutral gate is allowed: another player's controls stay live. */
    for(int observer=0;observer<2;observer++)
    for(unsigned player=0;player<POORDS4_MAX_SLOTS;player++)
    for(unsigned controls=0;controls<5;controls++) {
        GameInputFocus focus={0};ScePadData raw[POORDS4_MAX_SLOTS];
        memset(writes,0,sizeof writes);memset(packets,0,sizeof packets);
        g_overlay_flag=observer?6:-1;
        update_game_focus(&focus,31,0);CHECK(!focus.blocked);
        for(unsigned slot=0;slot<POORDS4_MAX_SLOTS;slot++) {
            make_neutral_connected_pad(&raw[slot]);
            raw[slot].timestamp=100+slot;raw[slot].count=(uint8_t)(7+slot);
            if(slot!=player)raw[slot].buttons=1u<<(slot+4);
            CHECK(!publish_checked(&focus,slot,&raw[slot]));
            CHECK(!memcmp(&packets[slot],&raw[slot],sizeof raw[slot]));
        }
        ScePadData intercepted=raw[player];
        intercepted.buttons=POORDS4_PAD_INTERCEPTED|0x2000u;
        intercepted.leftStick.y=255;intercepted.analogButtons.r2=255;
        CHECK(!publish_checked(&focus,player,&intercepted));
        CHECK(is_neutral(&packets[player],&intercepted));
        ScePadData held=raw[player];
        if(controls==0 || controls==4)held.buttons=0x4000u;
        if(controls==1 || controls==4)held.analogButtons.l2=133,held.analogButtons.r2=241;
        if(controls==2 || controls==4)held.leftStick.x=180,held.rightStick.y=43;
        if(controls==3 || controls==4) {
            held.touchData.fingers=1;held.touchData.touch[0].finger=3;
            held.touchData.touch[0].x=640;held.touchData.touch[0].y=350;
        }
        update_game_focus(&focus,31,1);CHECK(!focus.blocked);
        CHECK(!publish_checked(&focus,player,&held));
        if(observer)CHECK(!memcmp(&packets[player],&held,sizeof held));
        else CHECK(is_neutral(&packets[player],&held));
        for(unsigned repeat=0;repeat<3;repeat++) {
            CHECK(!publish_checked(&focus,player,&held));
            if(observer)CHECK(!memcmp(&packets[player],&held,sizeof held));
            else CHECK(is_neutral(&packets[player],&held));
        }
        /* Only controls held in the first usable report are masked. A new
         * Right press must work while Cross, triggers, sticks or touch stay held. */
        ScePadData independent=held;independent.buttons|=0x20u;
        CHECK(!publish_checked(&focus,player,&independent));
        if(observer)CHECK(!memcmp(&packets[player],&independent,sizeof independent));
        else {
            ScePadData expected=raw[player];expected.buttons=0x20u;
            CHECK(!memcmp(&packets[player],&expected,sizeof expected));
        }
        for(unsigned slot=0;slot<POORDS4_MAX_SLOTS;slot++)if(slot!=player) {
            CHECK(writes[slot]==1);
            CHECK(!publish_checked(&focus,slot,&raw[slot]));
            CHECK(!memcmp(&packets[slot],&raw[slot],sizeof raw[slot]));
        }
        /* A trustworthy release restores the affected controls independently. */
        CHECK(!publish_checked(&focus,player,&raw[player]));
        CHECK(is_neutral(&packets[player],&raw[player]));
        CHECK(!publish_checked(&focus,player,&held));
        CHECK(!memcmp(&packets[player],&held,sizeof held));
    }
    printf("interception fallback: cases=40 checks=%u failures=%d; four players, held controls/touch, independent input and release/repress\n",checks,failures);
    return failures?1:0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "interception.c", Path(tmp) / "interception.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "payload"),
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)
