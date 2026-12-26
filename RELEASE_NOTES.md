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

## How to test beta 4

1. Extract `PoorDS4-v0.3.1-beta.4.zip`. If PoorDS4 is already running,
   save your progress, close the game and send `PoorDS4-stop.elf`
   from the old build. Wait for shutdown before continuing.
2. Connect one wireless DS4, select your profile and send `PoorDS4.elf`
   **once** through your ELF loader.
3. Launch a native PS5 game. At the main menu, try moving the selection
   with the D-pad and left stick, then try a button. Tell us if input
   works immediately, starts after a delay or never works.
4. If you see a multiple-app warning, save your progress and close the
   other game or launcher. Return to the game and check whether input
   comes back without restarting PoorDS4.

## How to send logs on GitHub

1. **Keep the game open.** Send `PoorDS4-status.elf` from the same ZIP.
   When the save notification appears, use FTP or a web file manager on
   your PC to copy `/data/poords4/PoorDS4-report.txt` from the PS5.
2. If input is missing, rename the copy to `report-1.txt`. Wait 10 seconds,
   try the controls again and send **only** `PoorDS4-status.elf`. Save the
   new file as `report-2.txt`. Each capture replaces the file on the PS5.
3. For 14.x, reply to [issue #66](https://github.com/ItsBlurf/PoorDS4/issues/66)
   or [#67 for 14.10](https://github.com/ItsBlurf/PoorDS4/issues/67).
   For a different problem, [open a bug report](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml).
   Drag the `.txt` files into the comment or **Diagnostics** box, wait for
   the uploads to finish, then submit.

Include your **PS5 firmware, loader and kstuff version, game name and
update version**, which controllers were connected and what happened.
Working 14.x results are welcome too. Keep reports for each game separate.

**No notification or report?** Tell us what the loader displayed and
whether `/data/poords4/game-pad-bridge.log` contains a fresh
`version=0.3.1-beta.4` line. If it does, paste that line and any nearby
errors after removing account IDs and addresses. Skip old logs from
other games or builds.

## What we tested

The new timing recovered 410 previously unsuccessful simulated launches.
All 43 tests passed on Windows and Linux. The corrected beta delivered
DS4 input across **13 launches of ten PS5 games** on 11.60. Spider-Man 2
kept its game connection through a diagnostic reader reset. A Way Out
stayed in native PS4 mode. See `docs/TESTING.md` for the full results.

We tested one physical DS4. Multiplayer and 14.x timing were simulated.
Live co-op and 14.x gameplay remain unconfirmed. DS4 vibration remains
unavailable.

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
