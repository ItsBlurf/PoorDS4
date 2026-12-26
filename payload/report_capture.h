/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once

#include <string.h>
#include <unistd.h>

#include "pad_types.h"
#include "wireless_ds4.h"

/* Only the supervisor may touch its game watch or controller state.
 * The single web worker publishes a request and formats the reply.
 * No socket, disk or wait operation runs in the input loop. */
typedef struct {
    pid_t owner, reader_pid, game_pid;
    intptr_t reader_args, bridge_args;
    int detail, reader_result, bridge_result;
    PoorDS4RemoteReaderStatus reader;
    PoorDS4GameBridgeStatus bridge;
    ScePadData pads[POORDS4_MAX_SLOTS];
    uint32_t seq[POORDS4_MAX_SLOTS];
    int packet_result[POORDS4_MAX_SLOTS];
} ControllerCapture;

static void
capture_controller(ControllerCapture *c)
{
    c->reader_result = wireless_ds4_remote_reader_status(
        c->reader_pid, c->reader_args, &c->reader);
    if (c->reader_result != 0 || c->reader.owner_pid != c->owner ||
        c->reader.ready != 1 || c->reader.stop != 0) {
        c->reader_result = -1;
        memset(&c->reader, 0, sizeof(c->reader));
        return;
    }
    if (c->game_pid > 1 && c->bridge_args)
        c->bridge_result = wireless_ds4_game_bridge_status(
            c->game_pid, c->bridge_args, &c->bridge);
    if (c->detail) {
        for (unsigned i = 0; i < POORDS4_MAX_SLOTS; i++)
            c->packet_result[i] = wireless_ds4_remote_reader_read_slot(
                c->reader_pid, c->reader_args, i, &c->pads[i], sizeof(c->pads[i]), &c->seq[i]);
    }
}

#ifdef POORDS4_WEB
#include <stdatomic.h>
#include "report_web.h"

enum { WEB_IDLE, WEB_REQUESTED, WEB_COMPLETE };
static atomic_int capture_phase;
static ControllerCapture handoff;
static int capture_matches;

void
poords4_web_pump(pid_t reader, intptr_t reader_args, pid_t game, intptr_t bridge_args)
{
    if (atomic_load_explicit(&capture_phase, memory_order_acquire) != WEB_REQUESTED)
        return;
    capture_matches = reader > 1 && reader_args && reader == handoff.reader_pid &&
        reader_args == handoff.reader_args &&
        (handoff.game_pid < 2 || (game == handoff.game_pid &&
                                 bridge_args && bridge_args == handoff.bridge_args));
    if (capture_matches)
        capture_controller(&handoff);
    atomic_store_explicit(&capture_phase, WEB_COMPLETE, memory_order_release);
}

/* The worker never cancels or reuses storage still owned by the supervisor.
 * After a timeout a late answer is discarded on the next request. */
static int
request_capture(ControllerCapture *c)
{
    if (atomic_load_explicit(&capture_phase, memory_order_acquire) == WEB_REQUESTED ||
        poords4_web_closing())
        return -1;
    handoff = *c;
    atomic_store_explicit(&capture_phase, WEB_REQUESTED, memory_order_release);
    for (unsigned i = 0; i < 200 && !poords4_web_closing(); ++i) {
        if (atomic_load_explicit(&capture_phase, memory_order_acquire) == WEB_COMPLETE) {
            if (capture_matches) *c = handoff;
            atomic_store_explicit(&capture_phase, WEB_IDLE, memory_order_release);
            return capture_matches ? 0 : -1;
        }
        usleep(5000);
    }
    return -1;
}
#else
static int
request_capture(ControllerCapture *c)
{
    capture_controller(c);
    return 0;
}
#endif
