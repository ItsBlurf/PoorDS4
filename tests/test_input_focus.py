# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the supervisor's focus polling and publication paths in local memory."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_support import function

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = Path(os.environ.get("POORDS4_TEST_ROOT", ROOT)).resolve() / "payload"


def fixture(payload):
    src = (payload / "game_pad_bridge_main.c").read_text()
    session = function(src, "run_game_session")
    new = "GameInputFocus" in session
    sample = session[session.index("        int read_result = wireless_ds4_remote_reader_read("):
                     session.index("        if (read_result == 0 || sim_on_primary)")]
    if '/* Stop effects' in sample:
        sample = sample[:sample.index('        /* Stop effects')] + sample[sample.index('        GameFocusSlot *primary'):]
    publish = session[session.index("                int publish_result = neutral_for_disconnect"):
                      session.index("                if (publish_result == 0) last_seq")]
    program = r'''
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "wireless_ds4.h"
#include "pad_types.h"
#define CHECK(e) do { if (!(e)) { printf("failed line %d: %s\n", __LINE__, #e); return 1; } } while (0)
#define POORDS4_EVENT_WAITMODE_OR 2u
typedef struct { uint32_t app_id; } app_info_t;
static uint32_t app = 0x4018;
static int info_error, poll_error, reader_error, write_error;
static unsigned polls, lookups, writes;
static uint64_t pattern, g_app_focus_pattern;
static intptr_t g_app_focus_flag = 5;
static intptr_t g_overlay_flag = 6;
static uint64_t power = UINT64_C(0x200000000000);
static int power_error;
static int g_app_focus_poll_result = -1, g_app_focus_pattern_known;
static ScePadData input, packet;
static uint32_t sequence, last_seq;
static unsigned loop_count, output_frames, write_failures, consecutive_write_failures;
static void poords4_log(const char *fmt, ...) { (void)fmt; }
static int sceKernelGetAppInfo(pid_t pid, app_info_t *info) {
    lookups++; info->app_id = app; return pid == 31 ? info_error : -1;
}
static int sceKernelPollEventFlag(intptr_t flag, uint64_t mask, unsigned mode, uint64_t *value) {
    if (flag == 6 && mask == UINT64_MAX && mode == 2) {
        *value=power;
        return power_error;
    }
    polls++; *value = pattern;
    return (flag == 5 && mask == UINT64_MAX && mode == 2) ? poll_error : -1;
}
int wireless_ds4_remote_reader_read(pid_t pid, intptr_t args, void *out, uint32_t n, uint32_t *seq) {
    (void)pid; (void)args;
    if (reader_error) return reader_error;
    *seq = sequence; memcpy(out, &input, n); return 0;
}
int wireless_ds4_game_bridge_update_slot(pid_t pid, intptr_t args, unsigned slot, const void *buf,
                                          uint32_t n, int sim, int native) {
    if (pid != 31 || args != 17 || slot != 2 || sim || native || n != sizeof(packet) || write_error)
        return -1;
    memcpy(&packet, buf, n); writes++; return 0;
}
int wireless_ds4_game_bridge_update(pid_t pid, intptr_t args, const void *buf, uint32_t n) {
    return wireless_ds4_game_bridge_update_slot(pid, args, 2, buf, n, 0, 0);
}
'''
    program += 'static void ' + function(src, 'make_neutral_connected_pad') + '\n'
    if new:
        program += '#include "game_input_focus.h"\nstatic GameInputFocus focus;\n'
        if '} GameWaitHistory;' in src:
            program += src[src.rindex('typedef struct {', 0, src.index('} GameWaitHistory;')):
                           src.index('static void\nobserve_game_wait(')]
            program += '#define TEST_WAIT_HISTORY\n'
        for result, name in [('void', 'poll_app_focus'), ('void', 'update_game_focus'),
                             ('int', 'publish_game_pad'), ('void', 'release_stale_game_inputs')]:
            program += 'static ' + result + ' ' + function(src, name) + '\n'
    program += r'''
static void tick(uint64_t active, int fresh) {
    int reader_pid=10, reader_args=11, game_pid=31, bridge_args=17;
    unsigned primary_slot=2;
    int neutral_for_disconnect=0, sim_on_primary=0;
    ScePadData pad={0};
    uint32_t seq=0;
    pattern=active;
    if (fresh) { sequence++; input.timestamp++; }
''' + sample + '''
    loop_count++;
    if (!read_result && seq != last_seq) {
''' + publish + r'''
        if (!publish_result) last_seq=seq;
    }
    release_stale_game_inputs(&focus,game_pid,bridge_args);
}
static int neutral(void) {
    ScePadData expected;
    make_neutral_connected_pad(&expected);
    expected.count=input.count;
    expected.timestamp=input.timestamp;
    return !memcmp(&packet, &expected, sizeof(packet));
}
int main(void) {
    make_neutral_connected_pad(&input);
    input.timestamp=12345; input.count=7;
    input.buttons=0x4000; input.leftStick.y=233; input.analogButtons.l2=255;
    input.touchData.fingers=1; input.touchData.touch[0].finger=5;
    input.velocity.x=0.5f; input.extension[0]=0x56;
    tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    for (int i=0;i<7;i++) tick(app,0);
    CHECK(!memcmp(&input,&packet,sizeof(input)));
    tick(app,0); CHECK(neutral());
    tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
#ifdef TEST_WAIT_HISTORY
    g_game_wait=(GameWaitHistory){ .reason="multiple_games", .checks=11 };
#endif
    tick(7,1); CHECK(neutral());
#ifdef TEST_WAIT_HISTORY
    CHECK(!g_game_wait.reason && !g_game_wait.checks);
#endif
    unsigned before=writes;
    tick(7,0); CHECK(writes==before);
    poll_error=-1; tick(app,1); CHECK(neutral());
    poll_error=0; tick(0,1); CHECK(neutral());
    tick(UINT32_MAX,1); CHECK(neutral());
    tick(0x2018,1); CHECK(neutral()); /* same slot, different app generation */
    input.buttons|=0x20; input.rightStick.x=200; input.analogButtons.r2=120;
    tick(app,1);
    CHECK(packet.buttons==0x20 && packet.leftStick.y==128 && !packet.analogButtons.l2);
    CHECK(packet.rightStick.x==200 && packet.analogButtons.r2==120 && !packet.touchData.fingers);
    ScePadData held=input;
    make_neutral_connected_pad(&input); input.count=held.count; input.timestamp=held.timestamp;
    tick(app,1); CHECK(neutral());
    input=held; input.timestamp++; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    before=writes;
    tick(7,0); CHECK(neutral() && writes==before+1);
    tick(7,0); CHECK(writes==before+1);
    tick(app,0); CHECK(neutral());
    /* No new sample during the entire menu. Keep held controls masked. */
    tick(app,1); CHECK(neutral());
    tick(app,1); CHECK(!packet.buttons && packet.leftStick.y==128 &&
                       !packet.analogButtons.l2 && !packet.touchData.fingers);
    make_neutral_connected_pad(&input); tick(app,1);
    input=held; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    reader_error=-1; write_error=-1;
    tick(7,0); CHECK(!memcmp(&input,&packet,sizeof(input)));
    write_error=0; tick(7,0); CHECK(neutral());
    reader_error=0; tick(app,1); CHECK(neutral());
    make_neutral_connected_pad(&input); tick(app,1);
    input=held; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    /* The system hides the last menu press. Later buttons stay independent. */
    make_neutral_connected_pad(&input); tick(7,1);
    input.buttons=0x80000000u; tick(7,1); CHECK(neutral());
    input.buttons=0x4000; tick(app,1); CHECK(neutral());
    input.buttons|=0x20; tick(app,1); CHECK(packet.buttons==0x20);
    input.buttons=0; tick(app,1);
    input=held; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    input.buttons|=0x80000000u; tick(app,1); CHECK(neutral());
    input.buttons&=0x7fffffffu; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    CHECK(lookups==1 && polls==loop_count);
''' + (r'''
    focus=(GameInputFocus){0}; loop_count=0; info_error=-1;
    tick(7,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    info_error=0; loop_count=120; tick(7,1); CHECK(neutral());
    focus=(GameInputFocus){0}; loop_count=0; g_app_focus_flag=-1;
    tick(7,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    g_app_focus_flag=5; loop_count=0; tick(7,1); CHECK(neutral());
    tick(app,1); CHECK(packet.buttons==0 && packet.rightStick.x==128 && !packet.analogButtons.r2);
    CHECK(focus.neutral_packets==1 && focus.menu_buttons==1);
    /* FC 26 retained app focus on both sides of these real PS5 flag changes. */
    focus=(GameInputFocus){0}; loop_count=0;
    power=UINT64_C(0x200000040000); tick(app,1);
    CHECK(!memcmp(&input,&packet,sizeof(input)));
    power=UINT64_C(0x200004040000); tick(app,1); CHECK(neutral());
    power=UINT64_C(0x200004000000); tick(app,1); CHECK(neutral());
    power_error=-1; power=0; tick(app,1); CHECK(neutral());
    power_error=0; tick(7,1); CHECK(neutral());
    power=UINT64_C(0x200004000000); tick(7,1); CHECK(neutral());
    tick(app,1); CHECK(neutral());
    power=UINT64_C(0x200000000000); tick(app,1);
    CHECK(packet.buttons==0 && packet.connected && focus.neutral_packets==6);
    make_neutral_connected_pad(&input); tick(app,1); CHECK(neutral());
    input=held; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    /* Overlay alone must still work without app identity, including on startup. */
    focus=(GameInputFocus){0}; loop_count=0; g_app_focus_flag=-1;
    power=UINT64_C(0x200004000000); tick(app,1); CHECK(neutral());
    power_error=(int)0x80020010u; power=0;
    make_neutral_connected_pad(&input); tick(app,1); CHECK(neutral());
    input=held; tick(app,1); CHECK(!memcmp(&input,&packet,sizeof(input)));
    /* Without the optional overlay flag, retain full app-switch protection. */
    g_overlay_flag=-1; g_app_focus_flag=5; loop_count=0;
    tick(7,1); CHECK(neutral());
''' if new else '') + r'''
    /* A stick is still held for every value outside the normalization band. */
    for (unsigned x=0;x<256;x++) {
        GameFocusSlot slot={0};
        ScePadData raw; make_neutral_connected_pad(&raw);
        raw.leftStick.x=raw.rightStick.y=x;
        normalize_ds4_sample(&raw);
        filter_returning_controls(&slot,&raw,1);
        for (unsigned i=0;i<3;i++) {
            ScePadData returning=raw;
            filter_returning_controls(&slot,&returning,0);
            CHECK(returning.leftStick.x==128 && returning.rightStick.y==128);
        }
        ScePadData centered;make_neutral_connected_pad(&centered);
        filter_returning_controls(&slot,&centered,0);
        ScePadData fresh=raw;
        filter_returning_controls(&slot,&fresh,0);
        CHECK(fresh.leftStick.x==raw.leftStick.x && fresh.rightStick.y==raw.rightStick.y);
    }
    GameFocusSlot prior={.reset_held=1,.buttons=0x4000,.fed=1,.missed=23,.last_sequence=99};
    GameFocusSlot restarted=game_focus_release_mask(&prior,1);
    CHECK(!restarted.fed && !restarted.missed && !restarted.last_sequence);
    make_neutral_connected_pad(&input);
    input.buttons=0x4f80;input.analogButtons.l2=input.analogButtons.r2=255;
    filter_returning_controls(&restarted,&input,0);
    CHECK(input.buttons==0x80 && !input.analogButtons.l2 && !input.analogButtons.r2);
    make_neutral_connected_pad(&input);filter_returning_controls(&restarted,&input,0);
    input.buttons=0x4f00;input.analogButtons.l2=133;filter_returning_controls(&restarted,&input,0);
    CHECK(input.buttons==0x4f00 && input.analogButtons.l2==133);
    CHECK(output_frames>0 && write_failures==0 && consecutive_write_failures==0);
    printf("focus transitions passed: polls=%u writes=%u\n",polls,writes);
    return 0;
}
'''
    return program


def missed_read_fixture(payload):
    # The health line counts misses over an interval. Sweep the position
    # of one rejected sample around a switch instead of assuming its timing.
    return fixture(payload).split("int main(void)")[0] + r'''
int main(void) {
    for (unsigned overlay=0; overlay<2; ++overlay) {
        for (unsigned miss=0; miss<1801; ++miss) {
            focus=(GameInputFocus){0};
            loop_count=sequence=last_seq=writes=output_frames=0;
            power=0;
            make_neutral_connected_pad(&input);
            input.count=3;
            input.buttons=0x4000;
            for (unsigned i=0; i<1801; ++i) {
                int blocked=i>=1500 && i<1600;
                power=overlay && blocked ? POORDS4_IMPOSE_OVERLAY : 0;
                reader_error=i==miss ? -1 : 0;
                unsigned previous=writes;
                uint32_t accepted=last_seq;
                tick(blocked && !overlay ? 7 : app, 1);
                if (reader_error) {
                    CHECK(last_seq==accepted && focus.slots[2].missed==1);
                    CHECK(writes==previous+(i==1500));
                } else {
                    CHECK(last_seq==sequence && !focus.slots[2].missed);
                }
                if (i!=0 || !reader_error) CHECK(packet.connected && packet.count==3);
                if (i>=1500) CHECK(!packet.buttons);
                CHECK(!focus.writer_failed);
            }
            CHECK(output_frames==1800);
            reader_error=0;
            input.buttons=0; tick(app,1); CHECK(neutral());
            input.buttons=0x4000; tick(app,1); CHECK(packet.buttons==input.buttons);
            CHECK(!focus.slots[2].missed);
        }
    }
    puts("single missed read: 3602 switch and overlay cases passed");
    return 0;
}
'''


class InputFocus(unittest.TestCase):
    def run_fixture(self, program):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "focus.c"
            exe = Path(tmp) / "focus.exe"
            src.write_text(program)
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-std=c11", "-O2",
                            "-I", str(PAYLOAD), str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)

    def test_supervisor_publication(self):
        self.run_fixture(fixture(PAYLOAD))

    def test_single_missed_read(self):
        self.run_fixture(missed_read_fixture(PAYLOAD))


if __name__ == "__main__":
    unittest.main()
