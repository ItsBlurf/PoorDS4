/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <time.h>
#include "version.h"

static inline int64_t
poords4_report_number(const char *text, const char *key)
{
    size_t n = strlen(key);
    int64_t value = -1;
    for (const char *line = text; line && *line; ) {
        const char *end = strchr(line, '\n');
        if (!end) return -1;
        if (!strncmp(line, key, n)) {
            const char *start = line + n;
            if (value != -1 || *start < '0' || *start > '9') return -1;
            char *tail;
            errno = 0;
            value = strtoll(start, &tail, 0);
            if (errno || tail != end || value <= 0) return -1;
        }
        line = end + 1;
    }
    return value;
}

/* A live supervisor can report an error without permitting snapshots. */
static inline int
poords4_status_only(const char *text)
{
    return strstr(text, "\nstate=game_skipped\n") ||
        strstr(text, "\nstate=bridge_ready_failed\n") ||
        strstr(text, "\nstate=bridge_cleanup_failed\n") ||
        strstr(text, "\nstate=stale_recovery_failed\n") ||
        strstr(text, "\nstate=recovery_incomplete\n") ||
        strstr(text, "\nstate=recovering_wireless_controller\n");
}

static inline int
poords4_status_owner(const char *text, time_t now, int allow_status_only)
{
    int64_t pid = poords4_report_number(text, "pid=");
    int64_t heartbeat = poords4_report_number(text, "heartbeat_epoch=");
    const char *state = strstr(text, "\nstate=");
    const char *footer = strstr(text, "\nreport_complete=1\n");
    if (!state || !footer || strcmp(footer, "\nreport_complete=1\n") ||
        !strstr(text, "\nversion=" POORDS4_VERSION "\n") ||
        strstr(state+1, "\nstate=") ||
        !(strstr(state, "\nstate=active\n") || strstr(state, "\nstate=waiting_") ||
          strstr(state, "\nstate=native_ps4_passthrough\n") ||
          (allow_status_only && poords4_status_only(state))) ||
        pid <= 1 || pid > INT32_MAX || heartbeat <= 0 || heartbeat > now ||
        now - heartbeat > 20) return -1;
    return (int)pid;
}

static inline int
poords4_report_owner(const char *text, time_t now)
{
    return poords4_status_owner(text, now, 0);
}

static inline int
poords4_report_identity(const char *text, const char *pid_key, const char *args_key,
                        pid_t *pid, intptr_t *args)
{
    int64_t id = poords4_report_number(text, pid_key);
    int64_t address = poords4_report_number(text, args_key);
    if (id <= 1 || id > INT32_MAX || address <= 0 || address > INTPTR_MAX ||
        (address & 7)) return -1;
    *pid = (pid_t)id;
    *args = (intptr_t)address;
    return 0;
}
