# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the production 14.x vm_map max_protection widening on the host."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get("POORDS4_TEST_ROOT", ROOT)).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture_support import function  # noqa: E402

PROLOGUE = r'''
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

typedef int pid_t;
#define SYS_read 3
#define SYS_mprotect 74
#define POORDS4_KEKCALL_REMOTE_SYSCALL UINT64_C(0x500000027)

/* Model the target kernel's vm_map_entry fields at their 14.x offsets in a
 * fake kernel address space that also fits 32-bit host unsigned long. */
#define KERNEL_BASE UINT64_C(0x10000000)
#define KERNEL_SIZE 0x4000u
#define ENTRY_STRIDE 0x1000u

static uint8_t g_kernel[KERNEL_SIZE];

static uint64_t entry_addr(unsigned index)
{
    return KERNEL_BASE + (uint64_t)index * ENTRY_STRIDE;
}

static uint8_t *kernel_ptr(uint64_t address)
{
    return g_kernel + (size_t)(address - KERNEL_BASE);
}

static void put64(uint64_t address, uint64_t value)
{
    memcpy(kernel_ptr(address), &value, sizeof(value));
}

static void put16(uint64_t address, uint16_t value)
{
    memcpy(kernel_ptr(address), &value, sizeof(value));
}

static uint16_t peek16(uint64_t address)
{
    uint16_t value;
    memcpy(&value, kernel_ptr(address), sizeof(value));
    return value;
}

static uint32_t g_fw;
static unsigned long g_root;
static int g_lookup_fail;
static unsigned g_lookup_calls;
static int g_lookup_pid;
static uint64_t g_lookup_addr;
static uint64_t g_fail_copyout_addr;
static uint64_t g_fail_copyin_addr;
static unsigned g_copyout_calls, g_copyin_calls, g_outside_calls;
static uint64_t g_remote_result;
static unsigned g_remote_calls;
static uint64_t g_remote_pid, g_remote_number, g_remote_args, g_remote_op;
static uint16_t g_max_at_remote;
static char g_log[1024];
static unsigned g_log_calls;

static uint32_t model_get_fw_version(void) { return g_fw; }

static unsigned long model_get_vmem_entry(int pid, unsigned long addr)
{
    g_lookup_calls++;
    g_lookup_pid = pid;
    g_lookup_addr = (uint64_t)addr;
    return g_lookup_fail ? 0 : g_root;
}

static int kernel_address_valid(uint64_t address, size_t size)
{
    if (address < KERNEL_BASE)
        return 0;
    uint64_t offset = address - KERNEL_BASE;
    return offset <= KERNEL_SIZE && size <= KERNEL_SIZE - (size_t)offset;
}

static int model_copyout(intptr_t address, void *out, size_t size)
{
    g_copyout_calls++;
    uint64_t raw = (uint64_t)address;
    if (!kernel_address_valid(raw, size)) {
        g_outside_calls++;
        return -1;
    }
    if (g_fail_copyout_addr && raw == g_fail_copyout_addr)
        return -1;
    memcpy(out, kernel_ptr(raw), size);
    return 0;
}

static int model_copyin(const void *in, intptr_t address, size_t size)
{
    g_copyin_calls++;
    uint64_t raw = (uint64_t)address;
    if (!kernel_address_valid(raw, size)) {
        g_outside_calls++;
        return -1;
    }
    if (g_fail_copyin_addr && raw == g_fail_copyin_addr)
        return -1;
    memcpy(kernel_ptr(raw), in, size);
    return 0;
}

static uint64_t model_kekcall(uint64_t pid, uint64_t number,
                              uint64_t arguments, uint64_t a, uint64_t b,
                              uint64_t c, uint64_t operation)
{
    (void)a; (void)b; (void)c;
    g_remote_calls++;
    g_remote_pid = pid;
    g_remote_number = number;
    g_remote_args = arguments;
    g_remote_op = operation;
    if (g_root && kernel_address_valid(g_root + 0x66, sizeof(uint16_t)))
        g_max_at_remote = peek16(g_root + 0x66);
    return g_remote_result;
}

static void model_log(const char *format, ...)
{
    g_log_calls++;
    va_list args;
    va_start(args, format);
    vsnprintf(g_log, sizeof(g_log), format, args);
    va_end(args);
}

#define kernel_get_fw_version model_get_fw_version
#define kernel_get_vmem_entry model_get_vmem_entry
#define kernel_copyout model_copyout
#define kernel_copyin model_copyin
#define poords4_kekcall_bridge model_kekcall
#define klog_printf model_log
'''

MAIN = r'''
#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "line %d: %s\n", __LINE__, #condition); \
        return 1; \
    } \
} while (0)

#define ENTRY(index) entry_addr(index)

static void setup_entry(unsigned index, uint64_t start, uint16_t max_prot,
                        unsigned next_index)
{
    uint64_t base = entry_addr(index);
    put64(base + 0x08, next_index < 3 ? entry_addr(next_index) : 0);
    put64(base + 0x20, start);
    put16(base + 0x66, max_prot);
}

static void reset(void)
{
    memset(g_kernel, 0, sizeof(g_kernel));
    g_fw = UINT32_C(0x14420001);
    g_root = (unsigned long)ENTRY(0);
    g_lookup_fail = 0;
    g_lookup_calls = 0;
    g_lookup_pid = 0;
    g_lookup_addr = 0;
    g_fail_copyout_addr = 0;
    g_fail_copyin_addr = 0;
    g_copyout_calls = 0;
    g_copyin_calls = 0;
    g_outside_calls = 0;
    g_remote_result = 0;
    g_remote_calls = 0;
    g_remote_pid = g_remote_number = g_remote_args = g_remote_op = 0;
    g_max_at_remote = 0;
    g_log[0] = 0;
    g_log_calls = 0;
}

static void set_args(uint64_t args[6], uint64_t address, uint64_t length,
                     uint64_t prot)
{
    memset(args, 0, 6 * sizeof(*args));
    args[0] = address;
    args[1] = length;
    args[2] = prot;
}

int main(void)
{
    Poords4WidenDiag diag;
    uint64_t args[6];

    /* Firmware below 14.00 keeps the old path: no widening, no lookup. */
    reset();
    g_fw = UINT32_C(0x11600005);
    setup_entry(0, 0x1000, 3, 3);
    set_args(args, 0x1000, 0x4000, 5);
    g_remote_result = UINT64_C(0x1234);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0x1234);
    CHECK(!diag.applicable && diag.result == 0);
    CHECK(diag.entries == 0 && diag.widened == 0);
    CHECK(g_lookup_calls == 0 && g_copyin_calls == 0 && g_log_calls == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 3);
    CHECK(g_remote_calls == 1 && g_remote_pid == 59);
    CHECK(g_remote_number == SYS_mprotect);
    CHECK(g_remote_args == (uint64_t)(uintptr_t)args);
    CHECK(g_remote_op == POORDS4_KEKCALL_REMOTE_SYSCALL);
    CHECK(g_outside_calls == 0);

    /* 14.42 RW mapping upgraded to RX: max_protection 0x3 -> 0x7 first. */
    reset();
    setup_entry(0, 0x200b4000, 3, 3);
    set_args(args, 0x200b4000, 0x10000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == 0);
    CHECK(diag.entries == 1 && diag.widened == 1);
    CHECK(diag.first_max_before == 3 && diag.first_max_after == 7);
    CHECK(peek16(ENTRY(0) + 0x66) == 7);
    CHECK(g_max_at_remote == 7);
    CHECK(g_lookup_calls == 1 && g_lookup_pid == 59);
    CHECK(g_lookup_addr == UINT64_C(0x200b4000));
    CHECK(g_copyin_calls == 1 && g_remote_calls == 1);
    CHECK(g_log_calls == 1);
    CHECK(strstr(g_log, "remote mprotect max_protection") != NULL);
    CHECK(strstr(g_log, "result=0") != NULL);
    CHECK(strstr(g_log, "entries=1 widened=1") != NULL);
    CHECK(strstr(g_log, "first=0x3->0x7") != NULL);
    CHECK(g_outside_calls == 0);

    /* A mapping that already allows execute is not written again. */
    reset();
    setup_entry(0, 0x1000, 7, 3);
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == 0);
    CHECK(diag.entries == 1 && diag.widened == 0);
    CHECK(diag.first_max_before == 7 && diag.first_max_after == 7);
    CHECK(peek16(ENTRY(0) + 0x66) == 7 && g_copyin_calls == 0);
    CHECK(g_remote_calls == 1);

    /* Zero max_protection means kernel default and must stay zero. */
    reset();
    setup_entry(0, 0x1000, 0, 3);
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == 0);
    CHECK(diag.entries == 1 && diag.widened == 0);
    CHECK(diag.first_max_before == 0 && diag.first_max_after == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 0 && g_copyin_calls == 0);
    CHECK(g_remote_calls == 1);

    /* Walk stops at the range limit; covered default entries count but stay. */
    reset();
    setup_entry(0, 0x1000, 3, 1);
    setup_entry(1, 0x2000, 0, 2);
    setup_entry(2, 0x5000, 3, 3);
    set_args(args, 0x1000, 0x3000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == 0);
    CHECK(diag.entries == 2 && diag.widened == 1);
    CHECK(diag.first_max_before == 3 && diag.first_max_after == 7);
    CHECK(peek16(ENTRY(0) + 0x66) == 7);
    CHECK(peek16(ENTRY(1) + 0x66) == 0);
    CHECK(peek16(ENTRY(2) + 0x66) == 3 && g_copyin_calls == 1);
    CHECK(g_max_at_remote == 7 && g_remote_calls == 1);

    /* Wrapping length fails the widen helper without touching entries. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    set_args(args, 0x1000, UINT64_MAX, 5);
    g_remote_result = (uint64_t)-13;
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == -13);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 0 && diag.widened == 0);
    CHECK(g_lookup_calls == 0 && g_copyin_calls == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 3 && g_remote_calls == 1);
    CHECK(g_log_calls == 1 && strstr(g_log, "result=-1") != NULL);

    /* Invalid length fails before looking up the vm_map. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    set_args(args, 0x1000, 0, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 0 && g_lookup_calls == 0 && g_remote_calls == 1);

    /* Missing vm_map entry records the failure and still calls mprotect. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    g_lookup_fail = 1;
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 0 && diag.widened == 0);
    CHECK(g_lookup_calls == 1 && g_copyin_calls == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 3 && g_remote_calls == 1);

    /* A failed copyin leaves max_protection unchanged and reports -1. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    g_fail_copyin_addr = ENTRY(0) + 0x66;
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 1 && diag.widened == 0);
    CHECK(diag.first_max_before == 3 && diag.first_max_after == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 3 && g_copyin_calls == 1);
    CHECK(g_remote_calls == 1);

    /* A failed next-pointer read keeps the widening already applied. */
    reset();
    setup_entry(0, 0x1000, 3, 1);
    setup_entry(1, 0x2000, 3, 3);
    g_fail_copyout_addr = ENTRY(0) + 0x08;
    set_args(args, 0x1000, 0x2000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 1 && diag.widened == 1);
    CHECK(peek16(ENTRY(0) + 0x66) == 7);
    CHECK(peek16(ENTRY(1) + 0x66) == 3);
    CHECK(g_remote_calls == 1);

    /* Other syscalls clear the optional diagnostic and never touch vm_map. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    memset(&diag, 0x5a, sizeof(diag));
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_read, args, &diag) == 0);
    CHECK(diag.applicable == 0 && diag.result == 0);
    CHECK(diag.entries == 0 && diag.widened == 0);
    CHECK(g_lookup_calls == 0 && g_copyin_calls == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 3 && g_remote_calls == 1);
    CHECK(g_remote_number == SYS_read);

    /* The wrapper without a diagnostic still widens before mprotect. */
    reset();
    setup_entry(0, 0x1000, 3, 3);
    set_args(args, 0x1000, 0x1000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, NULL) == 0);
    CHECK(peek16(ENTRY(0) + 0x66) == 7 && g_max_at_remote == 7);
    CHECK(g_remote_calls == 1 && g_log_calls == 1);

    /* A failed copyin on an upper entry stops the walk and reports -1. */
    reset();
    setup_entry(0, 0x1000, 3, 1);
    setup_entry(1, 0x2000, 3, 3);
    g_fail_copyin_addr = ENTRY(1) + 0x66;
    set_args(args, 0x1000, 0x2000, 5);
    CHECK(poords4_remote_syscall_diag(59, SYS_mprotect, args, &diag) == 0);
    CHECK(diag.applicable && diag.result == -1);
    CHECK(diag.entries == 2 && diag.widened == 1);
    CHECK(peek16(ENTRY(0) + 0x66) == 7);
    CHECK(peek16(ENTRY(1) + 0x66) == 3);

    /* Firmware boundaries use the upper 16 bits of the SDK firmware word. */
    {
        const uint32_t firmware[] = {
            UINT32_C(0x13ff0000), UINT32_C(0x14000000),
            UINT32_C(0x14420000), UINT32_C(0x14420001),
            UINT32_C(0x1442ffff), UINT32_C(0x14430000),
            UINT32_C(0x15000000)
        };
        const int expected[] = {0, 1, 1, 1, 1, 0, 0};
        for (unsigned i = 0; i < sizeof(firmware) / sizeof(firmware[0]); i++) {
            reset();
            memset(&diag, 0, sizeof(diag));
            g_fw = firmware[i];
            setup_entry(0, 0x1000, 7, 3);
            CHECK(poords4_widen_max_protection_14x(
                      59, 0x1000, 0x1000, 5, &diag) == expected[i]);
            CHECK(diag.applicable == expected[i]);
            if (expected[i])
                CHECK(diag.result == 0 && diag.entries == 1);
        }
    }

    CHECK(g_outside_calls == 0);
    puts("remote mprotect widening checks passed");
    return 0;
}
'''


def program():
    source = (SOURCE / "payload/wireless_ds4.c").read_text(encoding="utf-8")
    diag_end = source.index("} Poords4WidenDiag;") + len("} Poords4WidenDiag;")
    diag = source[source.rindex("typedef struct {", 0, diag_end):diag_end]
    return (PROLOGUE + "\n" + diag + "\n" +
            "static int\n" +
            function(source, "poords4_widen_max_protection_14x") + "\n\n" +
            "static int64_t\n" +
            function(source, "poords4_remote_syscall_diag") + "\n\n" + MAIN)


class RemoteMprotectWiden(unittest.TestCase):
    def test_widen_on_14x(self):
        cc = os.environ.get("POORDS4_HOST_CC", "gcc")
        with tempfile.TemporaryDirectory(prefix="poords4-mprotect-widen-") as tmp:
            directory = Path(tmp)
            source = directory / "test.c"
            executable = directory / ("test.exe" if os.name == "nt" else "test")
            source.write_text(program(), encoding="utf-8")
            build = subprocess.run(
                [cc, "-std=c11", "-O2", "-Wall", "-Wextra", str(source),
                 "-o", str(executable)],
                capture_output=True, text=True,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run(
                [str(executable)], capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("remote mprotect widening checks passed", run.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
