# Changelog

## v0.3.1-beta.7 (prerelease)

- Fix dashboard Stop and diagnostic saves in Firefox and WebKit browsers.
- Identify saved captures by game ID, session and time; warn about changed
  labels, games, controller layouts or counters before copying older readings.
- Preserve drafts across status failures and flag captures that span a change.
- Allow a fresh recognized-controller request to retry a skipped setup and
  rediscover controllers before trying again.
- Handle the normal reset file during reader recovery. Wait for the affected
  app to close if reset cleanup fails.
- Avoid repeated reader restarts when a reset marker cannot be consumed.
- Add close-app guidance for repeated bridge-readiness failure.
- Guard returning held controls per player when the overlay observer is
  unavailable and a source report shows system interception.
- Explain stopped setup and cleanup waits in the dashboard.
- Report the exact refused step on a failed setup (which allocation call on
  14.x) and record why a read returned no input; observability only, with no
  change to input acceptance.

The final beta 7 candidate had advancing connected reads in ten PS5 titles
on 11.60 with one DS4, native PS4 passthrough and a software reader reset.
This build adds the supervisor-side diagnostics above; its controller, reader
and in-game bridge code is byte-identical to that candidate, and it was
re-verified on 11.60 (clean boot, error-free DS4 reads, Risk of Rain 2 and GTA
VI bridged through game switches and exit). The host suite passes, with two
POSIX-socket tests that run on Linux/WSL only. GTA VI recorded one isolated read
rejection with continued input. Physical reconnection, real multiplayer and
14.x hardware remain outside the local hardware results. Controller routing and
vibration behavior are unchanged.
See [verification](docs/TESTING.md#beta-7-verification).

## v0.3.1-beta.6 (prerelease)

- Recover from the memory-permission failure (`error=code_mprotect_rx`) that
  blocked game setup on firmware 14.x. When a console refuses the request to
  make the bridge code executable, PoorDS4 widens the mapping's maximum
  protection and retries once. Earlier firmware is unaffected: the original
  request is always tried first, and the recovery runs only on 14.x and only
  after a refusal.
- Credit the origin of this approach (mja00's kstuff-ng work, extended by
  Fenix46) and the 14.42 report from 311budz. See [NOTICE](NOTICE.md).
- Give 14.x testers an on-screen notice and a failure file if setup is still
  refused at the import-import stage, instead of a silent wait.
- Record how many mapping entries were changed in the setup report
  (`code_mprotect_widen` / `slot_mprotect_widen`) for diagnosis.

Controller routing, multiplayer, menu behavior and vibration are unchanged.
In-game input on 14.x still needs confirmation from a tester on that firmware.

## v0.3.1-beta.5 (prerelease)

- Start the controller bridge and dashboard with one `PoorDS4.elf`.
  View each player’s activity or stop PoorDS4 after closing the game.
- Capture two readings ten seconds apart, download a report or prepare
  a GitHub comment. The included offline page also accepts saved reports.
- Keep the next 14.x game check on schedule when focus changes.
- Report the final setup result when retries end. A later attempt that
  never reached a ready state no longer inherits an earlier error.

The 14.42 setup issue remains open. Controller routing and vibration
behavior are unchanged.

## v0.3.1-beta.4 (prerelease)

- Retry sooner on 14.x if a launch temporarily leaves the game unclear.
  A foreground change can wake the wait early without moving the next
  scheduled check.
- Show one recovery prompt for a lasting conflict between multiple apps.
- Keep the original wait on earlier firmware, existing game startup
  delays, controller handling, multiplayer routing and menu behavior.

## v0.3.1-beta.3 (local testing)

- Distinguish different reasons why PoorDS4 cannot identify a single game.
- Include consecutive wait observations, session totals and reader results
  in the short report.
- Keep the specific waiting state and controller evidence in the PC
  summary. Identify old setup reports from a different build.
- Retain beta 2 game handling, firmware recognition and player routing.

## v0.3.1-beta.2

- Add a short, shareable status report and a save notification for
  diagnosing missing in-game input on 14.x.
- Identify a waiting or skipped title separately from an active game.
  Flag captures that change during collection.
- Separate gamepad calls from other handles, omit unavailable counts
  and flag resets during capture.
- Verify input and short reports on 11.60 across ten PS5 games using
  one wireless DS4.
- Add an offline comparison tool for detailed files from both betas.
- Keep beta 1’s firmware list, controller behavior and multiplayer routing.

## v0.3.1-beta.1

- Update the bridge, status and stop helpers to recognize 14.00, 14.10,
  14.20, 14.22, 14.23, 14.40 and 14.42 at startup.
- Verify the release SDK and rebuild all three files together to avoid
  packaging helpers left over from a previous build.
- Keep v0.3.0 controller handling, game workarounds and layout checks.

One wireless DS4 delivered input to ten games on 11.60. A tester on
14.42 confirmed startup and DS4 detection but reported no in-game input.
See the [beta results](docs/TESTING.md#firmware-beta-results).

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
