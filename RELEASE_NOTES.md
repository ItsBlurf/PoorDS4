# PoorDS4 v0.3.0-beta.1

**Download `PoorDS4-v0.3.0-beta.1.zip`** for the bridge, status and stop
helpers, instructions and checksums. Use `SHA256SUMS.txt` to verify the
download. The source archive is for developers.

**Prerelease for wireless DualShock 4 controllers.** One PS5 on firmware
11.60 delivered DS4 input to ten games through nine game switches.
Back up important saves before trying the beta. DS4 rumble remains unresolved.

## NBA 2K27

If the sticks work but the buttons do nothing, the beta automatically
changes the controller connection information reported to `PPSA35889`.
It keeps existing button mappings and leaves all other title IDs,
including NBA 2K26 and Stellar Blade, on the previous behavior.

[carnagexix](https://github.com/carnagexix/nba2k27-fix/blob/c124508a3b6e1e61058a3c0186583da56dd467e6/README.md)
reported working buttons in the original fork on 11.60. This beta limits
the workaround to the reported edition and filters unexpected values.
NBA gameplay with this beta, including L3/R3, co-op and the 13.42 setup in
[issue #52](https://github.com/ItsBlurf/PoorDS4/issues/52), remains unverified.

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

## What changed since v0.2.0

- **PS5 menus.** Opening Control Center or leaving the game keeps the DS4
  connected and sends neutral input. Buttons and sticks held in a menu
  must be released or centered before they control the game again.
- **Local co-op.** Players keep their assignments when a later player
  connects first. Switching from DualSense to DS4 on the same profile
  can recover without closing the game.
- **Controller detection.** A game may open a separate accessory port
  before its standard controller. PoorDS4 prefers the gamepad and avoids
  copying one player's inputs to both ports.
- **Launchers and homebrew.** PoorDS4 recognizes additional executable and
  import layouts. Thanks to [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60)
  and [jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50) for the
  original changes and tests.
- **Diagnostics.** Reports retain the game ID after exit, show port types
  and warn if shutdown could not complete.

## Live PS5 results

**Firmware 11.60, one physical wireless DS4, build R50.** Two reports per
game confirmed the title, controller assignment and increasing input counts.
These were startup and input checks. Gameplay coverage varies by title.

| Games | What happened |
| --- | --- |
| Risk of Rain 2 | Control Center suppressed game input and input resumed on return. The reader recovered in one attempt after a diagnostic reset request without closing the game. |
| Hollow Knight: Silksong | The ordinary controller worked alongside a disconnected accessory port, as in Risk of Rain 2. |
| EA SPORTS FC 26, TEKKEN 8, Split Fiction | Input continued after each switch. Early disconnected counts in FC 26 and TEKKEN 8 stayed flat between checks. |
| Elden Ring, PRAGMATA, Resident Evil Requiem | Each game received DS4 data on its assigned controller. |
| Marvel's Spider-Man 2 | One missed snapshot was followed by 1,200 more delivered frames without another miss. |
| Grand Theft Auto VI | The final check showed 2,677 controller samples and no mismatched calls. |

The bridge sent neutral input and completed cleanup on all nine game
exits. An interruption in remote diagnostics left the same game and
bridge running. The console continued delivering input during that gap.

## Automated checks

- The isolated PS5 test passed 5,280 join orders, 4,608 player reorders,
  40 controller swaps, 35,840 port checks, 1,680 controller information
  responses and 190 checks across 13 captured layouts.
- All 31 tests passed on both Windows and Linux. Ten checks also passed
  with memory and undefined behavior sanitizers. The missed-read test
  covered 3,602 menu and application switching cases.
- The packaged beta and RC10 matched in 160 input checks and 3,840
  metadata responses using recorded layouts. Two clean builds produced
  identical ELFs. See `docs/TESTING.md` in the download for the full scope.

## Known limitations and useful reports

- **DS4 vibration remains unresolved.** DualSense haptics and adaptive
  trigger effects are unavailable on DS4.
- **Need for Speed Unbound remains unconfirmed.** The beta passed two
  recorded cases of reversed port order. Neither report identified the
  game. Reports from [NFS Unbound](https://github.com/ItsBlurf/PoorDS4/issues/62)
  and [PC5](https://github.com/ItsBlurf/PoorDS4/issues/59) are especially useful.
- Up to four players were tested with modeled controllers. More physical
  co-op, other firmware, guest profiles and live controller swaps need
  testing. The physical reset shortcut and Stellar Blade remapping screen
  also need live checks.
- After standby, check whether PoorDS4 is running and reload it if stopped.

When [reporting an issue](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include the game ID and version, firmware, controller order and last working
PoorDS4 build. Run `PoorDS4-status.elf` while the problem is visible. Remove
account IDs, console addresses and other private details before sharing
the report and relevant log excerpt.

## Credits

Thanks to StonedModder and the Ghostcontrol contributors, the PS5 Payload
SDK team and the kstuff-lite project. This beta adapts work from
[jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50),
[leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60) and
[carnagexix](https://github.com/carnagexix/nba2k27-fix).
[bornaradusin](https://github.com/bornaradusin/PoorDS4) helped inform
the tests and [bobrass](https://github.com/ItsBlurf/PoorDS4/pull/51)
suggested the focus questions in the bug form.

Thanks to ElCauaRey, congresstart, K2-16, yayo1702 and everyone who
reported issues or contributed logs. The included `NOTICE.md` lists
the contributors, reports, earlier work and research sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
