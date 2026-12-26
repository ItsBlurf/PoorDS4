# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the production wait and grace logic with synthetic application states."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function


ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))


def program():
    src = (ROOT / "payload/game_pad_bridge_main.c").read_text()
    start = src.index("        if (find_result != 1) {", src.index("int find_result ="))
    end = src.index("        pid_t game_pid = -1;", start)
    history = src[src.rindex("typedef struct {", 0, src.index("} GameWaitHistory;")):
                  src.index("static void\npoll_app_focus(")]
    publication = src[src.index("    observe_game_wait(state);"):
                      src.index("    char report[1536];", src.index("    observe_game_wait(state);"))]
    policy = src[src.rindex("typedef struct {", 0, src.index("} GameConflictWait;")):
                 src.index("typedef enum {", src.index("} GameConflictWait;"))]
    return r"""
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <sys/types.h>
#include <time.h>
#define POORDS4_GAME_BRIDGE_NATIVE_PS4 (-20)
#define write_supervisor_state(state,...) observe_game_wait(state)
#define poords4_log(...) ((void)0)
#define FW14 UINT32_C(0x14420001)
#define OLD UINT32_C(0x11600005)
static uint64_t elapsed, quit_at, change_at, available_ticks;
static unsigned start_phase;
static unsigned notices, polls, steps, grace, g_app_focus_pattern_known;
static uint64_t g_app_focus_pattern;
static int g_app_focus_poll_result;
static const char *reason;
static uint64_t monotonic_milliseconds(void) { return elapsed + 1; }
static uint64_t game_launch_grace_ms(pid_t unused) { (void)unused; return grace; }
static const char *wireless_ds4_wait_reason(void) { return reason; }
static void game_bridge_notify(const char *msg) { assert(*msg); ++notices; }
""" + history + r"""
static time_t wall_clock, g_last_supervisor_write;
#define time(unused) wall_clock
static void sample(const char *state, int force) {
""" + publication + r"""
    g_game_wait.reports=next_count;
    g_last_supervisor_write=now;
}
#undef time
static int lifecycle_should_stop(void) {
    if (elapsed >= change_at) {
        g_game_wait=(GameWaitHistory){0};
        g_app_focus_pattern++;
        change_at=UINT64_MAX;
    }
    return elapsed >= quit_at;
}
static int usleep(unsigned us) {
    assert(us > 0 && us <= 100000);
    elapsed += us/1000;
    ++steps;
    return 0;
}
""" + "static int " + function(src, "sleep_interruptible") + "\n" + policy + r"""
static void reset(void) {
    g_game_wait=(GameWaitHistory){0};
    elapsed=notices=polls=steps=g_app_focus_poll_result=0;
    start_phase=0; available_ticks=0;
    grace=1500;
    change_at=quit_at=UINT64_MAX;
    g_app_focus_pattern=7;
    g_app_focus_pattern_known=1;
    reason="multiple_games";
}
/* In each timed scenario the entire old launch grace is still mandatory.
 * The harness stops on readiness. No game, controller or OS API is used. */
static int simulate(uint32_t startup_firmware, unsigned period,
                    unsigned blocked, unsigned duration, int swap) {
    GameConflictWait conflict_wait={0};
    pid_t launch_candidate_pid=-1;
    uint64_t launch_candidate_since_ms=0,launch_grace_ms=0;
    while (elapsed<duration) {
        unsigned phase=period ? (elapsed+start_phase)%period : elapsed;
        int find_result=phase<blocked ? -3 : 1;
        if (available_ticks && elapsed<16000)
            find_result=(available_ticks >> (elapsed/250)) & 1 ? 1 : -3;
        pid_t observed_game_pid=find_result==1 ? (swap && elapsed>=1000 ? 20 : 10) : -1;
        ++polls;
""" + src[start:end] + r"""
        assert(find_result==1 && observed_game_pid==launch_candidate_pid);
        assert(monotonic_milliseconds() >= launch_candidate_since_ms + grace);
        return (int)elapsed;
    }
    return -1;
}
int main(void) {
    reset();
    const char *wait="waiting_for_unique_game";
    observe_game_wait(wait);g_game_wait.reports=1;
    elapsed=1000;observe_game_wait(wait);
    assert(g_game_wait.checks==2 && g_game_wait.reports==1);
    elapsed=2000;reason="incomplete_list";observe_game_wait(wait);
    elapsed=3000;reason="multiple_games";observe_game_wait(wait);
    assert(g_game_wait.checks==1 && !g_game_wait.reports && g_game_wait.since_ms==3001);
    observe_game_wait("waiting_for_game");assert(!g_game_wait.reason);
    observe_game_wait(wait);elapsed=8000;observe_game_wait(wait);
    assert(g_game_wait.checks==1 && g_game_wait.since_ms==8001);
    elapsed=10;observe_game_wait(wait);
    assert(g_game_wait.checks==1 && g_game_wait.since_ms==11);
    g_game_wait.checks=UINT32_MAX; observe_game_wait(wait);
    assert(g_game_wait.checks==UINT32_MAX);
    reset();wall_clock=120;sample(wait,0);
    assert(g_game_wait.reports==1 && g_last_supervisor_write==120);
    elapsed=1000;wall_clock=121;sample("waiting_for_game",0);
    elapsed=2000;wall_clock=122;sample(wait,0);
    assert(g_game_wait.checks==1 && !g_game_wait.reports);
    elapsed=5000;wall_clock=125;sample(wait,0);
    assert(g_game_wait.checks==2 && g_game_wait.reports==1);
    elapsed=6000;wall_clock=60;sample(wait,0);
    assert(g_last_supervisor_write==60 && g_game_wait.reports==2);
    /* The extra check can take time. It must not push the next poll later. */
    for (unsigned cost=0;cost<=300;cost++) {
        reset();elapsed=cost;
        assert(!finish_wait_tick(1) && elapsed==(cost<250 ? 250 : cost));
    }
    reset();elapsed=275;quit_at=270;
    assert(finish_wait_tick(1)==-1 && elapsed==275);
    reset();elapsed=40;
    assert(!finish_wait_tick(1000) && elapsed==290);
    const uint32_t versions[] = {0x14000000,0x14100000,0x14200000,0x14220000,
        0x14230000,0x14400000,FW14};
    const uint32_t old[] = {0,0x04030000,0x07610000,OLD,0x12400001,0x13600000,0x15000000};
    for(unsigned i=0;i<sizeof(old)/sizeof(old[0]);i++) {
        reset();change_at=100;
        assert(simulate(old[i],0,1,5000,0)==2500 && notices==0);
        reset();assert(simulate(old[i],0,30000,30000,0)<0 && polls==30 && notices==0);
    }
    for(unsigned i=0;i<sizeof(versions)/sizeof(versions[0]);i++){
        uint32_t fw=versions[i];
        reset();assert(simulate(fw,0,0,5000,0)==1500);
        reset();assert(simulate(fw,0,1,5000,0)==1750);
        reset();assert(simulate(fw,0,1,5000,1)==2500);
        reset();grace=10000;assert(simulate(fw,0,1,15000,0)==10250);
        reset();assert(simulate(fw,0,30000,30000,0)<0 && polls==32 && notices==1);
        reset();reason="incomplete_list";assert(simulate(fw,0,30000,30000,0)<0 && !notices);
        reset();reason="list_limit";assert(simulate(fw,0,30000,30000,0)<0 && !notices);
        reset();change_at=2100;assert(simulate(fw,0,2125,6000,0)==3750);
        /* A focus event inside the 500 ms interval must not shift the
         * original 1 s boundary. This used to miss the entire window. */
        reset();change_at=509;start_phase=2272;
        assert(simulate(fw,7208,5267,30000,0)==4500);
        /* A switch during a persistent wait can land just before
         * availability. Preserve the original check after a false start. */
        reset();change_at=12669;start_phase=1404;
        assert(simulate(fw,5412,3535,30000,0)==14750);
        reset();change_at=2100;assert(simulate(fw,0,2650,6000,0)==4250);
        reset();change_at=2100;assert(simulate(fw,0,2800,6000,0)==4500);
        reset();change_at=1915;available_ticks=UINT64_C(0xf667db3f7f670600);
        assert(simulate(fw,0,16000,16000,0)==7500);
        reset();change_at=90000;
        assert(simulate(fw,0,121250,121250,0)<0 && polls==125);
        reset();change_at=90000;
        assert(simulate(fw,0,90650,121250,0)==92250);
        reset();change_at=9300;assert(simulate(fw,0,30000,16000,0)<0 && !notices);
        reset();change_at=9300;assert(simulate(fw,0,30000,30000,0)<0 && notices==1);
        reset();change_at=2100;g_app_focus_poll_result=-1;
        assert(simulate(fw,0,2125,6000,0)==4500);
        reset();quit_at=2100;
        assert(simulate(fw,0,30000,30000,0)<0 && elapsed==quit_at && !notices);
        int other[]={-2,-4,POORDS4_GAME_BRIDGE_NATIVE_PS4};
        for(unsigned j=0;j<3;++j){
            reset();change_at=100;
            GameConflictWait w={0};
            assert(!wait_after_game_check(&w,other[j],fw) && elapsed==1000);
        }
    }
    reset();int baseline=simulate(OLD,2500,200,30000,0);
    reset();int revised=simulate(FW14,2500,200,30000,0);
    assert(baseline==-1 && revised==1750);
    /* Include short and long stable windows, not just a favorable phase. */
    unsigned recovered=0, lost=0, both=0, neither=0;
    for (unsigned cycle=1550; cycle<=9000; cycle+=25) {
        for (unsigned span=25; span<=cycle-1500; span+=25) {
            reset();int a=simulate(OLD,cycle,span,30000,0);
            reset();int b=simulate(FW14,cycle,span,30000,0);
            recovered+=a<0 && b>=0;
            lost+=a>=0 && b<0;
            both+=a>=0 && b>=0;
            neither+=a<0 && b<0;
        }
    }
    printf("cycles: recovered=%u lost=%u both=%u neither=%u\n",recovered,lost,both,neither);
    assert(recovered && !lost && both && neither);
    unsigned faster=0,equal=0,slower=0;
    for(unsigned span=0;span<=5000;span+=10){
        reset();int a=simulate(OLD,0,span,10000,0);
        reset();int b=simulate(FW14,0,span,10000,0);
        assert(a>=0 && b>=0);
        faster+=b<a;equal+=b==a;slower+=b>a;
    }
    printf("single conflicts: faster=%u equal=%u slower=%u\n",faster,equal,slower);
    assert(!slower && faster && equal);
    printf("periodic overlap: baseline=%d candidate=%d\n",baseline,revised);
    return 0;
}
"""


class GameWait(unittest.TestCase):
    def test_wait_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "wait.c"
            binary = Path(tmp) / "wait.exe"
            source.write_text(program())
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11",
                            "-O2", str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
