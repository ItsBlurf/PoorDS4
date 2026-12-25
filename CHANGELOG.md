# Changelog

## Unreleased

Everything here is experimental and off by default. It was tested on one
console (13.60, chip `1286:2059`, first model DS4) with GTA VI. See
[usage](docs/USAGE.md#experimental-bluetooth-rumble) for the risks and limits.

- DS4 vibration. With an empty file `/data/poords4/ds4-rumble`, PoorDS4 writes
  the game's ordinary two-motor vibration to the DS4 over the console's own
  Bluetooth link. The pad is asked which channel takes its commands, and its
  microphone setting, light bar and input rate stay as they are. When the pad
  stops answering during the test at the start, rumble turns itself off.
- DualSense haptics as DS4 vibration. With a file `/data/poords4/ds4-haptics` as
  well, the haptic audio that a game plays for a DualSense is turned into the
  DS4's two motor speeds. Lasting effects fade, so that hits stand out. A game
  that asks whether its pad has haptics, as GTA VI does, is told that it has,
  while the DS4 is its only pad.
- The haptics file may hold a strength from 0 to 100; without a number it is 25.
  It can be changed while a game runs, and the screen confirms it. The word
  `test` starts a test of both motors.
- While this is on, a DS4 that stops sending input gives the game a pad with
  nothing pressed, instead of its last input for as long as the system repeats
  it.

## v0.3.0

Changes since [v0.2.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.2.0).

- Give Risk of Rain 2 (`PPSA06516`) 10 seconds after detection before
  controller setup. This addresses an intermittent startup problem.
  The wait remains interruptible during game changes or shutdown.
- Guard held input on menu return when controller reports were missing
  or reserved for the system. Each player resumes independently.
- Report normal shutdown if stopped while waiting for the first DS4.
- Reduce repeated discovery logs while preserving detection speed and
  optional detailed logging.

- Adapt carnagexix's NBA 2K27 workaround for `PPSA35889` in both controller
  information calls. Retain RC10 behavior elsewhere and for unknown native
  connection types on otherwise valid responses.
- Record the selected connection policy once in the installation report.
  Add regression checks for both players, native input and error responses.
- Expand the bug form with menu timing, return behavior and runtime details.
  See [attribution](NOTICE.md) and [release notes](RELEASE_NOTES.md).

### Controller selection and recovery

- Prefer a standard gamepad over a disconnected special port opened first
  by the same profile. Keep one recipient per physical input stream.
- Preserve assignments when players join out of order. Withhold input
  while the primary assignment is uncertain. Clear stale secondary input.
- Recover a same-profile DS4 when a disconnected DualSense leaves its ID
  behind. An inactive accessory no longer blocks this case. Preserve
  native controllers and the guard against ambiguous controller ownership.
- Count fresh DS4 reports for the reset shortcut, require release before
  repeating, and show a confirmation after a successful in-game refresh.

### Menus and game compatibility

- Check app focus and Control Center separately. Send neutral input while
  blocked and suppress controls held across menu exit or reader recovery.
- Use consistent stick, touch and trigger handling across players.
- Recognize eligible nested games after a launcher exits and check the
  selected process again before attaching. Accept controller imports in
  verified segments of applications linked above zero.
- Credit [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60) and
  [jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50) for the original
  application compatibility work and tests.

### Diagnostics and feedback

- Preserve the original title ID in installation and session reports.
  Include controller port type and distinguish module discovery failures.
- Reject stale status data and warn about incomplete shutdown. Rotate
  session summaries and distinguish reader counters from game counters.
- Earlier candidates added forwarding and diagnostics for ordinary
  vibration commands. Physical DS4 rumble remains unresolved.

## v0.2.0 — 21 October 2026

- Bind newly opened game clients to their independently observed DS4 user before
  the game's first controller-information check, including multiplayer joins.
- Preserve native controller identity when handles or player indexes change;
  reject duplicate clients that would copy one physical feed to another player.
- Locate the controller table from Sony's handle lookup and retain recovery
  routing for higher client indexes.

### Fixed

- Recognize longer controller-handle lookup loops, preventing an unrelated
  synchronization record from being mistaken for the controller table and
  leaving Isaac without input despite the active notification.
- Discover callable pad imports in ordinary relocation tables as well as PLT tables.
- Preserve complete import/NID identity and padded SDK symbol boundaries.
- Keep source ownership and native controller attribution separate across users and client indexes.
- Recover reader/application changes with current process and source state.
- Keep input and controller metadata on the same connection generation.
- Validate source snapshots across non-atomic transport copies.
- Observe new DS4 devices for already signed-in users and clean up owned handles correctly.
- Allow newly opened discovery handles to acquire device metadata across bounded
  reader iterations; release pending probes on shutdown and reject uncertain cleanup.
- Preserve installed game controller identities while refreshing the source reader.
- Cache compatible trigger requests using live queued input rather than an unused receiver flag.
- Retain the real DS4 packet on empty queued reads, preventing false device-loss updates in LEGO Party and similar consumers.
- Preserve native read-argument errors and route recovery-shortcut counters by validated logical controller slot.

### Changed

- Preserve the first failed installation report and allow optional per-controller
  log summaries without restarting the bridge.
- Restore the current controller implementation to the RC51 release line.
- Add self-contained compiled host checks and a clearer source/build guide.
- Keep normal controller, status and stop payloads separate.

### Validation

The regression suite passes on Windows and Linux. Earlier builds in this
release line confirmed Eden input and Isaac Repentance gameplay with a DS4
alone or a DS4 and DualSense on 11.60. Continuing a saved co-op run still
requires controllers for its existing players. Multiplayer with several DS4s, other firmware versions and
additional connection orders need more testing. The latest controller-table
correction passes captured-code controls on a PS5, and live Isaac reads receive
connected DS4 input. Gameplay in the affected tester setup still needs a retest.
DS4 vibration does not work in this build. The DS4 also lacks the DualSense's
haptic actuators and adaptive-trigger hardware, so those effects are not supported. Vibration
support is a low priority for now, but ideas, technical findings and pull
requests are welcome.
See [testing](docs/TESTING.md) and
[compatibility](docs/FIRMWARE_SUPPORT.md).

## Published versions

- [RC51](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.1.0-rc51)
- [RC44](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.1.0-rc44)
- [All releases](https://github.com/ItsBlurf/PoorDS4/releases)

Published release notes and Git history retain the earlier version history.
