# PoorDS4

Use a wireless DualShock 4 (DS4) with native PS5 games and homebrew.
PoorDS4 runs on the console and follows you between games. A DualSense
can keep using its own input alongside the DS4.

**v0.3.0-beta.1** keeps PS5 menu navigation out of games and improves
controller switching, player assignments and launcher support. It also
includes an experimental NBA 2K27 workaround for `PPSA35889`.

**Tested on PS5 firmware 11.60** with one wireless DS4 across ten games.
DS4 vibration remains unresolved.

[Downloads](https://github.com/ItsBlurf/PoorDS4/releases) |
[Release notes](RELEASE_NOTES.md) |
[Compatibility](docs/FIRMWARE_SUPPORT.md) |
[Troubleshooting](docs/USAGE.md) |
[Report a bug](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)

## Quick start

You need a PS5 set up for homebrew with a working ELF loader and the
[required runtime support](docs/FIRMWARE_SUPPORT.md). Back up important
saves before testing a prerelease.

1. Download `PoorDS4-v0.3.0-beta.1.zip` and extract it. If PoorDS4 is already
   running, save your progress, close the game and use the previous
   build's stop helper. Verify shutdown before continuing.
2. Connect the DS4 to the PS5 and choose the profile that will play.
   For local multiplayer, assign a separate profile to each player.
3. Send `PoorDS4.elf` to your loader once. Start the game or homebrew app.
   Leave PoorDS4 running when switching games.

**Adding a controller or missing input?** Release all four shoulder buttons,
then hold **L1 + R1 + L2 + R2** together on a recognized DS4. A successful
in-game refresh shows **PoorDS4: DS4 reader reset complete**. The game can
keep the controller connected throughout. Release all four before repeating.

## During play

| Action | What to expect |
| --- | --- |
| Tap PS or go Home | The game receives neutral input while the system menu is active. Release held controls and center the sticks when returning. |
| Change from DualSense to DS4 | Choose the same profile and let the DualSense disconnect. Use the shortcut if needed. |
| Open a game that also checks accessories | PoorDS4 prefers the ordinary gamepad over a disconnected accessory on the same profile. |
| Wake from standby | Check status and reload PoorDS4 if it stopped. |

## Files in the download

| File | When to send it |
| --- | --- |
| `PoorDS4.elf` | Start the controller bridge. This is the only file needed for normal play. |
| `PoorDS4-status.elf` | Save a diagnostic report while the issue is happening. |
| `PoorDS4-stop.elf` | Request shutdown before changing builds. Wait for shutdown to finish. |

Run one bridge at a time. Use the matching helpers from the same build.
[Usage and recovery](docs/USAGE.md) explains how to check shutdown and
which files to share if something goes wrong.

## What we tested

One DS4 delivered input to **all ten games** below. The same beta stayed
running through nine game switches. Each check covered startup and
controller reads. Full playthroughs and every game mode remain untested.

| Games on firmware 11.60 | Observed with the beta |
| --- | --- |
| Risk of Rain 2 | Input resumed after Control Center. An in-game reset kept the controller assigned. |
| Hollow Knight: Silksong | The standard gamepad received input and the accessory port stayed neutral. |
| EA SPORTS FC 26, TEKKEN 8, Split Fiction | The DS4 stayed assigned and the games kept reading input. |
| Elden Ring, PRAGMATA, Resident Evil Requiem | The bridge followed each game switch and delivered input. |
| Marvel's Spider-Man 2, Grand Theft Auto VI | Reads continued in both games. Spider-Man 2 recovered from one missed controller snapshot. |

The reset used PoorDS4's diagnostic request. The shoulder shortcut and
up to four players were tested with simulated controllers. Physical
multiplayer, guest profiles and live DualSense swaps still need testing.

### Compatibility limits

- **NBA 2K27** uses the workaround automatically on `PPSA35889` only.
  Other titles keep the previous behavior. NBA gameplay, Stellar Blade's
  remapping menu and Need for Speed Unbound still need live beta checks.
- PC5, Playden, individual Wine games and collections that change
  executables can behave differently after the launcher closes.
- Expect no DS4 rumble. The DS4 lacks DualSense haptics and adaptive triggers.

See [game IDs and firmware support](docs/FIRMWARE_SUPPORT.md) and
[the test results](docs/TESTING.md) for details.

## Development

- [Build with ps5-payload-sdk v0.43](docs/BUILD.md)
- [Run tests and review coverage](docs/TESTING.md)
- [Architecture and source map](docs/ARCHITECTURE.md)
- [Version history](CHANGELOG.md) and [contribution guide](CONTRIBUTING.md)

## Credits and license

PoorDS4 builds on [StonedModder's Ghostcontrol](https://github.com/StonedModder/Ghostcontrol-PS5-USB-Controller-Patcher),
the [PS5 Payload SDK](https://github.com/ps5-payload-dev/sdk) and
[kstuff-lite](https://github.com/EchoStretch/kstuff-lite).

Thanks to [jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50) and
[leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60) for launcher and
application compatibility, [carnagexix](https://github.com/carnagexix/nba2k27-fix)
for the NBA workaround, [bornaradusin](https://github.com/bornaradusin/PoorDS4)
for the test approach and [bobrass](https://github.com/ItsBlurf/PoorDS4/pull/51)
for improving issue reports. Special thanks to
[ElCauaRey](https://github.com/reyzinhoplayoliver-design) and everyone who
tested games and shared logs.

[Full credits and sources](NOTICE.md) · [GPL-3.0-or-later](LICENSE)

## Donations & Support

Donations help with development, additional controllers and testing equipment.

- **PayPal:** [paypal.me/nblurf](https://paypal.me/nblurf)
- **Bitcoin (BTC):** `1CW8JWSnWc5w7yKhYk7ixAFG487nU5Jrzc`
- **USDT (TRC20):** `TRcrCeonXzgyxjR4LGzo4JdfEHYGGqD3gX`

Bug reports, test logs and contributions are also welcome.

## Disclaimer

PoorDS4 is an independent, open-source project for controller interoperability,
not affiliated with or endorsed by Sony. Product names and trademarks belong to
their respective owners and are used only to identify compatibility.

PoorDS4 does not supply games, Sony firmware or cryptographic keys and does not
endorse piracy or unauthorized access to copyrighted content. Use it responsibly
and in accordance with applicable law.

Provided **as is**, without warranty, to the extent permitted by law. See
[LICENSE](LICENSE), sections 15–17. Crashes or data loss are possible. Back up
important saves. This notice does not alter the GPL license.
