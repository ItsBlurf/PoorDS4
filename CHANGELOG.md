# Changelog

## Unreleased — 0.2.1-rc10

- Prefer the standard gamepad when a game opens a disconnected accessory
  first for the same player. Keep one input stream per player.
- Allow a same-profile DS4 to recover an inactive standard DualSense
  entry when the other client is a disconnected accessory.
- Include the port type in install reports for troubleshooting.

- Handle a nested executable when the process name is truncated at a
  directory separator. Continue checking its full image path.
- Preserve valid controller imports alongside an unreadable symbol name
  when its target is in a verified high segment of the same module.
- Keep the title ID from installation in diagnostics, including session
  summaries written after a game exits or changes executable.

- Recognize controller imports in games linked above zero when the loaded
  module lists a segment containing the entire import slot.
- Recognize a single nested game executable after its launcher exits.
  Recheck the selected process before installing.
- Distinguish unavailable module data from an unreadable module list.
- Credit leolobato (#60) and jazscale (#50) for the original changes and tests.

- Keep the primary controller tied to its assigned player when another
  player opens first. Stop publication when the assignment is unavailable.
- Confirm successful in-game DS4 reader resets on screen. Preserve held
  menu controls during reader recovery and suppress a held reset combination
  on return until released.
- Match the menu return threshold to the stick dead zone.
- Warn when a live game could not be detached completely at shutdown.

- Resolve the current device ID before querying DS4 identity for feedback.
  Test handle and ID changes independently for all four players.
- Add a motion comparison to the optional motor test. The normal release
  never starts a vibration test automatically.

- Reclaim a disconnected DualSense entry for the same profile's live DS4
  when its device ID lingers and the game has a single client for that user.
  Keep active DualSense and ambiguous controller entries on their native path.
- Preserve a short ordinary vibration pulse when the game sends zero before
  the relay polls. Log nonzero acknowledgments separately from stop commands.

- Keep DS4 input out of the game while Control Center is open or another
  application has focus. The game keeps its controller assignment.
- Prevent held menu controls from carrying over when you return to the game.

- Reserve controller assignments before filling empty slots. Drop stale
  secondary input, retry failed releases and skip repeated source reports.
- Apply stick and touch handling consistently and isolate trigger state by user.
- Count the reset shortcut at the DS4 source and require a release to rearm.
- Forward ordinary vibration requests on active DS4 routes. Discard old
  requests after recovery and silence feedback in system menus.
- Verify cleanup, distinguish uncertain shutdown from a clean stop and reject
  stale supervisor reports. Rotate session summaries and label counter scopes.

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
requires controllers for its
existing players. Multiplayer with several DS4s, other firmware versions and
additional connection orders need more testing. The latest controller-table
correction passes captured-code controls on a PS5, and live Isaac reads receive
connected DS4 input. Gameplay in the affected tester setup still needs a retest.
DS4 vibration does not work in this build. The DS4 also lacks the DualSense's
haptic actuators and
adaptive-trigger hardware, so those effects are not supported. Vibration
support is a low priority for now, but ideas, technical findings and pull
requests are welcome.
See [testing](docs/TESTING.md) and
[compatibility](docs/FIRMWARE_SUPPORT.md).

## Published versions

- [RC51](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.1.0-rc51)
- [RC44](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.1.0-rc44)
- [All releases](https://github.com/ItsBlurf/PoorDS4/releases)

Published release notes and Git history retain the earlier version history.
