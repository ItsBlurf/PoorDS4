# SPDX-License-Identifier: GPL-3.0-or-later
"""Supervisor-side diagnostics: read-failure reason classification and the
granular remote-allocation stage report. These are observability helpers only;
they never change whether input is accepted or how memory is allocated. The
producer and the remote syscalls are explicit host models, no console input."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function

ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))


class ReaderDiagnostics(unittest.TestCase):
    def test_read_fail_reason_and_map_stage(self):
        source = (ROOT / "payload/wireless_ds4.c").read_text()
        start = source.rfind("typedef struct {", 0, source.index("} RemotePadReaderArgs;"))
        reader_types = source[start:source.index("} RemotePadReaderArgs;")
                               + len("} RemotePadReaderArgs;")]
        program = r'''
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
/* PS5's sys/mman.h is unavailable on the host; the values are irrelevant here
 * because the mocked remote syscall ignores them. */
#define PROT_READ 1
#define PROT_WRITE 2
#define PROT_EXEC 4
#define MAP_PRIVATE 2
#define MAP_ANON 0x1000
#define __PROSPERO__ 1
#include "wireless_ds4.h"
#include "pad_types.h"
#define POORDS4_REMOTE_PAD_CAPACITY 256
''' + reader_types + r'''
#define CHECK(x) do{if(!(x)){fprintf(stderr,"line=%d check=%s\n",__LINE__,#x);return 1;}}while(0)

/* ---- read-failure reason diagnostic ---- */
static struct { uint32_t last_reason; uint32_t last_seq; uint32_t counts[5]; } g_reader_read_diag;
''' + 'static void ' + function(source, 'reader_read_note') + r'''
''' + 'uint32_t ' + function(source, 'wireless_ds4_reader_read_diag') + r'''
static RemotePadReaderArgs fixture;
static int copyout_fail;
static int remote_reader_copyout(pid_t pid, intptr_t address, void *out, size_t size){
 (void)pid;
 if(copyout_fail) return -1;
 intptr_t base=(intptr_t)&fixture;
 if(address==base && size==sizeof fixture){ memcpy(out,&fixture,sizeof fixture); return 0; }
 if(size==sizeof(uint32_t)){ uint32_t s=fixture.seq; memcpy(out,&s,size); return 0; }
 return -1;
}
''' + 'int ' + function(source, 'wireless_ds4_remote_reader_read') + r'''

/* ---- remote-allocation stage diagnostic ---- */
#define SYS_mmap 477u
#define SYS_mlock 203u
#define SYS_munmap 73u
static int mmap_fails, mlock_fails;
static int64_t poords4_remote_syscall(pid_t pid, uint64_t number, const uint64_t args[6]){
 (void)pid; (void)args;
 if(number==SYS_mmap) return mmap_fails ? -1 : (int64_t)0x0000000900000000ll;
 if(number==SYS_mlock) return mlock_fails ? -1 : 0;
 if(number==SYS_munmap) return 0;
 return -1;
}
static struct { int stage; int64_t mmap_result; int64_t mlock_result; } g_remote_map_diag;
''' + 'static int ' + function(source, 'poords4_remote_map') + r'''

static uint32_t reason(void){ uint32_t c[5]; return wireless_ds4_reader_read_diag(c); }
static void reset_fixture(void){
 memset(&fixture,0,sizeof fixture); copyout_fail=0;
 fixture.ready=1; fixture.pad_handle=7; fixture.seq=2; fixture.last_result=0;
}
static int read_reasons(void){
 ScePadData pad; uint32_t seq;
 /* NULL args -> ARGS */
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,0,sizeof pad,&seq)==-1);
 CHECK(reason()==POORDS4_READ_FAIL_ARGS);
 /* coherent, ready -> success/NONE */
 reset_fixture();
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,&pad,sizeof pad,&seq)==0);
 CHECK(reason()==POORDS4_READ_FAIL_NONE && seq==2);
 /* odd sequence never stabilizes -> UNSTABLE */
 reset_fixture(); fixture.seq=3;
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,&pad,sizeof pad,&seq)==-1);
 CHECK(reason()==POORDS4_READ_FAIL_UNSTABLE);
 /* coherent but not ready -> NOT_READY */
 reset_fixture(); fixture.ready=0;
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,&pad,sizeof pad,&seq)==-1);
 CHECK(reason()==POORDS4_READ_FAIL_NOT_READY);
 /* coherent, ready, but reader reported an error -> NOT_READY */
 reset_fixture(); fixture.last_result=-1;
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,&pad,sizeof pad,&seq)==-1);
 CHECK(reason()==POORDS4_READ_FAIL_NOT_READY);
 /* cross-process copy fails -> COPYOUT */
 reset_fixture(); copyout_fail=1;
 CHECK(wireless_ds4_remote_reader_read(1,(intptr_t)&fixture,&pad,sizeof pad,&seq)==-1);
 CHECK(reason()==POORDS4_READ_FAIL_COPYOUT);
 /* counts accumulate per reason */
 uint32_t c[5]; (void)wireless_ds4_reader_read_diag(c);
 CHECK(c[POORDS4_READ_FAIL_ARGS]>=1 && c[POORDS4_READ_FAIL_UNSTABLE]>=1 &&
       c[POORDS4_READ_FAIL_NOT_READY]>=2 && c[POORDS4_READ_FAIL_COPYOUT]>=1);
 return 0;
}
static int map_stages(void){
 intptr_t addr=0;
 mmap_fails=0; mlock_fails=0;
 CHECK(poords4_remote_map(1,0x4000,&addr)==0 && g_remote_map_diag.stage==0 && addr!=0);
 mmap_fails=1; mlock_fails=0; addr=0;
 CHECK(poords4_remote_map(1,0x4000,&addr)==-1 && g_remote_map_diag.stage==1 && addr==0);
 mmap_fails=0; mlock_fails=1; addr=0;
 CHECK(poords4_remote_map(1,0x4000,&addr)==-1 && g_remote_map_diag.stage==2 && addr==0);
 return 0;
}
int main(void){
 int failed = read_reasons() + map_stages();
 printf("reader diagnostics: read-failure reasons and alloc stages classified; failed=%d\n", failed);
 return failed ? 1 : 0;
}
'''
        with tempfile.TemporaryDirectory(prefix="reader-diag-") as tmp:
            src, exe = Path(tmp) / "diag.c", Path(tmp) / "diag.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-Wall", "-Wextra", "-I", str(ROOT / "payload"),
                            str(src), "-o", str(exe)], check=True, timeout=60)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
