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
reader_ready=1
reader_stop=0
reader_last_result=0
reader_seq=24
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
#ifndef O_NONBLOCK
#define O_NONBLOCK 0
#endif
#include "report_files.h"
""" + "static int " + function(source, "save_support_report") + r"""
#define SNAP(state,game,session) "pid=20\nheartbeat_epoch=120\nversion=" POORDS4_VERSION \
    "\nstate=" state "\ngame_pid=" game "\nsessions=" session "\nreader_pid=33\n" \
    "output_frames=0\nreader_args=0x1000\nbridge_args=0x2000\nsource_user=SECRET\nreport_complete=1\n"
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
    /* A later successful session takes precedence over an old failure.
     * Sample firmware labels only, not a simulation of console startup. */
    {
        const uint32_t versions[]={0x06020004,0x08600004,0x10010000,0x11600005,
            0x12400009,0x13600000,0x14000000,0x14100003,0x14200000,
            0x14220000,0x14230000,0x14400000,0x14420001};
        PoorDS4GameBridgeStatus mixed=b;
        mixed.client_binding_available=1;
        mixed.slots[0].active=1;
        mixed.slots[0].read_calls=7;
        mixed.slots[1].read_calls=11;
        for (size_t i=0;i<sizeof(versions)/sizeof(versions[0]);i++) {
            assert(support_format(buf,sizeof buf,121,versions[i],active,20,1,
                "PPSA99058",&r,&mixed,42,LAST_RECORD("42"),120)>0);
            assert(strstr(buf,"bridge=active\n") && strstr(buf,"reader=connected\n"));
            assert(strstr(buf,"slot_1 active=1 native=0 simulated=0 packets=0 state_calls=0 read_calls=7\n"));
            assert(strstr(buf,"slot_2 active=1 native=1 simulated=0 packets=0 state_calls=0 read_calls=11\n"));
            assert(!strstr(buf,"recent_setup=") && !strstr(buf,"pending_title_id="));
        }
    }
    assert(!strstr(buf,"SECRET"));
    assert(PENDING("result=0\n" LAST_RECORD("42"),120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING("firmware=0x14420001\n" LAST_RECORD("42"),120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("43"),120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42"),122)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42") "extra",120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(PENDING(LAST_RECORD("42") "pid=42\n",120)>0 && strstr(buf,"recent_setup=unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,122,0x14420001,waiting,"PPSA99058"),"unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,121,0x14220001,waiting,"PPSA99058"),"unconfirmed"));
    assert(!strcmp(support_recent_setup(LAST_RECORD("42"),1,121,0x14420001,waiting,"PPSA00001"),"unconfirmed"));
    const char *multi=SNAP("waiting_for_unique_game\nwait_reason=multiple_games\nwait_reports=5\nwait_checks=23\nwait_observed_ms=20100","-1","0");
    const char *badlist=SNAP("waiting_for_unique_game\nwait_reason=incomplete_list","-1","0");
    assert(!support_same_capture(multi,badlist,20,121));
    assert(FORMAT(multi,20,1,"PPSA99058",42)>0 && strstr(buf,"wait_reason=multiple_games\n"));
    assert(!strstr(buf,"PPSA99058") && !strstr(buf,"recent_setup="));
    assert(strstr(buf,"wait_reports=5\n") && strstr(buf,"sessions=0\noutput_frames=0\n"));
    assert(strstr(buf,"wait_checks=23\nwait_observed_ms=20100\nheartbeat_epoch=120\n"));
    assert(strstr(buf,"captured_epoch=121\n"));
    assert(strstr(buf,"reader_seq=2\n") && strstr(buf,"reader_last_result=0\n"));
    unsigned long long value;
    assert(support_count("n=0\n","n=",&value) && value==0);
    assert(!support_count("n=1\nn=0\n","n=",&value));
    assert(!support_count("n=-1\n","n=",&value));
    assert(!support_count("n=18446744073709551616\n","n=",&value));
    assert(FORMAT(badlist,20,1,NULL,-1)>0 && strstr(buf,"wait_reason=incomplete_list\n"));
    assert(FORMAT(multi,20,0,NULL,-1)>0 && !strstr(buf,"wait_reason="));
    assert(!strstr(buf,"sessions=") && !strstr(buf,"reader_seq="));
    assert(!strstr(buf,"heartbeat_epoch=") && !strstr(buf,"wait_checks="));
    assert(!strcmp(support_wait_reason("\nwait_reason=SECRET\n"), "unknown"));
    assert(!strcmp(support_wait_reason("\nwait_reason=multiple_apps\nwait_reason=list_limit\n"), "unknown"));
    assert(FORMAT(waiting,20,1,"PPSA99058",42)>0);
    assert(!strstr(buf,"wait_reason="));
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

    def test_automatic_failure_photo_and_file(self):
        self.compile_report(r"""
#define _GNU_SOURCE
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <sys/stat.h>
#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif
#ifndef O_NONBLOCK
#define O_NONBLOCK 0
#endif
#ifdef _WIN32
#include <windows.h>
/* Match POSIX replacement of an existing destination. */
#define rename(src,dst) (MoveFileExA((src),(dst),MOVEFILE_REPLACE_EXISTING) ? 0 : -1)
#endif
#define POORDS4_DATA_DIR "."
#include "skipped_report.h"
#define LAST "./game-pad-bridge-last.txt"
#define MAKE(pid, title, result) "pid=" pid "\nfirmware=0x14420001\npoords4_version=" POORDS4_VERSION \
    "\ngame_title_id=" title "\nuser=SECRET\nerror=code_mprotect_rx\nresult=" result "\n"
static time_t store(const char *s) {
    FILE *f=fopen(LAST,"wb");assert(f);
    assert(fputs(s,f)>=0 && fclose(f)==0);
    struct stat st; assert(!stat(LAST,&st));return st.st_mtime;
}
int main(void) {
#ifdef _WIN32
    /* Console file descriptors do not translate newlines. */
    assert(_set_fmode(_O_BINARY)==0);
#endif
    const char *app="PPSA34015";
    PoorDS4RemoteReaderStatus r={0};r.ready=1;r.connected=1;r.seq=28;
    r.read_success_frames=2744;r.buttons=123456789;r.owner_pid=78910;
    SkippedReport photo={0};
#define msg photo.notice
    char file[1024], tmp[128];
    time_t t=store(MAKE("57","PPSA34015","-1"));
#define RUN(title,when) save_skipped_report(&photo,0x14420001,when,57,title,16,-1,&r,0,0)
    assert(RUN(app,t) && strstr(msg,"14.42") && strstr(msg,app));
    assert(strstr(msg,"Memory permission failed") && strstr(msg,"16 tries"));
    assert(strstr(msg,"PoorDS4-failure.txt") && !strstr(msg,"SECRET"));
    assert(read_text(POORDS4_FAILURE_REPORT,file,sizeof(file),NULL)>0);
    assert(strstr(file,"recent_setup=memory_permission_failed\nsetup_attempts=16\n"));
    assert(strstr(file,"reader_before_setup=connected\nqueued_before_setup=2744\n"));
    assert(!strstr(file,"SECRET") && !strstr(file,"123456789") && !strstr(file,"pid="));
    char state[512], share[1024];
#define CAPTURE(when,id) support_format(share,sizeof(share),when,0x14420001,state,20,1,id, \
    &r,NULL,-1,MAKE("57","PPSA34015","-1"),t)
#define SNAPSHOT() snprintf(state,sizeof(state),"pid=20\nstate=game_skipped\ngame_pid=57\n%s",photo.supervisor)
    SNAPSHOT();
    assert(CAPTURE(t,app)>0 && strstr(share,"recent_setup=memory_permission_failed\n"));
    assert(strstr(share,"setup_attempts=16\n") && !strstr(share,"SECRET"));
    assert(CAPTURE(t+121,app)>0 && strstr(share,"recent_setup=unconfirmed\n"));
    assert(CAPTURE(t-1,app)>0 && !strstr(share,"setup_attempts="));
    assert(CAPTURE(t,"PPSA12345")>0 && strstr(share,"recent_setup=unconfirmed\n"));
    assert(CAPTURE(t,NULL)>0 && !strstr(share,"recent_setup="));
    strcat(state,"setup_outcome=not_ready\n");
    assert(CAPTURE(t,app)>0 && strstr(share,"recent_setup=unconfirmed\n"));
    assert(strstr(photo.summary,"outcome=memory_permission_failed saved=1"));
    assert(!strstr(photo.summary,"SECRET") && !strstr(photo.summary,"pid="));
    for (unsigned ver=0;ver<256;ver++) {
        for(int result=-20;result<=2;result++) {
            assert(report_skipped_setup((ver<<24)|0x420001,result)==
                    (ver==0x14 && (result==-1 || result==0)));
        }
    }
    assert(report_skipped_setup(0x14100003,0));
    assert(report_skipped_setup(0x14420001,-1));
    assert(!report_skipped_setup(0x11600005,0));
    assert(!report_skipped_setup(0x14420001,1));
    assert(!report_skipped_setup(0x14100003,-4));
    /* Mixed outcomes like #69. A previous permission failure could
     * still be in the detailed file when a different attempt ends. */
    assert(save_skipped_report(&photo,0x14420001,t,57,app,13,0,&r,0,0));
    assert(!strstr(msg,"permission") && strstr(msg,"13 tries"));
    assert(strstr(photo.summary,"attempts=13 outcome=not_ready saved=1"));
    SNAPSHOT();
    assert(CAPTURE(t,app)>0 && strstr(share,"setup_attempts=13\nrecent_setup=unconfirmed\n"));
    assert(!strstr(share,"permission") && !strstr(share,"PRIVATE"));
    strcat(state,"setup_attempts=1\n");
    assert(CAPTURE(t,app)>0 && !strstr(share,"setup_attempts="));
    assert(read_text(POORDS4_FAILURE_REPORT,file,sizeof(file),NULL)>0);
    assert(strstr(file,"recent_setup=unconfirmed\nsetup_attempts=13\n"));
    assert(RUN(app,t+121) && !strstr(msg,"permission"));
    assert(RUN(app,t-1) && !strstr(msg,"permission"));
    assert(RUN("SECRET\nxx",t) && !strstr(msg,"SECRET") && strstr(msg,"Unknown app"));
    assert(RUN("PPSA00001",t) && !strstr(msg,"permission"));
    t=store(MAKE("59","PPSA34015","-1"));assert(RUN(app,t) && !strstr(msg,"permission"));
    t=store(MAKE("57","PPSA34015","1"));assert(RUN(app,t) && !strstr(msg,"permission"));
    t=store(MAKE("57","PPSA34015","-1") "error=code_mprotect_rx\n");
    assert(RUN(app,t) && !strstr(msg,"permission"));
    assert(!unlink(LAST));r.seq=27;
    assert(RUN(app,t) && !strstr(msg,"permission"));
    assert(read_text(POORDS4_FAILURE_REPORT,file,sizeof(file),NULL)>0);
    assert(strstr(file,"reader_before_setup=unverified\n") && strstr(file,"recent_setup=unconfirmed\n"));
    snprintf(tmp,sizeof(tmp),POORDS4_FAILURE_REPORT ".%d.tmp",(int)getpid());
    FILE *f=fopen(tmp,"wb");assert(f && fclose(f)==0);
    t=store(MAKE("57","PPSA34015","-1"));
    assert(!RUN(app,t) && strstr(msg,"File not saved") && strstr(msg,"Memory permission failed"));
    assert(strstr(photo.summary,"saved=0") && !strstr(photo.summary,"SECRET"));
    SNAPSHOT();
    assert(CAPTURE(t,app)>0 && strstr(share,"recent_setup=memory_permission_failed\n"));
    assert(read_text(POORDS4_FAILURE_REPORT,file,sizeof(file),NULL)>0);
    assert(strstr(file,"recent_setup=unconfirmed\n"));
    return 0;
}
""")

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

    def test_skipped_app_is_not_an_identification_or_controller_failure(self):
        skipped = ("pending_title_id=PPSA34015\n" + STATUS).replace(
            "waiting_game_ready", "game_skipped").replace(
            "reader_snapshot_result=0", "reader_snapshot_result=-1")
        matching = LAST.replace("PPSA00001", "PPSA34015")
        result = self.compare(skipped, matching)
        for part in ("skipped title PPSA34015", "Setup retries ended", "skips the controller",
                     "app was identified", "memory permission", "cannot establish player routing"):
            self.assertIn(part, result)
        self.assertNotIn("No valid controller snapshot", result)
        self.assertNotIn("DS4 connected", result)
        self.assertNotIn("app was identified", self.compare(skipped, LAST))
        self.assertNotIn("memory permission", self.compare(skipped, matching.replace("result=-1", "result=1")))
        self.assertNotIn("app was identified", self.compare(skipped, matching.replace("pid=42", "pid=45")))

    def test_skipped_summary_overrides_stale_attempt(self):
        text = ("status_capture_epoch=150\npending_title_id=PPSA00001\n" + STATUS).replace(
            "waiting_game_ready", "game_skipped").replace("pid=20\n",
            "pid=20\nheartbeat_epoch=149\nsetup_attempts=13\nsetup_outcome=not_ready\n"
            "setup_epoch=140\nsetup_title=PPSA00001\n")
        self.assertIn("Setup attempts 13", self.compare(text))
        self.assertIn("did not finish", self.compare(text))
        self.assertNotIn("memory permission", self.compare(text))
        for key, changed in (("setup_title=PPSA00001", "setup_title=PPSA33333"),
                             ("setup_epoch=140", "setup_epoch=1"),
                             ("setup_epoch=140", "setup_epoch=151"),
                             ("setup_attempts=13", "setup_attempts=0")):
            self.assertIn("could not be verified", self.compare(text.replace(key, changed)))
        self.assertIn("permission failure", self.compare(text.replace("not_ready", "memory_permission_failed")))

    def test_log_only_returns_complete_summary_lines(self):
        log = self.folder / "saved.log"
        item = ("[PoorDS4] TEST version=0.3.1-dev.7 firmware=0x14100003 title=PPSA01289 "
                "state=game_skipped attempts=13 outcome=not_ready saved=1")
        log.write_bytes(("PRIVATE\nPRIVATE " + item + "\r\n" + item + " PRIVATE\n" +
                         item.replace("not_ready", "PRIVATE") + "\n").encode())
        self.assertEqual(summary.log_summaries(log), [item])
        log.write_bytes(((item + "\n") * 12).encode())
        self.assertEqual(summary.log_summaries(log), [item] * 5)
        for value in ("", item, item + "\0\n", item.replace("PPSA01289", "PRIVATE") + "\n"):
            log.write_bytes(value.encode())
            self.assertIn("No complete", summary.log_summaries(log)[0])

    def test_active_and_missing_reports(self):
        self.assertIn("missing", summary.summarize(self.folder)[0])
        active = STATUS.replace("UNKNOWN", "PPSA00001").replace("stable=0", "stable=1")
        active = active.replace("bridge_active=0", "bridge_active=1").replace("waiting_game_ready", "active")
        active = "bridge_pid=42\nbridge_ready=1\nbridge_snapshot_result=0\n" + active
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

    def test_unknown_title_and_previous_build(self):
        waiting = STATUS.replace("waiting_game_ready", "waiting_for_unique_game")
        waiting = waiting.replace("game_pid=42", "game_pid=-1").replace("beta.1", "beta.2")
        (self.folder / "game-pad-bridge-first-failure.txt").write_text(LAST)
        result = self.compare(waiting)
        self.assertIn("First failure report is from a different build", result)
        self.assertIn("Last setup report is from a different build", result)
        self.assertIn("Consecutive observations 4", self.compare(
            waiting.replace("sessions=", "wait_reports=4\nsessions=")))
        for part in ("waiting_for_unique_game", "exact reason", "DS4 connected",
                     "sessions 0", "different build (0.3.1-beta.1)"):
            self.assertIn(part, result)
        for part in ("memory permission", "PPSA00001", "More than one game"):
            self.assertNotIn(part, result)
        for reason, message in (("multiple_games", "More than one game"),
                                ("multiple_apps", "More than one app"),
                                ("incomplete_list", "incomplete"),
                                ("inconsistent_list", "inconsistent"),
                                ("list_limit", "limit"), ("SECRET", "exact reason")):
            tagged = waiting.replace("sessions=", "wait_reason=" + reason + "\nsessions=")
            self.assertIn(message, self.compare(tagged))
            self.assertNotIn("SECRET", self.compare(tagged))

    def test_unverified_reader(self):
        for key, wrong in (("reader_ready=1", "0"), ("reader_stop=0", "1"),
                           ("reader_last_result=0", "-1"), ("reader_seq=24", "23"),
                           ("reader_seq=24", "0"), ("reader_seq=24", "4294967296")):
            for replacement in ("", key.split("=")[0] + "=" + wrong):
                result = self.compare(STATUS.replace(key, replacement))
                self.assertIn("unverified", result)
                self.assertNotIn("DS4 connected", result)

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
#define STATUS_REPORT "result"
#define ferror(f) (fault==1)
#define fflush(f) (fault==2 ? -1 : 0)
#define fclose(f) (++closed, fault==3 ? -1 : 0)
#define rename(a,b) ((void)(a), ++renamed, fault==4 ? -1 : 0)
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
        int saved=finish_status_report(NULL,&stream,"temp");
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
