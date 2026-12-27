# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise supervisor recovery with modeled controller and application events."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function


ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))


class ControllerRecovery(unittest.TestCase):
    def test_wait_and_reconnect(self):
        source = (ROOT / "payload/game_pad_bridge_main.c").read_text()
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "pad_types.h"
#include "wireless_ds4.h"
#define GAME_BRIDGE_RESET_FILE "reset"
#define poords4_log(...) ((void)0)
#define record_source_user_candidates(...) ((void)0)
static int g_unconfirmed_game, g_reader_pid=31, g_pad_state, ticks, stop_at, end_at;
static int arrival, reset_at, file_at, marker, remove_fail, reads, route, user_change;
static int last_state, neutral, status_fail, update_fail, reader_fail;
static intptr_t g_reader_args=32;
static PoorDS4PadSource g_pad_source;
static int lifecycle_should_stop(void) {return ticks==stop_at;}
static int process_alive(pid_t pid) {return pid==31 || ticks<end_at;}
static uint64_t monotonic_milliseconds(void) {return 1+(uint64_t)ticks*50;}
static int sleep_interruptible(unsigned usec) {
    assert(usec==500000 || usec==50000);
    ++ticks;
    if(ticks==file_at) marker=1;
    return lifecycle_should_stop()?-1:0;
}
static int exists(const char *file,int mode) {assert(!strcmp(file,"reset")&&!mode);return marker?0:-1;}
static int consume(const char *file) {assert(!strcmp(file,"reset"));if(remove_fail)return -1;marker=0;return 0;}
#define access exists
#define unlink consume
static void write_supervisor_state(const char *state,pid_t pid,unsigned session,unsigned long long frames,int force) {
    (void)pid;(void)session;(void)frames;assert(!force);
    if(!strcmp(state,"recovering_wireless_controller"))last_state=1;
}
int wireless_ds4_remote_reader_status(pid_t pid,intptr_t args,PoorDS4RemoteReaderStatus *out) {
    assert(pid==31&&args==32);++reads;
    out->owner_pid=g_pad_state==1?9999:getpid();out->ready=g_pad_state!=2;
    out->stop=g_pad_state==3;out->reset_requested=ticks>=reset_at;
    return status_fail?-1:0;
}
static void make_neutral_connected_pad(ScePadData *pad) {memset(pad,0,sizeof(*pad));pad->connected=1;}
int wireless_ds4_game_bridge_update(pid_t pid,intptr_t args,const void *p,uint32_t len) {
    assert(pid==71&&args==72&&len==sizeof(ScePadData));
    assert(((const ScePadData*)p)->connected);++neutral;return update_fail?-1:0;
}
int wireless_ds4_game_bridge_status(pid_t pid,intptr_t args,PoorDS4GameBridgeStatus *out) {
    assert(pid==71&&args==72);out->active=out->bridge_ready=1;
    out->reset_requested=ticks>=reset_at;return status_fail?-1:0;
}
static uint32_t collect_user_candidates(int32_t *users) {users[0]=42;users[1]=11;return 2;}
int wireless_ds4_remote_reader_start(const int32_t *users,uint32_t count,PoorDS4PadSource *out,pid_t *pid,intptr_t *args) {
    assert(count==2&&users[0]==11&&users[1]==42);
    if(reader_fail)return POORDS4_READER_STOP_UNCERTAIN;
    if(ticks<arrival)return -1;
    *out=(PoorDS4PadSource){.user_id=user_change?42:11,.pad_index=0,.pad_handle=1,.ds4_connected=1};
    *pid=31;*args=32;return 0;
}
int wireless_ds4_game_bridge_rebind_readers(pid_t pid,intptr_t args,const PoorDS4PadSource *pad) {
    assert(pid==71&&args==72&&pad->user_id==11);return route;
}
''' + "static int " + function(source, "waiting_reader_refresh_requested") + "\n"
        program += "static int " + function(source, "wait_for_game_exit_or_stop") + "\n"
        start = source.index("                if (wait_for_game_exit_or_stop(")
        caller = source[start:source.index("                continue;", start)]
        program += "static int " + function(source, "recover_wireless_reader_in_place") + r'''
typedef struct {int present;} SkippedReport;
static SkippedReport g_skipped_report;
static int skipped_caller(void) {
    int reader_restart_required=0, retry_pid=71;
    unsigned install_retries=6, sessions=1;
    unsigned long long total_output_frames=616;
    pid_t game_pid=71;
    g_skipped_report.present=1;
''' + caller + r'''
    assert(retry_pid==-1&&!install_retries&&!g_skipped_report.present);
    return reader_restart_required;
}

static void fresh(void) {
    ticks=reads=neutral=last_state=g_unconfirmed_game=marker=remove_fail=0;
    status_fail=update_fail=reader_fail=user_change=route=g_pad_state=0;
    stop_at=reset_at=file_at=100000;end_at=20000;arrival=10000;
    g_reader_pid=31;g_reader_args=32;
}
int main(void) {
    const char *states[]={"game_skipped","bridge_cleanup_failed","stale_recovery_failed","recovery_incomplete","bridge_ready_failed"};
    const int uncertain[]={0,1,1,1,0};
    for(int i=0;i<5;i++) {
        fresh();reset_at=4;stop_at=12;
        assert(wait_for_game_exit_or_stop(71,states[i],1,616)==!i);
        assert(ticks==(i?12:4));assert(!i || reads==0);
        fresh();file_at=3;stop_at=12;
        assert(wait_for_game_exit_or_stop(71,states[i],1,616)==!i);
        assert(ticks==(i?12:3));assert(marker==(i?1:0));
        fresh();reset_at=4;end_at=12;
        wait_for_game_exit_or_stop(71,states[i],1,616);
        assert(g_unconfirmed_game==(uncertain[i]?-1:0)&&ticks==(i?12:4));
    }
    for(int wrong=1;wrong<=3;wrong++) {
        fresh();g_pad_state=wrong;reset_at=0;stop_at=10;
        wait_for_game_exit_or_stop(71,"game_skipped",1,616);assert(ticks==10);
    }
    fresh();marker=1;stop_at=0;wait_for_game_exit_or_stop(71,"game_skipped",1,616);assert(marker&&reads==0);
    fresh();g_reader_pid=-1;marker=1;assert(waiting_reader_refresh_requested()&&reads==0);g_reader_pid=31;
    fresh();remove_fail=marker=1;stop_at=5;wait_for_game_exit_or_stop(71,"game_skipped",1,616);assert(ticks==5&&marker);
    for(int request=0;request<4;request++) {
        fresh();stop_at=8;
        if(request==0)reset_at=3;
        if(request==1)file_at=3;
        if(request==2)end_at=3;
        if(request==3)stop_at=3;
        assert(skipped_caller()==(request<2));
    }
    for(int mode=0;mode<8;mode++) {
        fresh();PoorDS4PadSource pad={.user_id=11};pid_t reader=-1;intptr_t args=0;
        if(mode==1)file_at=3;
        if(mode==2)stop_at=3;
        if(mode==3)end_at=3;
        if(mode==4)user_change=1;
        if(mode==5)route=1;
        if(mode==6)reader_fail=1;
        if(mode==7)reset_at=3;
        int result=recover_wireless_reader_in_place(&pad,&reader,&args,71,72,1,616);
        const int expect[]={0,-4,-3,-2,1,1,POORDS4_READER_STOP_UNCERTAIN,-4};
        assert(result==expect[mode]);
        if(mode==0||mode==4||mode==5) assert(reader==31&&args==32&&neutral>1000&&last_state);
        if(mode==1)assert(!marker);
    }
    puts("Wait requests, owned reader, Stop priority, unsafe cleanup, delayed reconnect and changed user passed.");
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "recovery.c", Path(tmp) / "recovery.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "payload"),
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=12)

    def test_reset_cleanup_failure(self):
        source = (ROOT / "payload/game_pad_bridge_main.c").read_text()
        start = source.index("                if (recovery_result == -4) {")
        finish = source.index("\n            }\n", start)
        block = source[start:finish]
        enum = source[source.index("typedef enum {"):source.index("} GameSessionEndReason;") + len("} GameSessionEndReason;")]
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <sys/types.h>
''' + enum + r'''
static int alive, stopping, cleanup, g_skip_remote_cleanup, calls;
static int process_alive(pid_t pid) {assert(pid==71);return alive;}
static int lifecycle_should_stop(void) {return stopping;}
static int teardown_game_bridge(pid_t pid, intptr_t args,int safe,const char **mode) {
    assert(pid==71&&args==72&&safe==!g_skip_remote_cleanup);
    *mode="modeled";++calls;return cleanup;
}
#define poords4_log(...) ((void)0)
static GameSessionEndReason exercise(void) {
    int recovery_result=-4;pid_t game_pid=71;intptr_t bridge_args=72;
    GameSessionEndReason end_reason=SESSION_END_READER_FAILED;
    for(;;) {
''' + block + r'''
    }
    return end_reason;
}
int main(void) {
    for(alive=0;alive<2;alive++)for(stopping=0;stopping<2;stopping++)
    for(cleanup=-2;cleanup<=1;cleanup++)for(g_skip_remote_cleanup=0;g_skip_remote_cleanup<2;g_skip_remote_cleanup++) {
        calls=0;
        GameSessionEndReason expected=alive?(cleanup?SESSION_END_CLEANUP_FAILED:
            stopping?SESSION_END_LIFECYCLE:SESSION_END_RESET_REQUESTED):SESSION_END_GAME_EXITED;
        assert(exercise()==expected&&calls==1);
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "reset-cleanup.c", Path(tmp) / "reset-cleanup.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "payload"),
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_reset_file_requires_consumption(self):
        source = (ROOT / "payload/game_pad_bridge_main.c").read_text()
        active_source = function(source, "run_game_session")
        start = active_source.index("            if (access(GAME_BRIDGE_RESET_FILE, F_OK)")
        active = active_source[start:active_source.index("\n            }", start) + len("\n            }")]
        start = source.index("        if (access(GAME_BRIDGE_RESET_FILE, F_OK)", source.index("main(void)"))
        waiting = source[start:source.index("\n        }", start) + len("\n        }")]
        program = r'''
#include <assert.h>
#define F_OK 0
#define GAME_BRIDGE_RESET_FILE "modeled-reset"
enum { SESSION_END_STOP_REQUESTED, SESSION_END_RESET_REQUESTED };
static int marker, fail, consumes, notices, sleeps;
static int model_access(const char *path,int mode) { (void)path;(void)mode;return marker?0:-1; }
static int model_unlink(const char *path) { (void)path;++consumes;if(fail)return -1;marker=0;return 0; }
#define access model_access
#define unlink model_unlink
#define poords4_log(...) ((void)0)
static void game_bridge_notify(const char *message) { (void)message;++notices; }
static int sleep_interruptible(unsigned delay) { assert(delay==500000);++sleeps;return 0; }
static int active_request(void) {
    int end_reason=SESSION_END_STOP_REQUESTED;
    do {
''' + active + r'''
    }while(0);
    return end_reason==SESSION_END_RESET_REQUESTED;
}
static int waiting_requests(void) {
    int reader_restart_required=0,restarts=0;
    for(int tick=0;tick<5;tick++) {
        if(reader_restart_required) {++restarts;reader_restart_required=0;}
''' + waiting + r'''
    }
    return restarts+reader_restart_required;
}
int main(void) {
    for(fail=0;fail<2;fail++)for(int present=0;present<2;present++) {
        marker=present;consumes=notices=sleeps=0;
        int accepted=0;
        for(int tick=0;tick<5;tick++)accepted+=active_request();
        assert(accepted==(present&&!fail));
        assert(marker==(present&&fail));
        marker=present;consumes=notices=sleeps=0;
        assert(waiting_requests()==(present&&!fail));
        assert(notices==(present&&!fail)&&sleeps==notices);
        assert(marker==(present&&fail));
    }
    /* Clearing an error must allow the next legitimate request without
     * restarting the payload or losing the one-shot semantics. */
    marker=1;fail=1;assert(!active_request()&&marker);
    fail=0;assert(active_request()&&!marker);
    marker=1;fail=1;assert(!waiting_requests()&&marker);
    fail=0;assert(waiting_requests()==1&&!marker);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "reset-file.c", Path(tmp) / "reset-file.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)
