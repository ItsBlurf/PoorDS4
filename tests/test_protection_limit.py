# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the 14.x permission recovery against a modeled kernel map.

The production header and remote calls are compiled unchanged. Kernel memory
is a local array. This does not prove the layout on a console.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from fixture_support import function

ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
PAYLOAD = ROOT / "payload"

MODEL = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include "sys/mman.h"
#define SYS_mprotect 74
#define KBASE UINT64_C(0xffff800000100000)
#define GAME INT64_C(0x200000000)
#define PAGE 0x4000
enum { NODES=24, SIZE=0x180, PID=94 };
static uint8_t memory[NODES][SIZE], before[NODES][SIZE];
static unsigned nodes, reads, writes, lookups, calls, image_checks;
static unsigned fail_read, fail_write, silent_write, moved_at, change_at, replace_at;
static uint32_t firmware;
static int enforce, last_protection;

static uint64_t node_address(unsigned n) { return KBASE + n * (uint64_t)SIZE; }
static void put(unsigned n, unsigned at, uint64_t value, unsigned size) {
    memcpy(&memory[n][at], &value, size);
}
static uint64_t get(unsigned n, unsigned at, unsigned size) {
    uint64_t value = 0;
    memcpy(&value, &memory[n][at], size);
    return value;
}
static uint8_t *kernel(uint64_t address, size_t size) {
    assert(address >= KBASE && address + size <= KBASE + sizeof(memory));
    return (uint8_t *)memory + (address - KBASE);
}
static int kernel_copyout(intptr_t from, void *to, size_t size) {
    if (++reads == fail_read) return -1;
    if (reads == change_at) put(0, 0x64, 1, 2);
    memcpy(to, kernel((uint64_t)from, size), size);
    return 0;
}
static int kernel_copyin(const void *from, intptr_t to, size_t size) {
    assert(size == 2 && ((uint64_t)to - KBASE) % SIZE == 0x66);
    if (++writes == fail_write) return -1;
    if (writes != silent_write) memcpy(kernel((uint64_t)to, size), from, size);
    return 0;
}
intptr_t kernel_get_vmem_entry(pid_t pid, intptr_t address) {
    assert(pid == PID);
    ++lookups;
    for (unsigned n = 0; n < nodes; n++)
        if ((uint64_t)address >= get(n,0x20,8) && (uint64_t)address < get(n,0x28,8))
            return (intptr_t)node_address(lookups == replace_at ? n + 1 : n);
    return 0;
}
int wireless_ds4_game_bridge_image_state(pid_t pid) {
    assert(pid == PID);
    return ++image_checks == moved_at;
}
static uint32_t kernel_get_fw_version(void) { return firmware; }
static void add(uint64_t start, uint64_t end, unsigned protection, unsigned maximum) {
    unsigned n = nodes++;
    memset(memory[n], 0xa5, SIZE);
    put(n,0x08,node_address(n+1),8);
    put(n,0x20,start,8); put(n,0x28,end,8);
    put(n,0x64,protection,2); put(n,0x66,maximum,2);
}
static void reset(uint32_t version) {
    memset(memory, 0, sizeof(memory));
    nodes=reads=writes=lookups=calls=image_checks=0;
    fail_read=fail_write=silent_write=moved_at=change_at=replace_at=0;
    firmware=version; enforce=1; last_protection=-1;
}
static void save(void) { memcpy(before, memory, sizeof(memory)); }
static void unchanged(void) { assert(!writes && !memcmp(before, memory, sizeof(memory))); }
'''

RANGE = MODEL + r'''
#include "protection_limit.h"
static unsigned entries, changed;
static int widen(int current, int wanted, uint64_t pages) {
    changed = 0xdead;
    int r = poords4_widen_max_protection(PID, GAME, pages*PAGE, current, wanted, &entries, &changed);
    /* The write count is always set, and never above the entries examined. */
    assert(changed != 0xdead && changed <= entries);
    if (r >= 0) assert(changed == (unsigned)r);
    return r;
}
static void refused(int current, int wanted, uint64_t pages) {
    save(); assert(widen(current,wanted,pages) == -1); unchanged();
    assert(changed == 0); /* nothing written means nothing reported */
}
int main(void) {
    /* Our own new mapping. Only the two-byte limit may change. */
    reset(0); add(GAME, GAME+4*PAGE, 3, 3); save();
    assert(widen(3,5,3)==1 && entries==1 && writes==1 && get(0,0x66,2)==7);
    put(0,0x66,3,2); assert(!memcmp(before,memory,sizeof(memory)));

    /* A neighbor merged into the same entry, and unrelated GPU access. */
    reset(0); add(GAME-8*PAGE, GAME+64*PAGE, 0x33, 0x33);
    assert(widen(3,5,3)==1 && get(0,0x66,2)==0x37 && get(0,0x64,2)==0x33);

    /* A read-only import page. */
    reset(0); add(GAME, GAME+PAGE, 1, 1);
    assert(widen(1,3,1)==1 && get(0,0x66,2)==3 && get(0,0x64,2)==1);

    /* A split range changes only the entries that need it. */
    reset(0); add(GAME, GAME+PAGE, 3, 3); add(GAME+PAGE, GAME+2*PAGE, 3, 7);
    add(GAME+2*PAGE, GAME+4*PAGE, 3, 3); add(GAME+4*PAGE, GAME+5*PAGE, 3, 3);
    assert(widen(3,5,3)==2 && entries==3 && writes==2);
    assert(get(0,0x66,2)==7 && get(1,0x66,2)==7 && get(2,0x66,2)==7 && get(3,0x66,2)==3);

    /* The limit was not the cause. */
    reset(0); add(GAME, GAME+4*PAGE, 3, 7); save();
    assert(widen(3,5,3)==0 && entries==1 && changed==0); unchanged();

    /* A write already issued is still reported when a later entry fails its
     * recheck. The lookup for the second entry returns the wrong address. */
    reset(0); add(GAME, GAME+PAGE, 3, 3); add(GAME+PAGE, GAME+2*PAGE, 3, 3);
    replace_at=3; assert(widen(3,5,2)==-1 && entries==2 && writes==1 && changed==1 && get(0,0x66,2)==7);

    /* Every layout surprise leaves the kernel untouched. */
    reset(0); refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 3, 0); refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 3, 1); refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 1, 3); refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 7, 7); refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 3, 3); put(0,0x64,0x08010703,4); refused(3,5,1); /* one-byte fields */
    reset(0); add(GAME, GAME+PAGE, 3, 3); add(GAME+2*PAGE, GAME+4*PAGE, 3, 3); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); add(GAME+PAGE, GAME+3*PAGE, 1, 3); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); put(0,0x08,0,8); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); put(0,0x08,0x7fffffff0000,8); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); put(0,0x08,node_address(1)+4,8); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); put(0,0x08,node_address(0),8); refused(3,5,3);
    reset(0); add(GAME, GAME+PAGE+1, 3, 3); refused(3,5,1);
    reset(0); for(unsigned n=0;n<20;n++) add(GAME+n*PAGE,GAME+(n+1)*PAGE,3,3);
    refused(3,5,20); assert(widen(3,5,16)==16);

    /* Invalid requests stop before the first kernel read. */
    reset(0); add(GAME, GAME+PAGE, 3, 3); save();
    assert(poords4_widen_max_protection(0,GAME,PAGE,3,5,&entries,&changed)==-1 && !changed);
    assert(poords4_widen_max_protection(PID,0,PAGE,3,5,&entries,&changed)==-1);
    assert(poords4_widen_max_protection(PID,GAME,0,3,5,&entries,&changed)==-1);
    assert(poords4_widen_max_protection(PID,GAME+8,PAGE,3,5,&entries,&changed)==-1);
    assert(poords4_widen_max_protection(PID,GAME,PAGE+8,3,5,&entries,&changed)==-1);
    assert(poords4_widen_max_protection(PID,GAME,(size_t)-PAGE,3,5,&entries,&changed)==-1);
    assert(poords4_widen_max_protection(PID,GAME,PAGE,0,5,&entries,&changed)==-1);
    unchanged(); assert(!reads && !lookups);
    /* out_widened may be NULL: the write still happens, nothing dereferences it. */
    reset(0); add(GAME, GAME+PAGE, 3, 3);
    assert(poords4_widen_max_protection(PID,GAME,PAGE,3,5,&entries,NULL)==1 && writes==1 && get(0,0x66,2)==7);

    /* The game moved between checking and writing. */
    reset(0); add(GAME, GAME+PAGE, 3, 3); moved_at=1; refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 3, 3); add(GAME+PAGE, GAME+2*PAGE, 3, 3);
    replace_at=2; refused(3,5,1);
    reset(0); add(GAME, GAME+PAGE, 3, 3); change_at=2;
    assert(widen(3,5,1)==-1 && !writes && get(0,0x66,2)==3);

    /* Any failed access ends the attempt. */
    for (unsigned at=1; at<=2; at++) {
        reset(0); add(GAME, GAME+PAGE, 3, 3); fail_read=at; refused(3,5,1);
    }
    reset(0); add(GAME, GAME+PAGE, 3, 3); fail_read=3; assert(widen(3,5,1)==-1);
    reset(0); add(GAME, GAME+PAGE, 3, 3); fail_write=1;
    assert(widen(3,5,1)==-1 && get(0,0x66,2)==3);
    reset(0); add(GAME, GAME+PAGE, 3, 3); silent_write=1; assert(widen(3,5,1)==-1);
    return 0;
}
'''

REMOTE = MODEL + r'''
#include "protection_limit.h"
#define PROT_NONE 0
#define POORDS4_TARGET_PAGE_SIZE UINT64_C(0x4000)
static int always_refuse, stored;
static intptr_t slot_value;
static int64_t poords4_remote_syscall(pid_t pid, uint64_t number, const uint64_t a[6]) {
    assert(pid==PID && number==SYS_mprotect && a[0]%PAGE==0 && a[1]%PAGE==0);
    ++calls;
    if (always_refuse) return -1;
    for (unsigned n=0;n<nodes;n++) {
        if (a[0]+a[1]<=get(n,0x20,8) || a[0]>=get(n,0x28,8)) continue;
        if (enforce && (a[2] & ~get(n,0x66,2) & 7)) return -1;
        put(n,0x64,(get(n,0x64,2)&~7ull)|a[2],2);
    }
    last_protection=(int)a[2];
    return 0;
}
static int game_bridge_process_write(pid_t pid, intptr_t address, const void *source, size_t size) {
    assert(pid==PID && address==GAME+0x40 && size==sizeof(slot_value));
    assert(get(0,0x64,2)&2);
    memcpy(&slot_value,source,size); stored++;
    return 0;
}
static PoorDS4ProtectionRetry g_protection_retry;
static int64_t @MPROTECT@
static int @WRITE@
static int64_t rx(void) {
    return poords4_remote_mprotect(PID, GAME, 3*PAGE, 3, 5);
}
static void begin(uint32_t version, unsigned protection, unsigned maximum) {
    reset(version); add(GAME, GAME+4*PAGE, protection, maximum); save();
    always_refuse=stored=0; slot_value=0;
    g_protection_retry=(PoorDS4ProtectionRetry){0};
}
static void no_kernel_access(void) { assert(!reads && !writes && !lookups); }
int main(void) {
    static const uint32_t earlier[] = {0x03000000,0x04510000,0x05100000,0x06020004,
        0x07610000,0x08600004,0x09600000,0x10010000,0x11600005,0x12000000,0x12400009,
        0x12600000,0x12700000,0x13000000,0x13200000,0x13420000,0x13600000};
    static const uint32_t newer[] = {0x14000000,0x14100003,0x14200000,0x14220000,
        0x14230000,0x14400000,0x14420001};
    const intptr_t gateway=0x1234;
    int64_t stages[9];

    /* Through 13.60 there is one request and no access to the kernel map,
     * whether it succeeds or fails. */
    for (unsigned i=0;i<sizeof(earlier)/sizeof(*earlier);i++) {
        begin(earlier[i],3,3); enforce=0;
        assert(rx()==0 && calls==1 && last_protection==5); no_kernel_access();
        begin(earlier[i],3,3);
        assert(rx()==-1 && calls==1); no_kernel_access(); unchanged();
        begin(earlier[i],1,1); enforce=0;
        assert(!poords4_remote_cow_write(PID,GAME+0x40,&gateway,sizeof(gateway),1,stages));
        assert(calls==2 && stored==1 && last_protection==1); no_kernel_access();
        begin(earlier[i],1,1);
        assert(poords4_remote_cow_write(PID,GAME+0x40,&gateway,sizeof(gateway),1,stages)==-1);
        assert(calls==1 && !stored && stages[4]==-1 && stages[6]==-1); no_kernel_access();
        assert(!g_protection_retry.refused);
    }
    for (unsigned i=0;i<sizeof(newer)/sizeof(*newer);i++) {
        /* Refused once, corrected, accepted. */
        begin(newer[i],3,3);
        assert(rx()==0 && calls==2 && writes==1 && last_protection==5);
        assert(g_protection_retry.refused==1 && g_protection_retry.recovered==1 &&
               g_protection_retry.entries==1 && g_protection_retry.widened==1);
        /* A runtime that already allows it keeps the original path. */
        begin(newer[i],3,7);
        assert(rx()==0 && calls==1); no_kernel_access();
        /* A different refusal is not repeated. */
        begin(newer[i],3,7); always_refuse=1;
        assert(rx()==-1 && calls==1); unchanged();
        assert(g_protection_retry.refused==1 && !g_protection_retry.recovered);
        begin(newer[i],3,3); always_refuse=1;
        assert(rx()==-1 && calls==2 && writes==1 && !g_protection_retry.recovered);
        begin(newer[i],3,0);
        assert(rx()==-1 && calls==1); unchanged();
        /* A read-only import returns to its original access. */
        begin(newer[i],1,1);
        assert(!poords4_remote_cow_write(PID,GAME+0x40,&gateway,sizeof(gateway),1,stages));
        assert(calls==3 && stored==1 && slot_value==gateway && last_protection==1);
        assert(get(0,0x64,2)==1 && get(0,0x66,2)==3);
        /* The next import on that page needs no second correction. */
        unsigned done=writes;
        assert(!poords4_remote_cow_write(PID,GAME+0x40,&gateway,sizeof(gateway),1,stages));
        assert(writes==done && calls==5 && get(0,0x64,2)==1);
        begin(newer[i],3,3);
        assert(!poords4_remote_cow_write(PID,GAME+0x40,&gateway,sizeof(gateway),3,stages));
        assert(calls==2 && last_protection==3); no_kernel_access();
    }
    return 0;
}
'''


REPORT = r'''
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
@STRUCT@
static PoorDS4ProtectionRetry g_protection_retry;
static char captured[256];
static void report_printf(int fd, const char *format, ...) {
    (void)fd;
    va_list ap; va_start(ap, format);
    vsnprintf(captured + strlen(captured), sizeof(captured) - strlen(captured), format, ap);
    va_end(ap);
}
@REPORT@
int main(void) {
    /* Nothing refused: silent, and the counters are still cleared. */
    g_protection_retry = (PoorDS4ProtectionRetry){0};
    captured[0] = 0; report_protection_retry(1, "code");
    assert(captured[0] == 0);
    /* Fully recovered reports result=0, the exact line, then resets. */
    g_protection_retry = (PoorDS4ProtectionRetry){2, 2, 3, 3};
    captured[0] = 0; report_protection_retry(5, "slot");
    assert(!strcmp(captured, "slot_mprotect_widen result=0 refused=2 entries=3 widened=3\n"));
    /* The line must never masquerade as the final result= line. */
    assert(strncmp(captured, "result=", 7) != 0 && !strstr(captured, "\nresult="));
    captured[0] = 0; report_protection_retry(5, "slot");
    assert(captured[0] == 0);
    /* A refusal that was not recovered reports result=-1. */
    g_protection_retry = (PoorDS4ProtectionRetry){1, 0, 1, 0};
    captured[0] = 0; report_protection_retry(1, "code");
    assert(!strcmp(captured, "code_mprotect_widen result=-1 refused=1 entries=1 widened=0\n"));
    /* Partial recovery is still a failure. */
    g_protection_retry = (PoorDS4ProtectionRetry){2, 1, 2, 2};
    captured[0] = 0; report_protection_retry(1, "slot");
    assert(strstr(captured, "result=-1 refused=2 entries=2 widened=2\n"));
    return 0;
}
'''


class ProtectionLimitTests(unittest.TestCase):
    def compile_and_run(self, program):
        with tempfile.TemporaryDirectory() as tmp:
            # Windows has no sys/mman.h. The values are the console's.
            (Path(tmp) / "sys").mkdir()
            (Path(tmp) / "sys/mman.h").write_text(
                "#pragma once\n#define PROT_READ 1\n#define PROT_WRITE 2\n#define PROT_EXEC 4\n")
            c, exe = Path(tmp) / "limit.c", Path(tmp) / "limit.exe"
            c.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                            "-Wno-unused-variable", "-I", tmp, "-I", str(PAYLOAD),
                            str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)

    def test_kernel_map_checks(self):
        self.compile_and_run(RANGE)

    def test_firmware_paths(self):
        source = (PAYLOAD / "wireless_ds4.c").read_text(encoding="utf-8")
        self.compile_and_run(
            REMOTE.replace("@MPROTECT@", function(source, "poords4_remote_mprotect"))
                  .replace("@WRITE@", function(source, "poords4_remote_cow_write")))

    def test_report_line(self):
        header = (PAYLOAD / "protection_limit.h").read_text(encoding="utf-8")
        struct = header[header.index("typedef struct {"):
                        header.index("} PoorDS4ProtectionRetry;") + len("} PoorDS4ProtectionRetry;")]
        source = (PAYLOAD / "wireless_ds4.c").read_text(encoding="utf-8")
        self.compile_and_run(
            REPORT.replace("@STRUCT@", struct)
                  .replace("@REPORT@", "static void " + function(source, "report_protection_retry")))

    def test_every_request_is_covered(self):
        """Only the final restore may call mprotect without the recovery."""
        source = (PAYLOAD / "wireless_ds4.c").read_text(encoding="utf-8")
        direct = [function(source, name).count("SYS_mprotect")
                  for name in ("poords4_remote_mprotect", "poords4_remote_cow_write")]
        self.assertEqual(direct, [2, 1])
        self.assertEqual(len(re.findall(r"\bSYS_mprotect\b", source)), 3)
        self.assertIn("SYS_mprotect, restore_args",
                      re.sub(r"\s+", " ", function(source, "poords4_remote_cow_write")))

    def test_call_sites_pass_the_right_arguments(self):
        """Pin the current access and the target of each recovered request, so a
        wrong argument at a call site fails here rather than only on a console."""
        source = (PAYLOAD / "wireless_ds4.c").read_text(encoding="utf-8")
        flat = re.sub(r"\s+", " ", source)
        # The RX request: our fresh RW code mapping, raised to RX.
        self.assertIn("poords4_remote_mprotect( target, code_address, code_mapping_size, "
                      "PROT_READ | PROT_WRITE, PROT_READ | PROT_EXEC)", flat)
        # The import-slot request: the page's own saved access, raised to RW.
        cow = re.sub(r"\s+", " ", function(source, "poords4_remote_cow_write"))
        self.assertIn("poords4_remote_mprotect( pid, (intptr_t)target_page, "
                      "(size_t)POORDS4_TARGET_PAGE_SIZE, final_protection, PROT_READ | PROT_WRITE)", cow)
        # Each recovered request is reported; the final restore is not recovered.
        self.assertEqual(flat.count('report_protection_retry(report_fd, "code")'), 1)
        self.assertEqual(flat.count('report_protection_retry(report_fd, "slot")'), 2)
        # The 14.x slot-stage failure still notifies the tester.
        main = (PAYLOAD / "game_pad_bridge_main.c").read_text(encoding="utf-8")
        unsafe = main[main.index("install_result == POORDS4_GAME_BRIDGE_UNSAFE_RETRY) {"):]
        unsafe = unsafe[:unsafe.index("wait_for_game_exit_or_stop")]
        self.assertIn("save_skipped_report", unsafe)
        self.assertIn("game_bridge_notify(g_skipped_report.notice)", unsafe)
        self.assertIn("(startup_firmware >> 24) == 0x14", unsafe)


if __name__ == "__main__":
    unittest.main()
