# PoorDS4 v0.3.0

**Download `PoorDS4-v0.3.0.zip`** for the controller bridge, status and
stop helpers, guides and checksums.

## What's new since v0.2.0

- **PS5 menus.** Browse Control Center or Home without controlling your game.
  Release held buttons and center the sticks before returning to play.
- **Switching controllers.** Switch from DualSense to DS4 on the same
  profile. PoorDS4 can now clear a reconnect prompt without closing the game.
- **Local multiplayer.** Players keep their assignments when joining out
  of order. Disconnecting a controller clears its last input.
- **In-game reset.** Hold **L1 + R1 + L2 + R2** together to refresh controller
  detection. A notification confirms success. Release all four before repeating.
- **Risk of Rain 2.** PoorDS4 waits 10 seconds after detecting `PPSA06516`
  to give the game more time to load. Other games keep their previous timing.
- **Game compatibility.** PoorDS4 prioritizes the gamepad when a game opens
  an accessory port first. It also recognizes more collections that launch
  a second executable and more apps using PC5, Playden or Wine.
- **NBA 2K27.** An experimental workaround targets `PPSA35889` when sticks
  respond but buttons do nothing. The [original fork](https://github.com/carnagexix/nba2k27-fix)
  reported success on 11.60.
- **Diagnostics.** Reports retain the game ID and controller port details.
  Waiting for a DS4 produces fewer logs. Stopping during that wait now
  reports a normal shutdown.

## Upgrade

1. If PoorDS4 is running, save your progress and close the game. Send
   the previous version's `PoorDS4-stop.elf` and confirm shutdown.
2. Connect the DS4 and select your profile. Use a separate profile for
   each additional player.
3. Send `PoorDS4.elf` once through your ELF loader, then launch a game.
   Leave PoorDS4 running when switching games.

## Testing and known limits

On PS5 firmware 11.60, the R52 test build delivered input to ten games
across 12 switches with one wireless DS4. Risk of Rain 2 passed four
launch checks and an in-game reset. The stable release keeps R52's
controller code. These checks covered startup, input and recovery.

- DS4 vibration remains unavailable.
- Physical co-op, live DualSense swaps, other firmware, Need for Speed
  Unbound and Stellar Blade's remapping screen need further testing.
- Isolated PS5 tests covered two million reads and 21,120 multiplayer
  configurations. See `docs/TESTING.md` in the ZIP for details.

When [reporting an issue](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include the game ID and version, firmware, controller order and last working
PoorDS4 build. Run `PoorDS4-status.elf` while the problem is visible. Remove
account IDs, console addresses and other private details before sharing
the report and relevant log excerpt.

## Contributors

Thanks to everyone who helped shape v0.3.0.

- [jazscale (PR #50)](https://github.com/ItsBlurf/PoorDS4/pull/50) for improving controller detection when a launcher starts a second executable.
- [leolobato (PR #60)](https://github.com/ItsBlurf/PoorDS4/pull/60) for improving compatibility with PC5, Playden and Wine apps.
- [carnagexix](https://github.com/carnagexix/nba2k27-fix) for finding and testing the NBA 2K27 button workaround.
- [bornaradusin](https://github.com/bornaradusin/PoorDS4) for showing how to test both ways games request controller information.
- [bobrass (PR #51)](https://github.com/ItsBlurf/PoorDS4/pull/51) for improving bug reports about input problems after switching apps.

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

The included `NOTICE.md` lists contributors, community reports and sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
