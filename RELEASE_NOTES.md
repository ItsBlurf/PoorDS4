# PoorDS4 v0.3.1-beta.1

**PoorDS4 now recognizes seven more PS5 firmware versions at startup.**
Try this beta if you get no startup notification on 14.x. If
[v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0) works
for you, you can stay on it.

## Changes since v0.3.0

- The bridge, status helper and stop helper now recognize **14.00, 14.10,
  14.20, 14.22, 14.23, 14.40 and 14.42**. All 67 earlier firmware entries
  remain in the SDK.
- Game-specific settings, controller handling and multiplayer routing
  are unchanged.

The older SDK could exit before PoorDS4 displayed a notification. That may
explain [#66](https://github.com/ItsBlurf/PoorDS4/issues/66) and
[#67](https://github.com/ItsBlurf/PoorDS4/issues/67). **Startup and gameplay
on 14.x are still unverified.** Your loader and runtime must support your
firmware. Do not update your PS5 just to try this beta.

## Tested on firmware 11.60

One wireless DS4 delivered input to **10 games across 12 launches and
11 switches**. PoorDS4 cleared input and completed cleanup on every switch.

| Game | What we observed |
| --- | --- |
| Risk of Rain 2 | Connected on all three launches, once after four automatic retries. Game input paused during a PS5 overlay and resumed afterward. |
| Marvel's Spider-Man 2 | A diagnostic reset restarted the reader on the first try. The game kept its controller connection. |
| Grand Theft Auto VI | Stick and trigger input reached the game. PoorDS4 logged one missed read by the 39,000-update checkpoint. |
| Hollow Knight: Silksong | The gamepad received input while a separate accessory port stayed disconnected. |

EA SPORTS FC 26, TEKKEN 8, Split Fiction, Elden Ring, PRAGMATA and
Resident Evil Requiem also received input after switching games.

An isolated test on the PS5 passed two million simulated controller reads,
21,120 player join configurations and 69,120 disconnect and rejoin cycles.
The Windows and Linux test suites each passed all 33 tests. The beta and
v0.3.0 gave identical results on 20 recorded game layouts.

**Known limits.** DS4 vibration remains unavailable. Physical co-op,
live DualSense swaps, the four-button reset gesture, standby recovery and
the stop helper still need live checks on this beta. See `docs/TESTING.md`
in the ZIP for the full results and the GTA VI exit comparison.

## Try the beta

Download and extract `PoorDS4-v0.3.1-beta.1.zip`. Only `PoorDS4.elf`
is needed for play. Keep the matching helpers for diagnostics and shutdown.

1. If PoorDS4 is running, save your progress and close the game. Send
   the previous version's `PoorDS4-stop.elf` and confirm shutdown.
2. Connect the DS4 and select your profile. Use a separate profile for
   each additional player.
3. Send `PoorDS4.elf` once through your ELF loader, then launch a game.
   Leave PoorDS4 running when switching games.

## Reporting a problem

When you [report an issue](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include your firmware, loader and runtime versions and say whether the
startup notification appeared. Check for a fresh
`/data/poords4/game-pad-bridge.log` marked `version=0.3.1-beta.1 build=fw-dfcd88c`.
If PoorDS4 started, run `PoorDS4-status.elf` while the problem is visible.
Remove account details and console addresses before sharing logs.

## Contributors

Thanks to Aleksei Kulaev, Gezine, EchoStretch and the
[PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk)
for the firmware updates, and to yungmyrx, poelleke and owen18991085-ops
for the 14.x reports.

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

The included `NOTICE.md` lists contributors, community reports and sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
