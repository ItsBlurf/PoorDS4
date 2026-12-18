# PoorDS4 v0.2.1-rc10 (prerelease)

This update is for players whose DS4 controls the game while browsing PS5
menus, stops responding after a controller swap, or takes over another
player's controls.

**Download `PoorDS4-v0.2.1-rc10.zip`** for the bridge, status and stop
helpers, instructions and checksums. The source archive is for developers.
If you already use the tested RC10 build R49, the controller payload is
unchanged.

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
use the same shutdown procedure with RC10's helper first. Never run both
versions at once. If cleanup is incomplete, follow the recovery steps in
the included usage guide before reloading.

## What changed since v0.2.0

- **PS5 menus.** Opening Control Center or leaving the game keeps the DS4
  connected and sends neutral input. Buttons and sticks held in a menu
  must be released or centered before they control the game again.
- **Local co-op.** Players keep their assignments when a later player
  connects first. Switching from DualSense to DS4 on the same profile
  can recover without closing the game.
- **Controller detection.** A game may open a separate accessory port
  before its standard controller. RC10 prefers the gamepad and avoids
  copying one player's inputs to both ports.
- **Launchers and homebrew.** RC10 recognizes additional executable and
  import layouts. Thanks to [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60)
  and [jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50) for the
  original changes and tests.
- **Diagnostics.** Reports retain the game ID after exit, show port types
  and warn if shutdown could not complete.

## What was tested

On firmware 11.60, one DS4 delivered input to FC 26, TEKKEN 8, Split
Fiction, Risk of Rain 2, Hollow Knight: Silksong, Elden Ring, PRAGMATA,
Resident Evil Requiem, Marvel's Spider-Man 2 and GTA VI. These checks
covered startup and controller reads across nine game switches. A player
also reported that Silksong worked with their DS4.

## Known limitations and useful reports

- **DS4 vibration remains unresolved.** DualSense haptics and adaptive
  trigger effects are unavailable on DS4.
- **Need for Speed Unbound remains unconfirmed.** RC10 corrected two
  recorded cases of reversed port order. Neither report identified the
  game. Reports from [NFS Unbound](https://github.com/ItsBlurf/PoorDS4/issues/62)
  and [PC5](https://github.com/ItsBlurf/PoorDS4/issues/59) are especially useful.
- Up to four players were tested with modeled controllers. More physical
  co-op, other firmware, guest profiles and controller swaps need testing.
- After standby, check whether PoorDS4 is running and reload it if stopped.

When [reporting an issue](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include the game ID and version, firmware, controller order and last working
PoorDS4 build. Run `PoorDS4-status.elf` while the problem is visible. Remove
account IDs, console addresses and other private details before sharing
the report and relevant log excerpt.

Thanks to [ElCauaRey](https://github.com/reyzinhoplayoliver-design) and
everyone who tested games and shared reports.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
