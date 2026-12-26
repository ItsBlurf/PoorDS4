# PoorDS4 v0.3.1-beta.2

**Help us get DS4 input working on PS5 firmware 14.x.** Beta 2 adds
one file you can share while a game is ignoring the controller. It shows
whether PoorDS4 detected the DS4, is waiting for the game or has an
active connection. **Gameplay on 14.x is still unconfirmed.**

If [v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0) works
for you, you can stay on it. Do not update your console just to try this beta.

## What we know about 14.x

[ReLyf47’s beta 1 report on 14.42](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8080613907)
shows a working DS4 reader, but no game session became active. The last
setup report was for `PPSA99058`, an ID used by the Overdrive homebrew
store. It passed the controller library checks, then failed at a memory
permission step. The status report came from a different launch, so
we can’t tell whether the same problem affected the other apps.

The earlier reports on [14.23 and 14.00](https://github.com/ItsBlurf/PoorDS4/issues/66)
and [14.10](https://github.com/ItsBlurf/PoorDS4/issues/67) predate beta 1.
We still need results from those versions.

## Changes since v0.3.0

- The bridge, status helper and stop helper now recognize **14.00, 14.10,
  14.20, 14.22, 14.23, 14.40 and 14.42**. All 67 earlier firmware entries
  remain in the SDK.
- Game-specific settings, controller handling and multiplayer routing
  are unchanged.

The older SDK could exit before PoorDS4 displayed a notification.
Your loader and runtime must also support your firmware.

## New in beta 2

- The status helper confirms when it saves `PoorDS4-report.txt`. The
  report leaves out account IDs, network addresses and button presses.
- A waiting game is listed separately from an active one. The helper
  checks whether a recent setup failure belongs to the same build,
  firmware, game and process before reporting it.
- All 40 tests passed on both Windows and Linux, including checks for
  mismatched launches, stale reports and game switches during capture.
- The report shows gamepad calls separately from other controller
  handles. Missing measurements no longer appear as zero.

## Beta 2 tests on PS5 firmware 11.60

One wireless DS4 delivered input to **10 games across 12 launches and
11 switches**. We checked 28 short reports against the detailed readings.
All four player slots matched in every comparison. Spider-Man 2 kept its
game connection through a diagnostic reader reset.

Risk of Rain 2 and Silksong kept receiving DS4 input while a separate
accessory port stayed disconnected. Risk of Rain 2 and Spider-Man 2
logged isolated missed reads. Both continued receiving input.
See `docs/TESTING.md` for the counts and what we could verify.

## Games tested on 11.60 in both betas

Both builds cleared input and completed cleanup on every switch.

| Game | Additional observations from beta 1 |
| --- | --- |
| Risk of Rain 2 | Connected on all three launches, once after four automatic retries. Game input paused during a PS5 overlay and resumed afterward. |
| Marvel's Spider-Man 2 | A diagnostic reset restarted the reader on the first try. The game kept its controller connection. |
| Grand Theft Auto VI | Stick and trigger input reached the game. PoorDS4 logged one missed read by the 39,000-update checkpoint. |
| Hollow Knight: Silksong | The gamepad received input while a separate accessory port stayed disconnected. |

EA SPORTS FC 26, TEKKEN 8, Split Fiction, Elden Ring, PRAGMATA and
Resident Evil Requiem also received input after switching games.

In each beta, an isolated PS5 test passed two million simulated reads,
21,120 player join configurations and 69,120 disconnect and rejoin cycles.
Beta 1 and v0.3.0 also gave identical results on 20 recorded game layouts.

**Known limits.** DS4 vibration remains unavailable. Physical co-op,
live DualSense swaps, the four-button reset gesture, standby recovery and
the stop helper still need live checks. See `docs/TESTING.md` in the ZIP
for the full results and the GTA VI exit comparison.

## Try the beta

Download and extract `PoorDS4-v0.3.1-beta.2.zip`. Only `PoorDS4.elf`
is needed for play. Keep the matching helpers for diagnostics and shutdown.

1. If PoorDS4 is running, save your progress and close the game. Send
   the previous version's `PoorDS4-stop.elf` and confirm shutdown.
2. Connect the DS4 and select your profile. Use a separate profile for
   each additional player.
3. Send `PoorDS4.elf` once through your ELF loader, then launch a game.
   Leave PoorDS4 running when switching games.

## Reporting a problem

1. Launch a **native PS5 game** and try the D-pad and sticks in its
   menu. If you use a store or launcher, test the game itself.
2. While the game is still open, send this ZIP’s `PoorDS4-status.elf`.
   When the notification names `PoorDS4-report.txt`, copy it from
   `/data/poords4/` before switching apps. Each successful capture
   replaces the file. Save a separate copy for each game.
3. [Share the report](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)
   with your firmware, loader and runtime versions, game name and update
   version. Tell us which controls worked. Please keep detailed logs private.

**No startup notification?** Check for a fresh
`/data/poords4/game-pad-bridge.log` marked `version=0.3.1-beta.2 build=fw-dfcd88c`.
If there’s no new log, tell us what the loader displayed. Please don’t
send another copy while PoorDS4 may still be running.

## Contributors

Thanks to Aleksei Kulaev, Gezine, EchoStretch and the
[PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk)
for the firmware updates, and to yungmyrx, poelleke, owen18991085-ops and ReLyf47
for the 14.x reports.

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

The included `NOTICE.md` lists contributors, community reports and sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
