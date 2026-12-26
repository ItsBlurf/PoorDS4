/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <stdio.h>
#include "supervisor_identity.h"
#include "wireless_ds4.h"

/* This file is intended for public issue reports. Never copy a raw log,
 * supervisor line, handle, user ID, device ID or input sample into it. */
static inline const char *
support_state(const char *text)
{
    static const char *const states[] = {
        "active", "waiting_for_game", "waiting_for_next_game",
        "waiting_for_unique_game", "waiting_for_wireless_controller",
        "waiting_game_ready", "waiting_game_launch_grace", "waiting_game_modules",
        "waiting_bridge_ready", "game_skipped", "native_ps4_passthrough",
        "bridge_ready_failed", "bridge_cleanup_failed", "stale_recovery_failed",
        "recovery_incomplete", "recovering_wireless_controller"
    };
    const char *line = strstr(text, "\nstate=");
    if (!line || strstr(line + 1, "\nstate=")) return "unknown";
    line += 7;
    for (size_t i = 0; i < sizeof(states)/sizeof(states[0]); i++) {
        size_t len = strlen(states[i]);
        if (!strncmp(line, states[i], len) && line[len] == '\n')
            return states[i];
    }
    return "unknown";
}

/* A former report may lack this field. Treat missing, duplicated and
 * unexpected values as unknown and never copy raw text into the summary. */
static inline const char *
support_wait_reason(const char *text)
{
    static const char *const reasons[] = {
        "multiple_games", "multiple_apps", "incomplete_list", "inconsistent_list", "list_limit"
    };
    const char *line = strstr(text, "\nwait_reason=");
    if (!line || strstr(line+1, "\nwait_reason=")) return "unknown";
    line += sizeof("\nwait_reason=")-1;
    for (size_t i = 0; i < sizeof(reasons)/sizeof(reasons[0]); ++i) {
        size_t len = strlen(reasons[i]);
        if (!strncmp(line, reasons[i], len) && line[len] == '\n') return reasons[i];
    }
    return "unknown";
}

static inline int
support_same_capture(const char *before, const char *after, int owner, time_t now)
{
    if (owner <= 1 || poords4_status_owner(after, now, 1) != owner ||
        strcmp(support_state(before), support_state(after)) ||
        strcmp(support_wait_reason(before), support_wait_reason(after)) ||
        poords4_report_number(after, "heartbeat_epoch=") <
            poords4_report_number(before, "heartbeat_epoch="))
        return 0;
    /* A reset can replace the reader without changing either process. */
    const char *keys[] = {"game_pid=", "sessions=", "reader_pid=",
                          "reader_args=", "bridge_args="};
    for (size_t i = 0; i < sizeof(keys)/sizeof(keys[0]); i++) {
        const char *a = strstr(before, keys[i]), *b = strstr(after, keys[i]);
        if (!a || !b || a == before || b == after || a[-1] != '\n' || b[-1] != '\n')
            return 0;
        size_t n = strcspn(a, "\n");
        if (n != strcspn(b, "\n") || memcmp(a,b,n) ||
            strstr(a+n, keys[i]) || strstr(b+n, keys[i]))
            return 0;
    }
    return 1;
}

/* A different attempt in the same launch is possible. Only classify
 * recent completed records. Never copy an arbitrary error string. */
static inline int
support_field(const char *text, const char *key, const char *value)
{
    /* Match the complete field, including at the start of the file.
     * Never accept a second occurrence, even if its value agrees. */
    size_t n = strlen(key), len = strlen(value);
    int found = 0;
    while (*text) {
        const char *end = strchr(text, '\n');
        if (!end) return 0;
        if (!strncmp(text, key, n)) {
            if (found || (size_t)(end - text) != n + len ||
                memcmp(text + n, value, len)) return 0;
            found = 1;
        }
        text = end + 1;
    }
    return found;
}

static inline const char *
support_setup_for_app(const char *last, time_t modified, time_t now,
                      uint32_t firmware, int64_t pid, const char *title)
{
    if (!last || !title || !firmware || pid < 2 || pid > INT32_MAX ||
        modified <= 0 || now < modified || now - modified > 120)
        return "unconfirmed";
    char process[16], build[16];
    snprintf(process, sizeof(process), "%d", (int)pid);
    snprintf(build, sizeof(build), "0x%08x", firmware);
    if (!support_field(last, "pid=", process) ||
        !support_field(last, "firmware=", build) ||
        !support_field(last, "poords4_version=", POORDS4_VERSION) ||
        !support_field(last, "game_title_id=", title))
        return "unconfirmed";
    const char *result = strstr(last, "\nresult=");
    if (!result || strcmp(result, "\nresult=-1\n") ||
        !support_field(last, "result=", "-1")) return "unconfirmed";
    return support_field(last, "error=", "code_mprotect_rx") ?
        "memory_permission_failed" : "failed";
}

static inline const char *
support_recent_setup(const char *last, time_t modified, time_t now,
                     uint32_t firmware, const char *supervisor, const char *title)
{
    return support_setup_for_app(last, modified, now, firmware,
        poords4_report_number(supervisor, "game_pid="), title);
}

static inline int
support_title_valid(const char *title)
{
    if (!title) return 0;
    for (size_t i = 0; i < 9; i++) {
        if (i < 4 ? (title[i] < 'A' || title[i] > 'Z') :
                    (title[i] < '0' || title[i] > '9'))
            return 0;
    }
    return !title[9];
}

/* Unlike identifiers, a counter of zero is valid evidence. */
static inline int
support_count(const char *text, const char *key, unsigned long long *out)
{
    size_t length = strlen(key);
    int found = 0;
    for (const char *row = text; row && *row;) {
        const char *end = strchr(row, '\n');
        if (!end) return 0;
        if (!strncmp(row, key, length)) {
            const char *number = row+length;
            if (found || number == end || end-number > 20 ||
                strspn(number, "0123456789") != (size_t)(end-number))
                return 0;
            errno = 0;
            *out = strtoull(number, NULL, 10);
            if (errno) return 0;
            found = 1;
        }
        row = end+1;
    }
    return found;
}

/* A launch can end with a different result from an earlier retry.
 * Read the supervisor's final observation instead of reopening the last
 * attempt. A missing or expired record must not borrow an old cause. */
static inline const char *
support_skipped_cause(const char *supervisor, const char *title, time_t when,
                      unsigned long long *attempts)
{
    *attempts = 0;
    unsigned long long count, epoch;
    if (!support_title_valid(title) || when <= 0 ||
        !support_field(supervisor, "setup_title=", title) ||
        !support_count(supervisor, "setup_epoch=", &epoch) || !epoch ||
        epoch > (unsigned long long)when ||
        !support_count(supervisor, "setup_attempts=", &count) || !count || count > UINT32_MAX)
        return "unconfirmed";
    *attempts = count;
    if ((unsigned long long)when - epoch > 120) return "unconfirmed";
    if (support_field(supervisor, "setup_outcome=", "memory_permission_failed"))
        return "memory_permission_failed";
    if (support_field(supervisor, "setup_outcome=", "failed")) return "failed";
    return "unconfirmed";
}

static inline int
support_format(char *out, size_t size, time_t when, uint32_t firmware,
               const char *supervisor, int owner, int consistent, const char *title,
               const PoorDS4RemoteReaderStatus *reader,
               const PoorDS4GameBridgeStatus *bridge, pid_t bridge_pid,
               const char *last, time_t modified)
{
    const char *state = owner <= 1 ? "supervisor_unverified" :
        !consistent ? "capture_changed" : support_state(supervisor);
    int active = !strcmp(state, "active");
    int waiting = !strncmp(state, "waiting_game_", 13) ||
        !strcmp(state, "waiting_bridge_ready") || (consistent && owner > 1 && poords4_status_only(supervisor));
    int title_ok = (active || waiting) && support_title_valid(title);
    int reader_ok = consistent && owner > 1 && !poords4_status_only(supervisor) &&
                    reader && reader->owner_pid == owner &&
                    reader->ready == 1 && !reader->stop;
    int reading_complete = reader_ok && reader->seq && !(reader->seq & 1u) &&
                           reader->last_result == 0;
    int game_ok = active && reader_ok && bridge && bridge->snapshot_stable == 1 &&
        bridge->active == 1 && bridge->bridge_ready == 1 && bridge_pid > 1 &&
        poords4_report_number(supervisor, "game_pid=") == bridge_pid;
    int n = snprintf(out, size,
        "PoorDS4 support report 1\nversion=%s\nfirmware=0x%08x\ncaptured_epoch=%lld\n"
        "state=%s\n%s=%s\nreader=%s\nbridge=%s\n",
        POORDS4_VERSION, firmware, (long long)when, state,
        waiting ? "pending_title_id" : "game_title_id", title_ok ? title : "UNKNOWN",
        !reading_complete ? "unverified" : reader->connected ? "connected" : "disconnected",
        game_ok ? "active" : "unconfirmed");
    if (n < 0 || (size_t)n >= size) return -1;
    size_t used = (size_t)n;
    if (owner > 1 && consistent) {
        unsigned long long sessions = 0, frames = 0;
        if (support_count(supervisor, "sessions=", &sessions) &&
            support_count(supervisor, "output_frames=", &frames)) {
            n = snprintf(out+used, size-used,
                "sessions=%llu\noutput_frames=%llu\n", sessions, frames);
            if (n < 0 || (size_t)n >= size-used) return -1;
            used += (size_t)n;
        }
    }
    if (!strcmp(state, "waiting_for_unique_game")) {
        n = snprintf(out+used, size-used, "wait_reason=%s\n",
            support_wait_reason(supervisor));
        if (n < 0 || (size_t)n >= size-used) return -1;
        used += (size_t)n;
        /* Two status captures can reuse the same five-second sample. */
        const char *keys[] = {"wait_reports=", "wait_checks=", "wait_observed_ms=",
                              "heartbeat_epoch="};
        for (size_t i = 0; i < sizeof(keys)/sizeof(keys[0]); ++i) {
            unsigned long long count = 0;
            if (!support_count(supervisor, keys[i], &count)) continue;
            n = snprintf(out+used, size-used, "%s%llu\n", keys[i], count);
            if (n < 0 || (size_t)n >= size-used) return -1;
            used += (size_t)n;
        }
    }
    if (waiting && title_ok) {
        unsigned long long attempts = 0;
        const char *cause = (firmware >> 24) == 0x14 && !strcmp(state, "game_skipped")
            ? support_skipped_cause(supervisor, title, when, &attempts)
            : support_recent_setup(last, modified, when, firmware, supervisor, title);
        if (attempts) {
            n = snprintf(out+used, size-used, "setup_attempts=%llu\n", attempts);
            if (n < 0 || (size_t)n >= size-used) return -1;
            used += (size_t)n;
        }
        n = snprintf(out+used, size-used, "recent_setup=%s\n", cause);
        if (n < 0 || (size_t)n >= size-used) return -1;
        used += (size_t)n;
    }
    if (reader_ok) {
        n = snprintf(out+used, size-used, "reader_queued_success_frames=%u\n"
            "reader_queued_empty_frames=%u\nreader_queued_error_frames=%u\n"
            "reader_state_fallback_frames=%u\nreader_seq=%u\nreader_mode=%u\n"
            "reader_last_result=%d\nreader_last_queued_result=0x%08x\n"
            "reader_owner_miss_count=%u\nreader_discovery_close_errors=%u\n"
            "reader_reset_requested=%u\n",
            reader->read_success_frames, reader->read_empty_frames,
            reader->read_error_frames, reader->state_fallback_frames,
            reader->seq, reader->reader_mode, reader->last_result,
            (uint32_t)reader->last_read_result, reader->owner_miss_count,
            reader->discovery_close_errors, reader->reset_requested);
        if (n < 0 || (size_t)n >= size-used) return -1;
        used += (size_t)n;
    }
    if (game_ok) {
        n = snprintf(out+used, size-used,
            "published_packets=%llu\nmatched_calls=%llu\nother_handle_calls=%llu\n"
            "sample_counts=%s\n",
            (unsigned long long)bridge->published_packets,
            (unsigned long long)bridge->handle_match_calls,
            (unsigned long long)bridge->handle_mismatch_calls,
            bridge->client_binding_available ? "all_handles" : "unavailable");
        if (n < 0 || (size_t)n >= size-used) return -1;
        used += (size_t)n;
        if (bridge->client_binding_available) {
            n = snprintf(out+used, size-used,
                "game_samples=%llu\ndisconnected_samples=%llu\n",
                (unsigned long long)bridge->consumer_samples,
                (unsigned long long)bridge->consumer_disconnected);
            if (n < 0 || (size_t)n >= size-used) return -1;
            used += (size_t)n;
        }
        for (unsigned i=0; i<POORDS4_MAX_SLOTS; i++) {
            const PoorDS4SlotStatus *slot = &bridge->slots[i];
            n = snprintf(out+used, size-used,
                "slot_%u active=%u native=%u simulated=%u packets=%u state_calls=%llu read_calls=%llu\n",
                i+1, !!slot->active, !!slot->is_dualsense, !!slot->is_simulated,
                slot->packets, (unsigned long long)slot->read_state_calls,
                (unsigned long long)slot->read_calls);
            if (n < 0 || (size_t)n >= size-used) return -1;
            used += (size_t)n;
        }
    }
    return (int)used;
}
