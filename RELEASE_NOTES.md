# PoorDS4 v0.3.1-beta.3

**This diagnostic build helps explain why a connected DS4 may not control
a game. Gameplay on firmware 14.x remains unconfirmed.** You can stay on
[v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0) if it
works for you. Do not update your console just for this test.

## What changed

- The status report distinguishes multiple game or app matches from an
  incomplete, inconsistent or oversized app list. It shows how many
  consecutive reports recorded the same reason.
- The report includes the session and output totals, reader sequence,
  last read results and reset status.
- The PC comparison tool flags old setup files and keeps the controller
  readings visible when PoorDS4 cannot identify one game.

## What we learned on 14.42

[ReLyf47 tested FC 27](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8084007923).
Beta 2 recorded 11,316 successful queued reads and no queue errors, but
it could not identify a single game. The setup files were from an
earlier build. We still need a fresh report to distinguish the causes.

This build keeps startup recognition for 14.00, 14.10, 14.20, 14.22,
14.23, 14.40 and 14.42. Game selection, controller routing and vibration
behavior are unchanged.

## Testing

One wireless DS4 delivered input across ten PS5 games and nine switches
on 11.60. Both PC platforms passed all 42 tests. Isolated PS5 checks
covered two million simulated reads, 21,120 player joins and 69,120
disconnect and rejoin cycles. Physical multiplayer remains unverified.
DS4 vibration remains unavailable. See `docs/TESTING.md` for details.

## Try the beta

Download and extract `PoorDS4-v0.3.1-beta.3.zip`. Only `PoorDS4.elf`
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
   replaces the file. If the game still ignores the DS4, save a second
   report ten seconds later with the same game open.
3. [Share the report](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)
   with your firmware, loader and runtime versions, game name and update
   version. Tell us which controls worked. Please keep detailed logs private.

**No startup notification?** Check for a fresh
`/data/poords4/game-pad-bridge.log` marked `version=0.3.1-beta.3 build=fw-dfcd88c`.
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
