/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <stdlib.h>
#include "report_files.h"
#include "support_report.h"

#define POORDS4_FAILURE_REPORT POORDS4_DATA_DIR "/PoorDS4-failure.txt"

typedef struct {
    char notice[192];
    char supervisor[144];
    char summary[192];
} SkippedReport;

static inline int
report_skipped_setup(uint32_t fw, int result)
{
    return (fw >> 24) == 0x14 && (result == -1 || result == 0);
}

/* Run only after the normal retry budget has ended. The reader counters
 * were observed before setup, never during a game session. */
static inline int
save_skipped_report(SkippedReport *report, uint32_t fw, time_t when,
                    pid_t pid, const char *title, unsigned attempts,
                    int result, const PoorDS4RemoteReaderStatus *reader,
                    unsigned sessions, unsigned long long frames)
{
    const char *app = support_title_valid(title) ? title : NULL;
    const char *cause = "unconfirmed";
    /* Earlier attempts in the same launch can have a different cause.
     * Never reuse a permission error after a final not-ready result. */
    char *last = app && result == -1 ? malloc(65537) : NULL;
    time_t modified = 0;
    if (last && read_text(POORDS4_DATA_DIR "/game-pad-bridge-last.txt",
                          last, 65537, &modified) > 0)
        cause = support_setup_for_app(last, modified, when, fw, pid, app);
    free(last);
    int permission = !strcmp(cause, "memory_permission_failed");
    char data[768];
    int n = snprintf(data, sizeof(data),
        "PoorDS4 support report 1\nversion=%s\nfirmware=0x%08x\ncaptured_epoch=%lld\n"
        "state=game_skipped\npending_title_id=%s\nreader=unverified\nbridge=unconfirmed\n"
        "sessions=%u\noutput_frames=%llu\nrecent_setup=%s\nsetup_attempts=%u\n"
        "reader_before_setup=%s\nqueued_before_setup=%u\nqueue_errors_before_setup=%u\n",
        POORDS4_VERSION, fw, (long long)when, app ? app : "UNKNOWN",
        sessions, frames, cause, attempts,
        reader->connected && reader->ready && !reader->stop && !reader->last_result
            && reader->seq && !(reader->seq & 1u) ? "connected" : "unverified",
        reader->read_success_frames, reader->read_error_frames);
    int saved = n > 0 && (size_t)n < sizeof(data) && when > 0 &&
        save_public_text(POORDS4_FAILURE_REPORT, data, n) == 0;
    /* Keep both helpers on the same final observation. No addresses,
     * controller identifiers or user-provided strings go into this line. */
    const char *outcome = result == 0 ? "not_ready" : cause;
    snprintf(report->supervisor, sizeof(report->supervisor),
        "setup_outcome=%s\nsetup_attempts=%u\nsetup_title=%s\nsetup_epoch=%lld\n",
        outcome, attempts, app ? app : "UNKNOWN", (long long)when);
    snprintf(report->summary, sizeof(report->summary),
        "[PoorDS4] TEST version=%s firmware=0x%08x title=%s state=game_skipped "
        "attempts=%u outcome=%s saved=%d",
        POORDS4_VERSION, fw, app ? app : "UNKNOWN", attempts, outcome, saved);
    snprintf(report->notice, sizeof(report->notice), "PoorDS4 %s | FW %x.%02x | %s\n%s (%u tries)\n%s",
        POORDS4_VERSION, fw >> 24, (fw >> 16) & 255u, app ? app : "Unknown app",
        permission ? "Memory permission failed" : result == 0 ? "Setup not ready" : "Setup failed", attempts,
        saved ? "Send a photo or PoorDS4-failure.txt" : "File not saved. Send a photo.");
    return saved;
}
