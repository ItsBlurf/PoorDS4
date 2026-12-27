/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/types.h>

#include "wireless_ds4.h"

/* Each mapping stores the most that mprotect may ever grant. Through 13.60
 * the PS5 runtime skips that comparison. It cannot on 14.x, so the kernel
 * refuses to make new game memory executable.
 *
 * mja00 found the field and the fix for kstuff-ng on 14.00 (b2c2a058).
 * Fenix46 extended it to later 14.x; ng643 implemented the same widen on
 * kstuff-ng's no-TF syscall path (now in kstuff-NG v1.06); and 311budz
 * confirmed it with PoorDS4 on 14.42. This version proves the layout before
 * it changes anything. */
#define POORDS4_VM_ENTRY_NEXT       0x08u
#define POORDS4_VM_ENTRY_START      0x20u
#define POORDS4_VM_ENTRY_END        0x28u
#define POORDS4_VM_ENTRY_PROTECTION 0x64u
#define POORDS4_VM_ENTRY_MAXIMUM    0x66u
#define POORDS4_VM_ENTRY_PREFIX     0x68u
#define POORDS4_VM_ENTRY_COUNT      16u
#define POORDS4_VM_ACCESS           (PROT_READ | PROT_WRITE | PROT_EXEC)

/* Exported by the SDK startup object, absent from ps5/kernel.h. */
extern intptr_t kernel_get_vmem_entry(pid_t pid, intptr_t address);

typedef struct {
    unsigned refused, recovered, entries, widened;
} PoorDS4ProtectionRetry;

typedef struct {
    intptr_t address, next;
    uint64_t start, end;
    uint16_t protection, maximum;
} PoorDS4VmEntry;

static int
poords4_vm_entry_read(intptr_t address, PoorDS4VmEntry *entry)
{
    uint8_t raw[POORDS4_VM_ENTRY_PREFIX];
    if (((uint64_t)address >> 47) != UINT64_C(0x1ffff) ||
        ((uint64_t)address & 7u) != 0 ||
        kernel_copyout(address, raw, sizeof(raw)) != 0)
        return -1;
    entry->address = address;
    memcpy(&entry->next, raw + POORDS4_VM_ENTRY_NEXT, sizeof(entry->next));
    memcpy(&entry->start, raw + POORDS4_VM_ENTRY_START, sizeof(entry->start));
    memcpy(&entry->end, raw + POORDS4_VM_ENTRY_END, sizeof(entry->end));
    memcpy(&entry->protection, raw + POORDS4_VM_ENTRY_PROTECTION,
           sizeof(entry->protection));
    memcpy(&entry->maximum, raw + POORDS4_VM_ENTRY_MAXIMUM,
           sizeof(entry->maximum));
    return 0;
}

/* Allow `wanted` on one page range whose access is known to be `current`.
 * Returns the number of entries changed, 0 when the limit already allows it,
 * and -1 when the range or its layout is not exactly what we expect.
 * out_widened counts the two-byte writes that were issued, even when a later
 * entry then fails, so the evidence never understates a change already made. */
static int
poords4_widen_max_protection(pid_t pid, intptr_t address, size_t length,
                             int current, int wanted, unsigned *out_entries,
                             unsigned *out_widened)
{
    const uint64_t start = (uint64_t)address;
    const uint64_t end = start + length;
    const uint16_t want =
        (uint16_t)((wanted & POORDS4_VM_ACCESS) | PROT_READ);
    PoorDS4VmEntry entries[POORDS4_VM_ENTRY_COUNT];
    unsigned count = 0;

    *out_entries = 0;
    if (out_widened)
        *out_widened = 0;
    if (pid <= 0 || address <= 0 || length == 0 || end <= start ||
        ((start | end) & 0xfffu) != 0 ||
        (current & POORDS4_VM_ACCESS) == 0)
        return -1;

    /* Read the whole range first. An offset that moved on another firmware
     * cannot also show our bounds, our access and a limit that covers it. */
    intptr_t cursor = kernel_get_vmem_entry(pid, address);
    for (uint64_t covered = start; covered < end;) {
        if (count == POORDS4_VM_ENTRY_COUNT)
            return -1;
        PoorDS4VmEntry *entry = &entries[count];
        if (poords4_vm_entry_read(cursor, entry) != 0 ||
            entry->end <= covered ||
            (count == 0 ? entry->start > covered : entry->start != covered) ||
            ((entry->start | entry->end) & 0xfffu) != 0 ||
            (entry->protection & POORDS4_VM_ACCESS) !=
                (current & POORDS4_VM_ACCESS) ||
            (entry->protection & ~entry->maximum & POORDS4_VM_ACCESS) != 0)
            return -1;
        covered = entry->end;
        cursor = entry->next;
        ++count;
    }
    *out_entries = count;

    int widened = 0;
    for (unsigned index = 0; index < count; ++index) {
        const PoorDS4VmEntry *entry = &entries[index];
        const uint16_t maximum = (uint16_t)(entry->maximum | want);
        if (maximum == entry->maximum)
            continue;
        /* The game keeps running. Confirm that this is still the same
         * entry immediately before changing its two-byte limit. */
        const uint64_t inside = entry->start > start ? entry->start : start;
        PoorDS4VmEntry now;
        if (wireless_ds4_game_bridge_image_state(pid) != 0 ||
            kernel_get_vmem_entry(pid, (intptr_t)inside) != entry->address ||
            poords4_vm_entry_read(entry->address, &now) != 0 ||
            now.start != entry->start || now.end != entry->end ||
            now.protection != entry->protection ||
            now.maximum != entry->maximum)
            return -1;
        /* The write is counted the moment it is issued. A later entry that
         * then fails must not erase the record of this change. */
        if (kernel_copyin(&maximum,
                          entry->address + (intptr_t)POORDS4_VM_ENTRY_MAXIMUM,
                          sizeof(maximum)) != 0)
            return -1;
        ++widened;
        if (out_widened)
            ++*out_widened;
        if (poords4_vm_entry_read(entry->address, &now) != 0 ||
            now.start != entry->start || now.end != entry->end ||
            now.maximum != maximum)
            return -1;
    }
    return widened;
}
