/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <assert.h>
#include <pthread.h>
#include "report_capture.h"

static pthread_t owner;
static unsigned readers, games, slots;
static atomic_int done, shutting_down;
static int result;
static ControllerCapture reply;

int poords4_web_closing(void) { return atomic_load(&shutting_down); }

int wireless_ds4_remote_reader_status(pid_t pid, intptr_t args, PoorDS4RemoteReaderStatus *out)
{
    assert(pthread_equal(owner, pthread_self()) && pid == 31 && args == 32);
    out->owner_pid = 42;
    out->ready = 1;
    out->seq = ++readers * 2;
    return 0;
}

int wireless_ds4_game_bridge_status(pid_t pid, intptr_t args, PoorDS4GameBridgeStatus *out)
{
    assert(pthread_equal(owner, pthread_self()) && pid == 71 && args == 72);
    out->active = 1;
    games++;
    return 0;
}

int wireless_ds4_remote_reader_read_slot(pid_t pid, intptr_t args, unsigned slot,
                                        void *data, uint32_t size, uint32_t *seq)
{
    assert(pthread_equal(owner, pthread_self()) && pid == 31 && args == 32);
    assert(slot < 4 && size == sizeof(ScePadData) && data);
    *seq = 2 * (slot + 1);
    slots++;
    return 0;
}

static void *sample(void *unused)
{
    (void)unused;
    result = request_capture(&reply);
    atomic_store(&done, 1);
    return NULL;
}

static ControllerCapture request(void)
{
    return (ControllerCapture){.owner=42, .reader_pid=31, .reader_args=32,
        .game_pid=71, .bridge_args=72, .bridge_result=-1, .reader_result=-1};
}

static void serve(int game, int args)
{
    atomic_store(&done, 0);
    pthread_t thread;
    assert(!pthread_create(&thread, NULL, sample, NULL));
    while (!atomic_load(&done)) {
        poords4_web_pump(31, args, game, 72);
        usleep(100);
    }
    assert(!pthread_join(thread, NULL));
}

int main(void)
{
    owner = pthread_self();
    reply = request();
    serve(71, 32);
    assert(result == 0 && reply.reader.seq == 2 && reply.bridge.active);
    assert(!slots && readers == 1 && games == 1);
    reply = request();
    serve(99, 32);
    assert(result == -1 && readers == 1 && games == 1);
    reply = request();
    serve(71, 332);
    assert(result == -1 && readers == 1 && games == 1);

    /* Late answer is never delivered to the next caller. */
    reply = request();
    assert(request_capture(&reply) == -1);
    assert(request_capture(&reply) == -1);
    poords4_web_pump(31, 32, 71, 72);
    reply = request();
    reply.detail = 1;
    serve(71, 32);
    assert(result == 0 && reply.reader.seq == 6 && slots == 4 && games == 3);
    for (int i=0; i<4; ++i) assert(reply.seq[i] == 2u*(i+1));

    reply = request();
    reply.game_pid = -1;
    serve(-1, 32);
    assert(result == 0 && reply.reader.seq == 8 && games == 3 && slots == 4);
    atomic_store(&shutting_down, 1);
    assert(request_capture(&reply) == -1);
    return 0;
}
