# Architecture and source guide

PoorDS4 separates the console input source from the application consuming it.
The source reader publishes per-controller packets; the supervisor manages
application/source lifetime; game-owned callbacks adapt the application's pad
imports.

```mermaid
flowchart LR
  DS4["DS4 on the console"] --> Sony["Sony input source"]
  Sony --> Reader["Source reader"]
  Reader --> Supervisor["Supervisor and per-source snapshots"]
  Supervisor --> Bridge["Game-owned controller bridge"]
  Native["Original libScePad APIs"] --> Bridge
  Bridge --> App["Game or homebrew"]
```

## Source map

| File | Responsibility |
| --- | --- |
| `payload/game_pad_bridge_main.c` | Supervisor, application handoff, source recovery and packet publication. |
| `payload/game_input_focus.h` | Session and per-controller state for menu input and held controls. |
| `payload/wireless_ds4.c` | Source discovery, ABI validation, import installation, copied readers and game callbacks. |
| `payload/wireless_ds4.h` | Controller source, reader and status interfaces. |
| `payload/pad_types.h` | Controller record layout. |
| `payload/version.h` | Release version used by runtime diagnostics. |
| `payload/source_device_discovery.h` | Bounded device observation and ownership-aware refresh. |
| `payload/game_process_watch.h` | Application lifetime observation. |
| `payload/pad_feedback.h` | Feedback command and status layouts. |
| `payload/reader_rumble_channel.h` | Source-side feedback transport and handle ownership. |
| `payload/game_rumble_relay.h` | Per-controller feedback routing. |
| `payload/trigger_effect_state.h` | Validated trigger requests and per-controller cached state. |
| `payload/game_pad_bridge_status_main.c` | Shared capture logic for the one-shot export and optional live report. |
| `payload/report_web.c` | Integrated web worker on port 5914. Handles status, local diagnostic saves and normal shutdown requests. |
| `payload/report_capture.h` | Transfers one snapshot at a time. Only the supervisor samples the controller and game state. |
| `web/index.html` | Live status, controller activity, downloads and GitHub comment drafts. Embedded by `tools/embed_report_page.py`. |
| `payload/stop_game_pad_bridge_main.c` | Normal owned shutdown request. |

## Read path

The five read callbacks are `game_pad_read_state_stub`,
`game_pad_read_state_ext_stub`, `game_pad_read_stub`, `game_pad_read_ext_stub`
and `game_pad_get_data_internal_stub` in `wireless_ds4.c`.

A validated DS4 binding receives its real source packet. Known native DualSense
bindings and unmatched handles use Sony's original path. A source binding does
not grant another controller's data to an unrelated handle.

Publication endpoints belong to independently observed DS4 users. During a
game's controller-information or read call, the callback resolves the exact
Sony handle against the live client table and its user identity. Native
DualSense identity takes precedence over a cached index. Duplicate clients of
one user do not receive additional copies of that user's physical feed.

The installer and live callbacks prefer a standard pad to a disconnected
special port for the same user. An inactive special port can coexist with
a retained DualSense ID on the standard port. Multiple ordinary clients
still prevent ambiguous recovery. The port type and controller index are
separate fields.

Queued reads report one new bridged sample per publication and zero when the
publication repeats. An empty queued read retains the latest real packet in
sample zero: consumers that examine connection state on an empty update must
not see the disconnected game-local backing record. The zero return still
prevents duplicate queued events. Read capacities outside 1–64 retain the
original API path.

Source disconnection, expired leases, invalid arguments and native controllers
have explicit regression controls. Input and controller metadata use the same
source connection generation.

### Connection type

The title ID is checked again at installation. Only an exact `PPSA35889`
selects the NBA 2K27 policy. A reserved client word carries the selection
for this game only. Both information callbacks still require a matched
live DS4. Unknown titles and missing extension markers retain the default.

| Bridged DS4 response | Normal | NBA 2K27 profile |
| --- | --- | --- |
| Successful, usable dimensions | 1 | Keep 0, 1 or 2. Use 1 for other values. |
| Failed or synthesized, including 942-line touch normalization | 1 | 0 |

These are tested compatibility values. They do not establish a complete
firmware enumeration. Only the connection type at byte 10 varies. Device
class starts at byte 16. The connected flag, source generation, normalized
geometry, extended error data and standard port selection use RC10 rules.

## System menus and app changes

The supervisor compares the game's full application ID with
`SceShellCoreUtilAppFocus` on each input cycle. Control Center can keep the
game focused, so the supervisor also checks the overlay bit in
`SceShellCoreUtilPowerControl`. Both reads are nonblocking and leave the
system flags intact. The two signals operate independently, and a failed
poll retains the last known state. If the overlay observer cannot open, a
system-intercepted source report arms only that player's return-release guard.
Signals that were never observed remain unknown.

While either signal blocks gameplay, every bridged DS4 publishes a connected
neutral sample with its own timestamp and connection count. An intercepted
source report also produces neutral input. A stalled source gets a release
for each previously published live slot. On return, controls held in the menu
remain suppressed until released or centered. Unrelated controls resume
immediately. Filtering happens on a copy, leaving Sony's system input and
the native DualSense path alone.

## Installation and lifecycle

`wireless_ds4_game_bridge_install` validates the selected application's pad
library and controller ABI before redirecting its import slots. It handles
both PLT and ordinary callable imports. The library's own text is unchanged.
A bounded PS4 title classifier preserves native PS4 passthrough.

The table locator recognizes the handle-lookup reference and its matching
stride/span before considering heuristic candidates. A structurally anchored
empty table permits installation before the first controller opens. This lets
games query bridged connection information immediately after opening a DS4;
client creation or handle-generation changes do not require removing imports.

Copied code lives in `.text.ds4reader` and `.text.ds4gamebridge`. Keep these
regions self-contained; their allocation, arguments and executable extents
must match the target ABI. Review final machine code when changing copied
callbacks or helpers.

Reader cleanup closes owned handles and retains borrowed handles. Application
handoff and recovery use current process/source evidence. Status exports,
normal stop requests and actual process disappearance are separate observations.

A failed installation restores only entries still owned by this bridge and
verifies the result. An uncertain rollback blocks automatic reinstallation.
After publication a delayed game call can still reach the code. Its mapping
stays allocated until game exit. A detached reader can also still be returning
when it reports completion. Its allocation remains in the source process.
Repeated manual restarts therefore have a memory cost.

The supervisor replaces its state file atomically. Status checks the report
version, completion marker, heartbeat, lock and reader owner. Session summaries
rotate over eight suffixes for each firmware and game PID. Their frame counts
describe one reader interval and game statistics cover the whole attachment.

## Compatibility boundaries

Fixes operate on shared API, source ownership and lifecycle contracts. No
individual game title is selected for special input behavior. Firmware-specific
layout checks remain necessary; see [firmware support](FIRMWARE_SUPPORT.md).

Runtime simulation is a development aid. Host models and synthetic channels do
not establish physical multiplayer, radio hot-plug or rumble delivery.
See [testing](TESTING.md) for the validation matrix.
