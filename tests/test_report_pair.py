# SPDX-License-Identifier: GPL-3.0-or-later
"""Use synthetic captures and test the status helper without a console."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("summary", ROOT / "tools/summarize_reports.py")
summary = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summary)

STATUS = """supervisor_live=1
bridge_snapshot_stable=0
game_title_id=UNKNOWN
reader_snapshot_result=0
reader_connected=1
reader_queued_success_frames=12
reader_queued_error_frames=0
bridge_active=0
--- supervisor ---
pid=20
version=0.3.1-beta.1
state=waiting_game_ready
game_pid=42
sessions=0
output_frames=0
report_complete=1
"""
LAST = """firmware=0x14420001
pid=42
poords4_version=0.3.1-beta.1
game_title_id=PPSA00001
error=code_mprotect_rx
result=-1
"""


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def compare(self, status=STATUS, last=LAST):
        (self.folder / "game-pad-bridge-status.txt").write_text(status)
        (self.folder / "game-pad-bridge-last.txt").write_text(last)
        return "\n".join(summary.summarize(self.folder))

    def test_public_report(self):
        source = (ROOT / "payload/game_pad_bridge_status_main.c").read_text()
        program = r"""
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include "support_report.h"
#define SUPPORT_REPORT "report.txt"
#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif
""" + "static int " + function(source, "save_support_report") + r"""
#define SNAP(state,game,session) "pid=20\nheartbeat_epoch=120\nversion=" POORDS4_VERSION \
    "\nstate=" state "\ngame_pid=" game "\nsessions=" session "\nreader_pid=33\n" \
    "reader_args=0x1000\nbridge_args=0x2000\nsource_user=SECRET\nreport_complete=1\n"
int main(void) {
    const char *active=SNAP("active","42","1");
    const char *waiting=SNAP("waiting_game_ready","42","0");
    const char *skipped=SNAP("game_skipped","42","0");
    PoorDS4RemoteReaderStatus r={0};
    PoorDS4GameBridgeStatus b={0};
    char buf[2048];
    r.ready=1; r.seq=2; r.owner_pid=20; r.connected=1; r.read_success_frames=7419;
    r.buttons=123456789; r.pad_handle=123456789;
    b.snapshot_stable=b.bridge_ready=b.active=1; b.consumer_samples=31;
    b.slots[1].active=1; b.slots[1].is_dualsense=1;
    assert(poords4_status_owner(skipped,121,1)==20);
    assert(poords4_report_owner(skipped,121)<0);
    assert(support_same_capture(active,active,20,121));
    assert(!support_same_capture(active,active,20,141));
    char reset[512]; strcpy(reset,active);
    strstr(reset,"0x1000")[2]='3';
    assert(!support_same_capture(active,reset,20,121));
    strcpy(reset,active); strstr(reset,"0x2000")[2]='4';
    assert(!support_same_capture(active,reset,20,121));
    assert(!support_same_capture(active,waiting,20,121));
    assert(!support_same_capture(active,SNAP("active","43","1"),20,121));
    assert(!support_same_capture(active,SNAP("active","42","2"),20,121));
#define FORMAT(text,live,same,title,id) support_format(buf,sizeof buf,121,0x14420001, \
        text,live,same,title,&r,&b,id,NULL,0)
#define LAST_RECORD(id) "firmware=0x14420001\npid=" id "\npoords4_version=" POORDS4_VERSION \
    "\ngame_title_id=PPSA99058\nuser_id=SECRET\nerror=code_mprotect_rx\nresult=-1\n"
#define PENDING(last,when) support_format(buf,sizeof buf,121,0x14420001, \
        waiting,20,1,"PPSA99058",&r,NULL,-1,last,when)
    assert(PENDING(LAST_RECORD("42"),120)>0 && strstr(buf,"recent_setup=memory_permission_failed"));
    assert(!strstr(buf,"SECRET"));
    assert(PENDING(LAST_RECORD("43"),120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42"),122)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42") "extra",120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42") "pid=42\n",120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,122,0x14420001,waiting,"PPSA99058"),"unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,121,0x14220001,waiting,"PPSA99058"),"unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,121,0x14420001,waiting,"PPSA00001"),"unconfirmed"));
    assert(FORMAT(waiting,20,1,"PPSA99058",42)>0);
    assert(strstr(buf,"pending_title_id=PPSA99058") && strstr(buf,"frames=7419"));
    assert(!strstr(buf,"bridge=active") && !strstr(buf,"game_samples="));
    assert(FORMAT(active,20,0,"PPSA00001",42)>0 && strstr(buf,"capture_changed"));
    assert(!strstr(buf,"PPSA") && !strstr(buf,"frames="));
    assert(FORMAT(active,-1,0,"PPSA00001",42)>0 && strstr(buf,"supervisor_unverified"));
    assert(FORMAT(skipped,20,1,"PPSA00001",42)>0 && strstr(buf,"game_skipped"));
    assert(!strstr(buf,"bridge=active"));
    assert(FORMAT(active,20,1,"PPSA00001",45)>0 && !strstr(buf,"bridge=active"));
    assert(FORMAT(active,20,1,"PPSA00001\nSECRET",42)>0 && !strstr(buf,"SECRET"));
    const char *failed=SNAP("bridge_ready_failed","42","0");
    assert(poords4_status_owner(failed,121,1)==20 && poords4_report_owner(failed,121)<0);
    assert(FORMAT(failed,20,1,"PPSA00001",42)>0 && strstr(buf,"state=bridge_ready_failed"));
    assert(strstr(buf,"reader=unverified") && !strstr(buf,"game_samples="));
    assert(FORMAT(active,20,1,"PPSA00001",42)>0 && strstr(buf,"sample_counts=unavailable"));
    assert(!strstr(buf,"game_samples=") && !strstr(buf,"disconnected_samples="));
    b.client_binding_available=1; b.handle_match_calls=17; b.handle_mismatch_calls=14;
    b.slots[1].read_calls=13;
    b.snapshot_stable=0;
    assert(FORMAT(active,20,1,"PPSA00001",42)>0 && !strstr(buf,"game_samples="));
    b.snapshot_stable=1;
    assert(support_format(buf,32,121,0,active,20,1,NULL,NULL,NULL,-1,NULL,0)<0);
    r.seq=3;
    assert(FORMAT(active,20,1,"PPSA00001",42)>0 && strstr(buf,"reader=unverified"));
    assert(strstr(buf,"bridge=active"));
    r.seq=2; r.last_result=-1;
    assert(FORMAT(active,20,1,"PPSA00001",42)>0 && strstr(buf,"reader=unverified"));
    r.last_result=0;
    int n=FORMAT(active,20,1,"PPSA00001",42);
    assert(n>0 && n==(int)strlen(buf) && strstr(buf,"bridge=active"));
    assert(strstr(buf,"game_samples=31") && strstr(buf,"slot_2 active=1 native=1"));
    assert(!strstr(buf,"SECRET") && !strstr(buf,"123456789") && !strstr(buf,"pid="));
    assert(strstr(buf,"sample_counts=all_handles") && strstr(buf,"matched_calls=17"));
    assert(strstr(buf,"other_handle_calls=14") && strstr(buf,"read_calls=13"));
    assert(!strstr(buf,"0x1000") && !strstr(buf,"0x2000"));
    assert(!save_support_report(buf,n));
    assert(save_support_report(buf,-1)!=0);
    char check[1024]={0};
    FILE *f=fopen(SUPPORT_REPORT,"r");assert(f);
    assert(fread(check,1,sizeof check,f)==(size_t)n && !memcmp(check,buf,n));
    fclose(f);
    return 0;
}
"""
        self.compile_report(program)

    def test_distinct_launches(self):
        result = self.compare(last=LAST.replace("pid=42", "pid=43"))
        for evidence in ["Mismatch", "14.42", "DS4 connected", "sessions 0"]:
            self.assertIn(evidence, result)
        self.assertNotIn("memory permission", result)
        self.assertIn("Cannot confirm", self.compare())

    def test_identity_and_pending_title(self):
        pending = "pending_title_id=PPSA00001\n" + STATUS
        self.assertIn("process agree", self.compare(pending))
        self.assertIn("pending title PPSA00001", self.compare(pending))
        self.assertIn("memory permission", self.compare(pending))
        self.assertNotIn("Active bridge", self.compare(pending.replace("active=0", "active=1")))
        self.assertIn("Mismatch", self.compare(pending, LAST.replace("PPSA00001", "PPSA00002")))
        self.assertIn("Mismatch", self.compare(pending, LAST.replace("0.3.1-beta.1", "0.3.0")))
        self.assertIn("Cannot confirm", self.compare(pending, "pid=42\n" + LAST))
        self.assertIn("do not match", self.compare("status_helper_version=0.3.0\n" + pending))

    def test_active_and_missing_reports(self):
        self.assertIn("missing", summary.summarize(self.folder)[0])
        active = STATUS.replace("UNKNOWN", "PPSA00001").replace("stable=0", "stable=1")
        active = active.replace("bridge_active=0", "bridge_active=1").replace("waiting_game_ready", "active")
        active = "bridge_pid=42\nreader_ready=1\nbridge_ready=1\nbridge_snapshot_result=0\n" + active
        self.assertIn("Active bridge", self.compare(active))
        for old, new in (("bridge_ready=1", "bridge_ready=0"), ("bridge_pid=42", "bridge_pid=41"),
                         ("bridge_snapshot_result=0", "bridge_snapshot_result=-1")):
            self.assertNotIn("Active bridge", self.compare(active.replace(old, new)))
        self.assertIn("incomplete", self.compare(last=LAST[:-1]))
        self.assertIn("incomplete", self.compare(STATUS[:-3]))
        self.assertIn("No verified", self.compare(STATUS.replace("live=1", "live=0")))
        self.assertIn("No valid", self.compare(STATUS.replace("snapshot_result=0", "snapshot_result=-1")))
        self.assertIn("incomplete", self.compare("x" * 65536 + STATUS))

    def test_heartbeat_and_states(self):
        def at(epoch):
            return self.compare("status_capture_epoch=2000\n" + STATUS.replace(
                "pid=20\n", f"pid=20\nheartbeat_epoch={epoch}\n"))
        self.assertIn("Stale", at(1000))
        self.assertIn("Stale", at(2002))
        self.assertIn("DS4 connected", at(2001))
        self.assertIn("DS4 connected", at(1980))
        self.assertIn("Native PS4", self.compare(STATUS.replace("waiting_game_ready", "native_ps4_passthrough")))
        self.assertIn("Waiting for a game", self.compare(STATUS.replace("waiting_game_ready", "waiting_for_game")))

    def test_private_and_untrusted_lines(self):
        noise = "user_id=SECRET\naddress=SECRET\nreader_buttons=SECRET\n"
        result = self.compare(noise + STATUS, noise + LAST.replace("PPSA00001", "SECRET"))
        self.assertNotIn("SECRET", result)
        self.assertNotIn("pid=", result)
        self.assertIn("incomplete", self.compare("\0" + STATUS))

    def test_helper_app_identity_and_save(self):
        source = (ROOT / "payload/game_pad_bridge_status_main.c").read_text()
        program = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "supervisor_identity.h"
typedef struct { char title_id[14]; } app_info_t;
static int queries, bad, notices;
static int sceKernelGetAppInfo(pid_t pid, app_info_t *info) {
    ++queries; assert(pid == 42);
    strcpy(info->title_id, bad == 2 ? "PPSA0000\n" : "PPSA00001");
    return bad == 1 ? -1 : 0;
}
static int32_t sceKernelSendNotificationRequest(int a, void *r, size_t n, int b) {
    assert(!a && !b && n == 3120);
    const char *msg=(char *)r+45;
    assert(strstr(msg, notices == 0 ? "PoorDS4-report.txt" :
                       notices == 1 ? "detailed status saved" : "could not be saved"));
    ++notices; return 0;
}
static int fault, closed, renamed;
#define STATUS_REPORT_TMP "temp"
#define STATUS_REPORT "result"
#define ferror(f) (fault==1)
#define fflush(f) (fault==2 ? -1 : 0)
#define fclose(f) (++closed, fault==3 ? -1 : 0)
#define rename(a,b) (++renamed, fault==4 ? -1 : 0)
static int export_status_report(FILE *f) {return fault==5 ? -1 : 0;}
"""
        for kind, name in [("int", "pending_app_title"), ("void", "notify_status_saved"),
                           ("int", "finish_status_report")]:
            program += "static " + kind + " " + function(source, name) + "\n"
        program += r"""
int main(void) {
    char id[15]={0};
    const char *ok="pid=20\nstate=waiting_game_ready\ngame_pid=42\n";
    assert(!pending_app_title(ok,-1,id));
    assert(!pending_app_title(ok,42,id));
    assert(!pending_app_title("\nstate=active\ngame_pid=42\n",20,id));
    assert(!pending_app_title("\nstate=waiting_game_ready\ngame_pid=-1\n",20,id));
    assert(!pending_app_title("\nstate=waiting_game_ready\ngame_pid=42\ngame_pid=43\n",20,id));
    assert(!queries);
    bad=1;assert(!pending_app_title(ok,20,id));
    bad=2;assert(!pending_app_title(ok,20,id));
    bad=0;assert(pending_app_title(ok,20,id) && !strcmp(id,"PPSA00001"));
    notify_status_saved(2);notify_status_saved(1);notify_status_saved(0);assert(notices==3);
    for(fault=0; fault<=5; fault++) {
        int stream=0; closed=renamed=0;
        int saved=finish_status_report(NULL,&stream);
        assert(closed==1 && renamed==(fault==0 || fault>=4));
        assert((saved==0)==(fault==0 || fault==5));
        assert((stream==0)==(fault==0 || fault==3 || fault==4));
    }
    return 0;
}
"""
        self.compile_report(program)

    def compile_report(self, program):
        src, exe = self.folder / "report.c", self.folder / "report.exe"
        src.write_text(program)
        subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11",
                        "-I", str(ROOT / "payload"), str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=self.folder, check=True, timeout=10)
