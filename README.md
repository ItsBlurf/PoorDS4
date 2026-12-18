# PoorDS4

Use a wireless DualShock 4 (DS4) with native PS5 games and homebrew.
PoorDS4 runs on the console and follows you between games. A DualSense
can keep using its own input alongside the DS4.

**v0.3.0-beta.1** adds a targeted workaround for NBA 2K27 players whose
sticks work but buttons do nothing. It applies automatically to `PPSA35889`.
Other games keep RC10's controller information. DS4 vibration remains unresolved.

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
   running, stop the previous build and verify it has exited first.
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

## Compatibility and limits

The beta passed automated checks with modeled controllers on PC and PS5.
NBA 2K27 gameplay and the Stellar Blade remapping screen still need
independent checks with this build.

RC10 was checked with one DS4 on firmware 11.60. Ten games received input
during startup and application switches. A player also reported that
Silksong worked with a DS4. See the [game list](docs/FIRMWARE_SUPPORT.md)
for the scope of testing.

- Multi-controller tests cover up to four modeled players. Physical co-op
  with several DS4s, guest profiles and other firmware needs more testing.
- Need for Speed Unbound, individual Wine ports and games that change
  executables after a launcher still need direct gameplay checks.
- Expect no DS4 rumble. The DS4 lacks DualSense haptics and adaptive triggers.

## Development

- [Build with ps5-payload-sdk v0.43](docs/BUILD.md)
- [Run tests and review coverage](docs/TESTING.md)
- [Architecture and source map](docs/ARCHITECTURE.md)
- [Version history](CHANGELOG.md) and [contribution guide](CONTRIBUTING.md)

## Credits and license

PoorDS4 builds on [Ghostcontrol](https://github.com/StonedModder/Ghostcontrol-PS5-USB-Controller-Patcher),
the [PS5 Payload SDK](https://github.com/ps5-payload-dev/sdk) and
[kstuff-lite](https://github.com/EchoStretch/kstuff-lite). Special thanks
to [carnagexix](https://github.com/carnagexix/nba2k27-fix) for the NBA
workaround and [ElCauaRey](https://github.com/reyzinhoplayoliver-design) for extensive
game testing and bug reports. See [NOTICE](NOTICE.md) for contributor
credits. Licensed under [GPL-3.0-or-later](LICENSE).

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
