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

    def test_distinct_launches(self):
        result = self.compare(last=LAST.replace("pid=42", "pid=43"))
        for evidence in ["Mismatch", "14.42", "DS4 connected", "memory permission", "Sessions 0"]:
            self.assertIn(evidence, result)
        self.assertIn("Cannot confirm", self.compare())

    def test_identity_and_pending_title(self):
        pending = "pending_title_id=PPSA00001\n" + STATUS
        self.assertIn("process agree", self.compare(pending))
        self.assertIn("Mismatch", self.compare(pending, LAST.replace("PPSA00001", "PPSA00002")))
        self.assertIn("Mismatch", self.compare(pending, LAST.replace("0.3.1-beta.1", "0.3.0")))
        self.assertIn("Cannot confirm", self.compare(pending, "pid=42\n" + LAST))
        self.assertIn("do not match", self.compare("status_helper_version=0.3.0\n" + pending))

    def test_active_and_missing_reports(self):
        self.assertIn("missing", summary.summarize(self.folder)[0])
        active = STATUS.replace("UNKNOWN", "PPSA00001").replace("stable=0", "stable=1")
        active = active.replace("bridge_active=0", "bridge_active=1").replace("waiting_game_ready", "active")
        self.assertIn("Active bridge", self.compare(active))
        self.assertIn("incomplete", self.compare(last=LAST[:-1]))
        self.assertIn("incomplete", self.compare(STATUS[:-3]))
        self.assertIn("No verified", self.compare(STATUS.replace("live=1", "live=0")))
        self.assertIn("No valid", self.compare(STATUS.replace("snapshot_result=0", "snapshot_result=-1")))
        self.assertIn("incomplete", self.compare("x" * 65536 + STATUS))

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
    assert(strstr(msg, notices ? "could not be saved" : "status saved"));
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
    notify_status_saved(1);notify_status_saved(0);assert(notices==2);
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
        src, exe = self.folder / "report.c", self.folder / "report.exe"
        src.write_text(program)
        subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11",
                        "-I", str(ROOT / "payload"), str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=10)
