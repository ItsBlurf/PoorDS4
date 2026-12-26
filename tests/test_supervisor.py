# SPDX-License-Identifier: GPL-3.0-or-later
"""Run supervisor and cleanup controls with local files and arrays."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function


class SupervisorTests(unittest.TestCase):
    def test_identity_and_settings(self):
        root = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
        payload = root / "payload"
        src = (payload / "game_pad_bridge_main.c").read_text()
        globals_ = src[src.index("static int g_sim_mask"):src.index("static void parse_simulated_settings")]
        program = r'''
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include "wireless_ds4.h"
#include "supervisor_identity.h"
''' + globals_ + "static void " + function(src, "parse_simulated_settings") + r'''
int main(void) {
    const char *good = "pid=321\nheartbeat_epoch=120\nversion=" POORDS4_VERSION
        "\nstate=active\nreader_pid=44\nreader_args=0x4000\nreport_complete=1\n";
    pid_t pid; intptr_t args;
    assert(poords4_report_owner(good,121)==321);
    assert(poords4_report_owner(good,141)<0);
    assert(poords4_report_owner(good,119)<0);
    assert(poords4_report_owner("pid=321\nheartbeat_epoch=120\nversion=" POORDS4_VERSION
        "\nstate=stopped\nreader_pid=44\nreader_args=0x4000\nreport_complete=1\n",121)<0);
    assert(poords4_report_owner("pid=321\nheartbeat_epoch=120\nversion=" POORDS4_VERSION
        "\nstate=active\n",121)<0);
    assert(!poords4_report_identity(good,"reader_pid=","reader_args=",&pid,&args));
    assert(pid==44 && args==0x4000);
    assert(poords4_report_number("pid=42junk\n","pid=")<0);
    assert(poords4_report_number("pid=42\npid=43\n","pid=")<0);
    assert(poords4_report_number("pid=42","pid=")<0);
    assert(poords4_report_number("pid=999999999999999999999\n","pid=")<0);
    char valid[]="slots=0,2\r\n# small test\r\nlx0=135\nbtn2=0x4000\nl2_2=55";
    parse_simulated_settings(valid);
    assert(g_sim_mask==5 && g_sim_lx[0]==135 && g_sim_buttons[2]==0x4000 && g_sim_l2[2]==55);
    char bad[][32]={"slots=12","slots=0\nlx0=257","slots=all\nrx0=-1","slots=all\nslots=1",
                    "slots=all\nry0=2x","small","slots=1,","slots=4","slots=none"};
    for(unsigned i=0;i<sizeof bad/sizeof bad[0];i++){
        parse_simulated_settings(bad[i]); assert(!g_sim_mask);
    }
    assert(POORDS4_GAME_BRIDGE_IMAGE_CHANGED!=POORDS4_GAME_BRIDGE_UNSAFE_RETRY);
    assert(POORDS4_GAME_BRIDGE_NATIVE_PS4!=POORDS4_GAME_BRIDGE_RECOVERED);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / "supervisor.c"
            exe = Path(tmp) / "supervisor.exe"
            c.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-I", str(payload), str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_partial_install_and_interrupted_report(self):
        root = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
        payload = root / "payload"
        src = (payload / "wireless_ds4.c").read_text()
        # Exercise the two production loops with six integer array elements.
        start = src.rindex("    for (uint32_t index = 0; index < hook_count; ++index) {",
                           0, src.index("patched_count = index + 1u;"))
        install = src[start:src.index("    g_game_bridge_direct_args = args_address;", start)]
        undo = src[src.index("rollback:\n", start):src.index("\ndone:", start)]
        main = (payload / "game_pad_bridge_main.c").read_text()
        start = main.index("    const char *temporary = GAME_BRIDGE_STATE_FILE")
        publish = main[start:main.index("    char lock[128];", start)]
        program = r'''
#include <assert.h>
#include <string.h>
#include "wireless_ds4.h"
enum { N=6, BEFORE, AFTER, FOREIGN, LOST, CHANGED };
static intptr_t table[N];
static int fault, at, uncertain, moved, entered;
#define report_printf(fd, fmt, ...) do { if (strstr(fmt,"rollback_unconfirmed")) uncertain++; } while(0)
#define wireless_ds4_game_bridge_image_state(target) moved
#define report_protection_retry(fd, stage) ((void)0)
static int game_bridge_process_read(int t, int i, void *p, size_t n) {
    assert(i>=0 && i<N && n==sizeof(table[i]));
    memcpy(p,&table[i],n);
    return 0;
}
static int poords4_remote_cow_write(int t,int i,void *p,size_t n,int prot,int64_t *stages) {
    assert(i>=0 && i<N && n==sizeof(table[i]));
    intptr_t value;
    memcpy(&value,p,n);
    if (i==at && value==200+i) {
        if (fault==BEFORE) return -1;
        table[i]=fault==FOREIGN ? 999 : value;
        if (fault==CHANGED) moved=1;
        return -1;
    }
    if (i==at && fault==LOST) return 0; /* silent failure on readback */
    table[i]=value;
    return 0;
}
static int exercise(void) {
    int target=0, result=0, may_have_entered=0;
    uint32_t patched_count=0, hook_count=N;
    struct { int slot, protection; intptr_t original; } hooks[N];
    struct { intptr_t import_hook_gateways[N]; } args;
    for(int i=0;i<N;i++){
        hooks[i].slot=i;
        hooks[i].protection=0;
        hooks[i].original=table[i]=100+i;
        args.import_hook_gateways[i]=200+i;
    }
''' + install + r'''
    return 1;
''' + undo + r'''
    entered=may_have_entered;
    return result;
}
#define GAME_BRIDGE_STATE_FILE "model"
#define open(...) 1
#define write(fd,buf,n) (fault==1 ? 1 : (int)(n))
#define close(fd) (fault==2)
#define rename(a,b) (fault==3 ? -1 : (replaced=1,0))
#define unlink(a) (removed=1)
#define poords4_log(...) ((void)0)
typedef int model_count;
#define ssize_t model_count
static int replaced,removed;
static struct { unsigned reports; } g_game_wait;
static void save(void) {
    unsigned next_count=5;
    int length=4;
''' + publish + r'''
}
int main(void) {
    for(at=0;at<N;at++) for(fault=BEFORE;fault<=CHANGED;fault++) {
        uncertain=moved=entered=0;
        assert(exercise()==POORDS4_GAME_BRIDGE_UNSAFE_RETRY && entered);
        assert(uncertain==(fault==FOREIGN || fault==LOST));
        for(int i=0;i<N;i++){
            int expected=100+i;
            if (fault==FOREIGN && i==at) expected=999;
            if ((fault==LOST && i==at) || (fault==CHANGED && i<=at)) expected=200+i;
            assert(table[i]==expected);
        }
    }
    for(fault=0;fault<=3;fault++){
        replaced=removed=0;
        g_game_wait.reports=4;
        save();
        assert(replaced==!fault && removed==!!fault);
        assert(g_game_wait.reports==(fault ? 4u : 5u));
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "cleanup.c", Path(tmp) / "cleanup.exe"
            c.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-I", str(payload), str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_final_cleanup_report(self):
        root = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
        src = (root / "payload/game_pad_bridge_main.c").read_text()
        start = src.index("    int game_uncertain = ")
        end = src.index("    if (g_supervisor_lock_fd >= 0)", start)
        body = r'''
#include <assert.h>
#include <string.h>
static int alive,g_reader_stop_uncertain,g_skip_remote_cleanup;
static int g_unconfirmed_game,g_suspend_requested,g_resume_gap_detected;
static int sessions,total_output_frames,reported_pid;
static const char *state,*notice;
static int process_alive(int id){return id==123 && alive;}
static void game_bridge_notify(const char *s){notice=s;}
static void write_supervisor_state(const char *s,int pid,int a,int b,int c){
    state=s;reported_pid=pid;
}
static int report(void){
    int exit_code=0;
''' + src[start:end] + r'''
    return exit_code;
}
int main(void){
    g_unconfirmed_game=123;alive=1;
    assert(report()==1 && reported_pid==123 && !strcmp(state,"bridge_cleanup_failed"));
    assert(strstr(notice,"close the game"));
    alive=0;assert(!report() && reported_pid==-1 && !strcmp(state,"stopped"));
    g_unconfirmed_game=-1;g_reader_stop_uncertain=1;
    assert(report()==1 && !strcmp(state,"reader_stop_uncertain"));
    g_reader_stop_uncertain=0;g_skip_remote_cleanup=1;
    assert(!report() && !strcmp(state,"cleanup_deferred"));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "stop.c", Path(tmp) / "stop.exe"
            c.write_text(body)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_waiting_for_controller(self):
        """A quiet retry must still detect a late DS4 and preserve failures."""
        root = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
        payload = root / "payload"
        main = (payload / "game_pad_bridge_main.c").read_text()
        reader = (payload / "wireless_ds4.c").read_text()
        control = reader[reader.index("static int g_quiet_discovery;"):
                         reader.index("#define POORDS4_REMOTE_PAD_CAPACITY")]
        program = r'''
#include <assert.h>
#include <string.h>
#include "wireless_ds4.h"
#define POORDS4_AUTO_WATCH 1
#define SOURCE_DISCOVERY_RETRY_US 500000
#define LIFECYCLE_REASON_STOP_FILE 2
#define klog_printf(...) (++details)
#define poords4_log(...) ((void)0)
#define write_supervisor_state(...) ((void)0)
#define record_source_user_candidates(...) ((void)0)
#define collect_user_candidates(users) 1
#define poords4_diagnostic_logging(...) (verbose)
#define wireless_ds4_game_bridge_find_target(pid) (-1)
static int g_shutdown_requested,g_reader_stop_uncertain,g_lifecycle_reason;
static int details,verbose,calls,stop_at,arrive_at,fail_at;
static pid_t g_reader_pid;
static intptr_t g_reader_args;
static PoorDS4PadSource g_pad_source;
''' + control + r'''
static int lifecycle_should_stop(void){return g_shutdown_requested;}
static int sleep_interruptible(unsigned delay){
    assert(!g_quiet_discovery && delay==SOURCE_DISCOVERY_RETRY_US);
    if(calls==stop_at){g_shutdown_requested=1;g_lifecycle_reason=2;}
    return g_shutdown_requested;
}
int wireless_ds4_remote_reader_start(const int32_t *users,uint32_t count,
    PoorDS4PadSource *source,pid_t *pid,intptr_t *args){
    discovery_detail("candidate");
    ++calls;
    if(calls==fail_at)return POORDS4_READER_STOP_UNCERTAIN;
    if(calls!=arrive_at)return -1;
    *source=(PoorDS4PadSource){11,0,1,1};*pid=42;*args=77;return 0;
}
''' + 'static int '+function(main,'reader_wait_cancelled')+'\nstatic int '+function(main,'start_wireless_reader')+r'''
int main(void){
    PoorDS4PadSource source={0};pid_t pid=-1;intptr_t args=0;
    arrive_at=10001;
    assert(!start_wireless_reader(&source,&pid,&args,0,0));
    assert(calls==10001 && details==1 && !g_quiet_discovery && pid==42);
    calls=details=0;verbose=1;stop_at=50;
    assert(start_wireless_reader(&source,&pid,&args,0,0)<0);
    assert(calls==50 && details==50 && reader_wait_cancelled() && !g_quiet_discovery);
    g_lifecycle_reason=4;assert(!reader_wait_cancelled());
    g_shutdown_requested=verbose=calls=details=0;fail_at=2;
    assert(start_wireless_reader(&source,&pid,&args,0,0)<0);
    g_shutdown_requested=1;g_lifecycle_reason=2;
    assert(g_reader_stop_uncertain && !reader_wait_cancelled() && !g_quiet_discovery);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "wait.c", Path(tmp) / "wait.exe"
            c.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-I", str(payload), str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_launch_window(self):
        """Only the observed Risk of Rain edition gets extra startup time."""
        root = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
        src = (root / "payload/game_pad_bridge_main.c").read_text()
        start = src.index("        if (launch_candidate_pid != observed_game_pid)")
        end = src.index("        pid_t game_pid = -1;", start)
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <sys/types.h>
typedef struct { char title_id[14]; } app_info_t;
static const char *title;
static int result, polls, interrupted, waits;
static int sceKernelGetAppInfo(pid_t pid,app_info_t *info){
    ++polls;
    memcpy(info->title_id,title,strlen(title));
    return result;
}
#define poords4_log(...) ((void)0)
#define write_supervisor_state(...) ((void)0)
static int sleep_interruptible(unsigned delay){
    assert(delay==250000);++waits;return interrupted;
}
''' + src[src.index('#define GAME_BRIDGE_LAUNCH_GRACE_MS'):src.index('#define SOURCE_DISCONNECT_GRACE_MS')] + r'''
static uint64_t monotonic_milliseconds(void){return 0;}
''' + 'static int ' + function(src,'finish_wait_tick') + r'''
static int step(pid_t observed_game_pid,uint64_t now_ms){
    const uint64_t extra_start_ms=0;
    static pid_t launch_candidate_pid=-1;
    static uint64_t launch_candidate_since_ms,launch_grace_ms;
    for(int i=0;i<1;i++){
''' + src[start:end].replace('break;', 'return -1;') + r'''
        return 1;
    }
    return 0;
}
int main(void){
    title="PPSA06516";
    assert(!step(10,100) && !step(10,10099) && step(10,10100));
    assert(step(10,10101) && polls==1);
    title="PPSA12544";
    assert(!step(11,10200) && !step(11,11699) && step(11,11700));
    title="PPSA06516";
    assert(!step(12,12000));
    interrupted=1;assert(step(12,13000)==-1);interrupted=0;
    title="PPSA27360";
    assert(!step(13,14000) && step(13,15500));
    assert(polls==4 && waits==7);
    const char *others[]={"", "PPSA0651","PPSA06516X","PPSA0651600000","PPSA06515","CUSA06516","ppsa06516","PPSA35889"};
    for(unsigned i=0;i<sizeof others/sizeof *others;i++){
        title=others[i];assert(game_launch_grace_ms(14)==1500);
    }
    title="PPSA06516";result=-1;assert(game_launch_grace_ms(15)==1500);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "launch.c", Path(tmp) / "launch.exe"
            c.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)
