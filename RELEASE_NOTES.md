# PoorDS4 v0.3.0-beta.1

**Download `PoorDS4-v0.3.0-beta.1.zip`** for the bridge, status and stop
helpers, guides and checksums. Back up important saves before testing.

## What's changed since v0.2.0

- **PS5 menus.** You can navigate Control Center or Home without moving
  your character. Buttons and sticks held in a menu stay inactive in the
  game until you release or center them. When a menu hides controller
  readings, you may need to release and press again on return.
- **Controller switching.** Switching from DualSense to DS4 on the same
  profile can now clear a reconnect prompt without restarting the game.
- **Local multiplayer.** Players keep their assignments when they join
  out of order. PoorDS4 clears input from disconnected players and avoids
  sending one controller's actions to two slots.
- **In-game reset.** The shoulder shortcut now confirms a successful
  refresh and waits for all four buttons to be released before repeating.
- **Game detection.** PoorDS4 prefers the gamepad when a game opens an
  accessory port first. This may help Need for Speed Unbound, which still
  needs a live test.
- **Launchers and homebrew.** PoorDS4 recognizes more games that start a
  second executable and more apps using PC5, Playden or Wine. Compatibility
  still depends on the individual game and runtime.
- **NBA 2K27.** The beta includes an experimental workaround for players
  whose sticks respond but buttons do nothing. It applies only to
  `PPSA35889`. The
  [original fork](https://github.com/carnagexix/nba2k27-fix) reported
  success on 11.60. This beta still needs gameplay confirmation.
- **Diagnostics.** Reports now retain the game ID after exit, identify
  controller ports and warn when shutdown is incomplete. Waiting for
  a DS4 generates fewer logs. Stopping during that wait now reports
  a normal shutdown.

## Upgrade

1. Save your progress and close the game. If a previous PoorDS4 build is
   running, send its stop helper and confirm shutdown before continuing.
2. Connect your DS4, choose the game profile and send `PoorDS4.elf` once
   through the PS5 ELF loader. Launch the game.
3. When adding players, give each one a separate profile. To refresh
   controller detection, release and then hold **L1 + R1 + L2 + R2**
   together on a recognized DS4. A successful in-game reset shows
   **PoorDS4: DS4 reader reset complete**. Release before the next hold.

To return to [v0.2.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.2.0),
use the same shutdown procedure with the beta's helper first. Never run both
versions at once. If cleanup is incomplete, follow the recovery steps in
the included usage guide before reloading.

## Tested on PS5

On firmware 11.60, R52 delivered input to all ten titles below with one
wireless DS4. Risk of Rain 2 (`PPSA06516`) now gets more time to start.
It received input when already open and after switches from FC 26,
Silksong and Spider-Man 2. Startup times vary and polling can take a few
extra seconds. Other games keep their previous startup timing.

On the earlier R50 build, one DS4 delivered input to ten games on firmware
11.60. The same beta stayed active across nine game switches. These
checks covered startup, controller reads and recovery.

| Games | What happened |
| --- | --- |
| Risk of Rain 2 | Control Center suppressed game input and input resumed on return. The reader recovered in one attempt after a diagnostic reset request without closing the game. |
| Hollow Knight: Silksong | The ordinary controller worked alongside a disconnected accessory port, as in Risk of Rain 2. |
| EA SPORTS FC 26, TEKKEN 8, Split Fiction | Input continued after each switch. Early disconnected counts in FC 26 and TEKKEN 8 stayed flat between checks. |
| Elden Ring, PRAGMATA, Resident Evil Requiem | Each game received DS4 data on its assigned controller. |
| Marvel's Spider-Man 2 | One missed snapshot was followed by 1,200 more delivered frames without another miss. |
| Grand Theft Auto VI | The final check showed 2,677 controller samples and no mismatched calls. |

## Automated testing and limits

- Isolated R52 tests on PS5 passed 19,040 menu transitions, two million
  controller reads, 21,120 join configurations and 69,120 recovery cycles.
- All 33 tests passed on Windows and Linux. The missed-read test covered
  3,602 cases. See `docs/TESTING.md` in the ZIP for the full results.
- The shortcut and up to four players were tested with modeled controllers.
  Physical co-op, live DualSense swaps, other firmware and Stellar Blade's
  remapping menu still need testing.
- **DS4 vibration remains unresolved.** DualSense haptics and adaptive
  trigger effects are unavailable on DS4.

When [reporting an issue](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include the game ID and version, firmware, controller order and last working
PoorDS4 build. Run `PoorDS4-status.elf` while the problem is visible. Remove
account IDs, console addresses and other private details before sharing
the report and relevant log excerpt.

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

The included `NOTICE.md` lists contributors, community reports and sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
