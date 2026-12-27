# Firmware and compatibility

PoorDS4 requires a jailbroken PS5 environment with the SDK services and remote
syscall support used by the bridge. Firmware recognition and successful game
input are separate checks.

## v0.3.1-beta.7

This beta fixes dashboard actions, saved-capture labeling and ordinary
retry/reset handling, including the per-player held-control fallback when
overlay observation is unavailable. Controller routing is unchanged. The final
candidate was checked locally on **11.60 with one DS4** across ten PS5 titles,
native PS4 passthrough and a software reader reset.
See [the exact scope](TESTING.md#beta-7-verification).

### Community evidence from beta 6

| Firmware | What the reports establish |
| --- | --- |
| 14.42 | Users reported working DS4 input in [Juicy Realm](https://github.com/ItsBlurf/PoorDS4/issues/67#issuecomment-8103552315) and [FC 27](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8109415861). Other setup and recovery failures remain open. |
| 14.00 | A user reported working DS4 input in [PS5SX3 / Project Diva](https://github.com/ItsBlurf/PoorDS4/issues/67#issuecomment-8109393932). This is emulator evidence. |
| 14.40 | A [Hades setup report](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8122198095) stopped after six attempts without an active session. The cause is unconfirmed. |
| 14.10 / 14.23 | No matched beta 6 success was established in the reviewed reports. An issue's title does not establish the firmware of every reply. |

The Tekken 8 mixed-controller comment repeats FC 27's saved readings.
The player's success report is useful, but those readings do not verify
a separate multiplayer session. Beta 7 makes old or changed captures clearer.

Physical late connection/reconnection and mixed-controller play still need
matched before/after evidence. Local software-reset tests do not establish
Bluetooth pairing behavior on 14.x. Do not update your console just to test.

The older qualification notes below describe what was known for each build
at the time; the community results above are newer.

## v0.3.1-beta.6

Beta 6 addresses the memory-permission failure that stopped game setup on
firmware 14.x. On 14.x the system no longer skips the kernel's maximum
protection check, so the request to make PoorDS4's in-game code executable
(`error=code_mprotect_rx`) was refused. PoorDS4 now widens the game mapping's
maximum protection and retries, the same cause and approach a
[14.42 report](https://github.com/ItsBlurf/PoorDS4/issues/71#issuecomment-8099517834)
identified. Credit for the approach is in [NOTICE](../NOTICE.md).

This is gated tightly so nothing else changes:

- The original request is always made first. Only a refusal on a firmware
  whose major version is 14 triggers the recovery; 13.60 and earlier reach
  identical code and make identical calls.
- The recovery changes only a two-byte maximum-protection field, and only
  after it has read the whole target range, confirmed it is PoorDS4's own
  mapping with the expected bounds and access, and rechecked the entry
  immediately before the write. Any surprise aborts without writing.
- The in-game controller and reader code is byte-for-byte identical to
  beta 5.

**Verified:** builds reproducibly with the pinned SDK; 54 host tests on
Windows and Linux; the widen path exercised on a real 11.60 console against
its own process, where it raised a mapping's limit by exactly the execute
bit and the page then ran; and beta 6 itself started on 11.60, detected a
wireless DS4 and ran its reader with no regression. **In-game input on
14.x is not yet confirmed** and needs a tester on that firmware; on 11.60
the new path never runs.

Testing on 14.x needs a current kstuff for that firmware.
[kstuff-NG v1.06](https://github.com/EchoStretch/kstuff-ng/releases/tag/v1.06)
shipped it as a separate `kstuff-14xx.elf`; later releases ship a single
`kstuff.elf` that covers 1.00-14.42 and selects the 14.x path at runtime, so
use whichever file your kstuff release provides. A current kstuff also performs
the same `max_protection` widen in its own 14.x `mprotect` path, so PoorDS4's
request may already succeed before its recovery runs; the recovery still covers
kstuff builds whose widen does not reach PoorDS4's cross-process request.

## v0.3.1-beta.5

One `PoorDS4.elf` starts the controller and [web panel](USAGE.md#poords4-web).
The integrated development build was tested on 11.60 with one wireless DS4.
Beta 5 recognizes 14.00, 14.10, 14.20, 14.22, 14.23, 14.40 and 14.42
at startup. **Gameplay on 14.x remains unverified for this release.**

[311budz reported DS4 input in ProsperoEden on 14.42](https://github.com/ItsBlurf/PoorDS4/issues/71#issuecomment-8099517834)
using a modified beta 4. The report covers that build and app only.
The 14.42 setup issue remains open.

Two setup outcomes have been reported with beta 4.

- On [14.10 with Sackboy](https://github.com/ItsBlurf/PoorDS4/issues/69),
  PoorDS4 identified the title. The final setup attempt ended without a
  ready game session. The earlier attempts had a different result.
- On [14.42 with GTA VI](https://github.com/ItsBlurf/PoorDS4/issues/70),
  the DS4 was connected but setup reported a memory permission failure.
  The same title and beta 4 build received input on 11.60.

Beta 5 uses the final setup result for both the automatic failure report
and the dashboard. An earlier permission error no longer carries over when
the last attempt ended without a ready session. See the
[reporting guide](USAGE.md#quick-report).

## v0.3.1-beta.4 recovery trial

[ReLyf47's 14.42 retest](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8095926162)
identified FC 27 in both the DS4 and mixed-controller reports. Both
showed a recent memory permission failure, zero sessions and zero
output frames. The final setup file matches this launch. A skipped
game does not provide a live controller snapshot. The reports cannot
establish whether player two would have received input.

On 11.60, beta 4 delivered input to FC 26 and nine other games. The
FC tests used different editions. The GTA VI comparison narrows the
difference, but the reports cannot isolate firmware from the rest of
the console environment. The 14.42 permission failure remains open.

On firmware 14.x only, PoorDS4 checks again after 250, 500 and 1,000 ms
if a launch leaves the game unclear. It then returns to the one-second
interval. A focus change can trigger an earlier check. The game still
has to qualify independently and complete the normal startup wait.
A persistent ambiguity still prevents a session.

The [timing comparison](TESTING.md#beta-4-timing-comparison) reproduced
a temporary conflict that can starve the old loop. We do not know if the
14.42 player encountered that exact pattern. There is no confirmed 14.x
gameplay result.

## v0.3.1-beta.3 field diagnostics

The [FC 27 report on 14.42](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8084007923)
recorded a connected DS4 and zero game sessions. Beta 2 could not
identify one game. Both setup files came from beta 1.
[Another 14.42 report](https://github.com/ItsBlurf/PoorDS4/issues/67#issuecomment-8092853762)
describes a startup notification and no input. It does not include a
matching status report.

Beta 3 keeps the current firmware list and game selection rules. Its
[waiting reasons](USAGE.md#when-poords4-cannot-identify-one-game)
distinguish multiple apps from incomplete, inconsistent or oversized
app lists. None of these conditions is confirmed as the cause on 14.42.

## v0.3.1-beta.2

Beta 2 adds a [shareable status report](USAGE.md#diagnostics) to help
diagnose 14.x. The firmware list and controller behavior are unchanged.
On 11.60 we confirmed input with one wireless DS4 in the same ten games
as beta 1. See [beta 2 results](TESTING.md#firmware-beta-results).
No 14.x gameplay has been verified.

## v0.3.1-beta.1

The bridge and both helpers use the same [SDK startup code](https://github.com/ps5-payload-dev/sdk/commit/dfcd88c5b30c6afd60a8ee771e46fef23e6a6aa0).
The table describes which firmware versions the SDK recognizes at startup.

| Firmware | Change from v0.3.0 | Console evidence |
| --- | --- | --- |
| Earlier releases through 13.60 | All 67 previous SDK entries retained | Local tests on 11.60 with one wireless DS4 |
| 14.00, 14.10, 14.20, 14.22 | Added with SDK updates through v0.50 | Unverified |
| 14.23, 14.40 | Added upstream after v0.50 | Unverified |
| 14.42 | Added upstream after v0.50 | One community report confirmed startup and DS4 detection. No successful game session was recorded. |

The [14.42 report](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8080613907)
is from a different tester than the original 14.23 report. Its final
setup attempt was for `PPSA99058`, an ID used by Overdrive. See the
[field report](TESTING.md#community-report-on-1442) for what that tells us.

On an unrecognized version, the older SDK could exit before PoorDS4
displayed its first notification. That fits the symptoms in
[#66](https://github.com/ItsBlurf/PoorDS4/issues/66) and
[#67](https://github.com/ItsBlurf/PoorDS4/issues/67). Those reports do
not establish that the SDK was the only cause.

The loader, runtime services and controller layout must also work on
that firmware. Do not update your console just to try the beta.
See [startup troubleshooting](USAGE.md#diagnostics) and
[the beta test checklist](TESTING.md#firmware-beta-checks).

### Tested games

These editions received DS4 input on 11.60 with betas 1, 2 and 4.
The counts below cover the corrected beta 4 run. Betas 1 and 2 each had
one FC 26 launch. Other editions, modes and updates can behave differently.

| Game | Title ID | Game version | Beta 4 launches |
| --- | --- | --- | ---: |
| Risk of Rain 2 | `PPSA06516` | 01.004.100 | 3 |
| EA SPORTS FC 26 | `PPSA27360` | 01.000.018 | 2 |
| Hollow Knight: Silksong | `PPSA12544` | 01.000.010 | 1 |
| TEKKEN 8 | `PPSA10595` | 03.000.001 | 1 |
| Split Fiction | `PPSA08560` | 01.500.000 | 1 |
| Elden Ring | `PPSA04609` | 01.018.001 | 1 |
| PRAGMATA | `PPSA02530` | 01.300.000 | 1 |
| Resident Evil Requiem | `PPSA31246` | 01.310.000 | 1 |
| Marvel's Spider-Man 2 | `PPSA08338` | 01.005.001 | 1 |
| Grand Theft Auto VI | `PPSA38500` | 01.002.001 | 1 |

The gamepad and disconnected accessory were tracked separately in
Risk of Rain 2 and Silksong. A disconnected accessory in a report is
expected while the ordinary gamepad continues receiving input.
See [beta test results](TESTING.md#firmware-beta-results) for the
launch order, reset, menu and multiplayer checks.

## Layout profiles

The current source contains exact profile candidates for:

| Firmware | Profile identifier |
| --- | --- |
| 6.02 | `0x06020004` |
| 8.60 | `0x08600004` |
| 10.01 | `0x10010000` |
| 11.60 | `0x11600005` |
| 12.40 | `0x12400009` |

An exact profile is accepted only when its runtime fingerprints and ABI checks
match. Structural discovery can recognize other compatible layouts, but a
firmware number alone does not establish support. Unknown or inconsistent
layouts are reported rather than assumed compatible.

## v0.3.0

The NBA 2K27 workaround is limited to `PPSA35889`, the edition identified
in [issue #52](https://github.com/ItsBlurf/PoorDS4/issues/52). The
[original fork](https://github.com/carnagexix/nba2k27-fix/blob/c124508a3b6e1e61058a3c0186583da56dd467e6/README.md)
reports working digital controls on 11.60. Neither NBA 2K27 nor Stellar
Blade was available for the R52 run.

R52 repeated the ten game checks below on firmware 11.60 using one
wireless DS4. Earlier builds sometimes missed Risk of Rain 2 at launch.
Only `PPSA06516` now gets a longer startup wait. A different edition or
an unknown title ID retains the usual timing. See [R52 test coverage](TESTING.md)
for the launch orders and limitations.

### Earlier R50 results on firmware 11.60

A single R50 process delivered input to ten games across nine switches.
One physical DS4 was connected. Both reports for each game showed the same
title, controller handle and an active reader. All ten titles used the
default connection policy. The first two counts include all sampled
controller responses. The final column counts additional calls matching
the DS4 handle, including controller queries.

| Game | Title ID | First count | Second count | Added matching calls |
| --- | --- | ---: | ---: | ---: |
| Risk of Rain 2 | `PPSA06516` | 60,419 | 60,860 | 222 |
| Hollow Knight: Silksong | `PPSA12544` | 2,997 | 3,880 | 475 |
| EA SPORTS FC 26 | `PPSA27360` | 2,671 | 6,018 | 8,695 |
| TEKKEN 8 | `PPSA10595` | 778 | 1,014 | 236 |
| Split Fiction | `PPSA08560` | 548 | 920 | 372 |
| Elden Ring | `PPSA04609` | 472 | 709 | 237 |
| PRAGMATA | `PPSA02530` | 3,349 | 4,361 | 1,012 |
| Resident Evil Requiem | `PPSA31246` | 2,455 | 3,164 | 709 |
| Marvel's Spider-Man 2 | `PPSA08338` | 5,424 | 5,931 | 845 |
| Grand Theft Auto VI | `PPSA38500` | 263 | 381 | 236 |

The time between snapshots varied by game. Compare each row with itself.
Risk of Rain 2 was sampled after an in-game reader reset.
Risk of Rain 2 and Silksong also queried disconnected accessory ports.
Their accessory responses stayed neutral while the ordinary controller
received DS4 data. The other eight games had no mismatched calls in the
paired checks.

RC10 had previously passed startup checks on the same ten titles. A player
also confirmed Silksong gameplay on RC10. See [testing](TESTING.md) for
the menu, recovery and controller checks.

### Still needs testing

- NBA 2K27 gameplay, including stick clicks, and the Stellar Blade button
  remapping screen. The NBA workaround is limited to the ID shown above.
- Physical co-op with multiple DS4s or guest profiles, different orders
  of connection and live DualSense-to-DS4 swaps on this release. Automated checks
  use up to four modeled controllers.
- Need for Speed Unbound. Two earlier captures showed the accessory
  opening before the standard pad. R52 passed both replays, but the
  original records did not identify the game.
- PC5, Playden, individual Wine titles and games that replace their
  launcher with a different executable. The layout tests cover specific
  cases. Check actual input after the transition.
- Other firmware and controller combinations. DS4 rumble remains unresolved.
  DualSense haptics and adaptive trigger effects require different hardware.

## Earlier builds

On 11.60, players confirmed Eden input and Isaac Repentance gameplay with
a DS4 alone or alongside a DualSense. A later Isaac report exposed a
longer handle lookup loop. The corrected lookup passed captured-code
tests and delivered connected input in a live session. The affected
tester's exact setup still needs a gameplay retest. A saved co-op run
can also require the original players to reconnect.

For a useful report, include the firmware, build, game ID and version,
controller order and fresh diagnostics. See [usage](USAGE.md) and
[testing](TESTING.md).
