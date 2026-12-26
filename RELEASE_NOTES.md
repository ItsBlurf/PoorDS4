# PoorDS4 v0.3.1-beta.4

**This build tries to restore DS4 input when apps briefly overlap on
firmware 14.x.** Gameplay on 14.x is still unconfirmed. If
[v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0) works
for you, you can stay on it. Do not update your console for this test.

## What changed

- PoorDS4 checks sooner if it cannot identify one game during launch.
  When focus changes, it can check again before the next scheduled retry.
- If several apps remain visible, PoorDS4 prompts once. Save progress
  and close other games or launchers. PoorDS4 keeps trying automatically.
- Earlier firmware keeps the original timing. Game startup delays, per-player
  controller routing, menu handling and vibration behavior are unchanged.

## What we know

[The FC 27 report on 14.42](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8084007923)
showed a working DS4 reader and no active game session. The report did
not identify the game or say how long the conflict lasted. This change
can help when the conflict clears. PoorDS4 still waits if it cannot
identify one game safely.

## Testing

The new timing recovered 410 previously unsuccessful simulated launches.
All 43 tests passed on Windows and Linux. The corrected beta delivered
DS4 input across **13 launches of ten PS5 games** on 11.60. Spider-Man 2
kept its game connection through a diagnostic reader reset. A Way Out
stayed in native PS4 mode. See `docs/TESTING.md` for the full results.

We tested one physical DS4. Multiplayer and 14.x timing were simulated.
Live co-op and 14.x gameplay remain unconfirmed. DS4 vibration remains
unavailable.

## Try the beta

Download and extract `PoorDS4-v0.3.1-beta.4.zip`. Only `PoorDS4.elf`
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
`/data/poords4/game-pad-bridge.log` marked `version=0.3.1-beta.4 build=fw-dfcd88c`.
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
