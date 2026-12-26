# PoorDS4

Play native PS5 games and homebrew with a wireless DualShock 4 (DS4).
Start PoorDS4 once on your PS5. It follows you between games and keeps
each player's input separate, including when a DualSense is connected.

**[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.6/PoorDS4.elf)** · v0.3.1-beta.6 (prerelease)

That’s the only file you need. The built-in dashboard lets you check
controller activity, download reports and stop PoorDS4 from your phone or PC.

**Firmware 14.x** should now reach game setup: beta 6 fixes the memory
permission failure that blocked it, the same fix a
[14.42 report](https://github.com/ItsBlurf/PoorDS4/issues/71#issuecomment-8099517834)
found. Earlier firmware is unchanged. In-game input on 14.x still needs a
tester to confirm. If [v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0)
works for you, you can stay on the stable release.

[All releases](https://github.com/ItsBlurf/PoorDS4/releases) |
[Release notes](RELEASE_NOTES.md) |
[Compatibility](docs/FIRMWARE_SUPPORT.md) |
[Troubleshooting](docs/USAGE.md) |
[Report a bug](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)

## Quick start

You need a PS5 set up for homebrew with a working ELF loader and the
[required runtime support](docs/FIRMWARE_SUPPORT.md). Back up important
saves before switching versions.

1. [Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.6/PoorDS4.elf).
2. Connect your DS4 and choose your PS5 profile. Use a separate profile for each player.
3. Send `PoorDS4.elf` to your ELF loader once. Open a game and play.

**Upgrading?** Save and close your game, then stop the old version before
sending the new one. For beta 4, use its original stop helper and wait
for a notification confirming that PoorDS4 has stopped.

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

## Live status and reports

On a phone or PC on the same network, open the address shown in the PS5 notification.
If you missed the notification, use the PS5's IPv4 address with port
**5914**. The dashboard opens directly and refreshes every five seconds.
Anyone on your local subnet can use it, including the stop button.

- **Capture 10 seconds** takes two readings while you try the controls.
  Review the comment and copy it to GitHub. Nothing posts automatically.
- **Download report** saves a single reading to your phone or PC.
- **Stop PoorDS4** ends the bridge for all players and closes the dashboard.
  Save and close the game first. Wait for the PS5 notification.

See [PoorDS4 Web](docs/USAGE.md#poords4-web) for more options.

## Share a test result

Leave the game open and [follow the reporting steps](RELEASE_NOTES.md#how-to-send-logs-on-github).
If setup fails on 14.x, you can also share a cropped photo of the
notification or the `PoorDS4-failure.txt` it names.

The optional [offline report page](PoorDS4-report.html) accepts up to four
saved reports. It works with shareable files from beta 2 onward. Older
builds that shipped with a status helper still need their matching helper.

## Console checks

We tested the integrated development build on **11.60 with one wireless DS4**.
All 15 launches across 10 PS5 games showed controller reads, including four
launches of Risk of Rain 2. A Way Out used native PS4 input twice. We also
checked report downloads, diagnostic saves and a dashboard stop followed
by a fresh launch. See [test scope and results](docs/TESTING.md#beta-5-verification).

## Known limits

- **DS4 vibration remains unavailable.**
- The beta keeps v0.3.0's controller routing. Isolated tests covered
  21,120 join configurations with up to four modeled players. Physical
  co-op and live DualSense swaps still need testing on this build.
- **NBA 2K27** includes an experimental fix for unresponsive buttons on
  `PPSA35889` only. NBA gameplay, Stellar Blade's
  remapping menu and Need for Speed Unbound still need live checks.
- PC5, Playden, individual Wine games and collections that change
  executables can behave differently after the launcher closes.

If nothing happens at startup, check the [diagnostic guide](docs/USAGE.md#diagnostics)
before sending the bridge again.

## Development

- [Build with the pinned PS5 payload SDK](docs/BUILD.md)
- [Run tests and review coverage](docs/TESTING.md)
- [Architecture and source map](docs/ARCHITECTURE.md)
- [Version history](CHANGELOG.md) and [contribution guide](CONTRIBUTING.md)

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

## Project and license

PoorDS4 is developed by [ItsBlurf](https://github.com/ItsBlurf/PoorDS4).
See [contributors and project origins](NOTICE.md) and the
[GPL-3.0-or-later license](LICENSE).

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
