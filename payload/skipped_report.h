/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <stdlib.h>
#include "report_files.h"
#include "support_report.h"

#define POORDS4_FAILURE_REPORT POORDS4_DATA_DIR "/PoorDS4-failure.txt"

/* Run only after the normal retry budget has ended. The reader counters
 * were observed before setup, never during a game session. */
static inline int
save_skipped_report(char *notice, size_t size, uint32_t fw, time_t when,
                    pid_t pid, const char *title, unsigned attempts,
                    const PoorDS4RemoteReaderStatus *reader,
                    unsigned sessions, unsigned long long frames)
{
    const char *app = support_title_valid(title) ? title : NULL;
    const char *cause = "unconfirmed";
    char *last = app ? malloc(65537) : NULL;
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
    snprintf(notice, size, "PoorDS4 %s | FW %x.%02x | %s\n%s (%u tries)\n%s",
        POORDS4_VERSION, fw >> 24, (fw >> 16) & 255u, app ? app : "Unknown app",
        permission ? "Memory permission failed" : "Setup failed", attempts,
        saved ? "Send a photo or PoorDS4-failure.txt" : "File not saved. Send a photo.");
    return saved;
}
