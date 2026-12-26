# PoorDS4

Play native PS5 games and homebrew with a wireless DualShock 4 (DS4).
Start PoorDS4 once on your PS5. It follows you between games and keeps
each player's input separate, including when a DualSense is connected.

**Testing the new development build?** Send just `PoorDS4.elf`.
Open the address on the TV from your phone or PC to check controllers,
download a report or stop PoorDS4. [Using the panel](docs/USAGE.md#poords4-web).

**[v0.3.1-beta.4](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.1-beta.4) is a prerelease for firmware 14.x.** PoorDS4
now checks again sooner if it temporarily cannot identify one game
during launch. It also responds to focus changes while waiting.
Gameplay on 14.x remains unconfirmed. [Report a test](docs/USAGE.md#diagnostics)
with the game open.

Beta 4 includes beta 2’s [shareable report](docs/USAGE.md#diagnostics)
and keeps beta 1’s startup support for
**14.00, 14.10, 14.20, 14.22, 14.23, 14.40 and 14.42**.

We tested the corrected beta 4 on **11.60** with one wireless DS4 and
ten PS5 games. In [ReLyf47’s 14.42 test](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8095926162),
beta 4 detected the DS4 and identified FC 27. Setup reported a memory
permission failure before any game input was delivered. If [v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0)
works for you, you can stay on it.

[Downloads](https://github.com/ItsBlurf/PoorDS4/releases) |
[Release notes](RELEASE_NOTES.md) |
[Compatibility](docs/FIRMWARE_SUPPORT.md) |
[Troubleshooting](docs/USAGE.md) |
[Report a bug](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)

## Quick start

You need a PS5 set up for homebrew with a working ELF loader and the
[required runtime support](docs/FIRMWARE_SUPPORT.md). Back up important
saves before switching versions.

1. Extract the matching ZIP from [Releases](https://github.com/ItsBlurf/PoorDS4/releases) or [build from source](docs/BUILD.md).
   If PoorDS4 is already running, save your progress, close the game and
   stop the previous version. Wait for the TV to confirm shutdown.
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

## Live status and reports

The dev.8 test build includes **play, diagnostics and stop in one ELF**.
The panel starts automatically. On a phone or PC on the same network,
open the PS5 address shown on the TV using port **5914**. No code or
extra download is needed. The controller also works without a network.

- **Capture 10 seconds** records two readings while you try the controls.
  Review the comment and copy it to GitHub. Nothing posts automatically.
- **Download report** saves the current reading on your phone or PC.
- **Stop PoorDS4** ends the bridge for all players and closes the panel.
  Save and close the game first. Wait for confirmation on the TV.

Anyone on your local subnet can use these controls. Use a trusted network.
See the [panel guide](docs/USAGE.md#poords4-web) for details.

## Share a test result

**Published beta 4 and older builds** still use their matching
`PoorDS4-status.elf` and `PoorDS4-stop.elf` helpers. To report a problem,
run the status helper while the game is open, then copy
`/data/poords4/PoorDS4-report.txt` before switching games.

**Development build only** — if a 14.x setup fails and the TV shows a
report, send a cropped photo of that message and the game name. You can
also share `/data/poords4/PoorDS4-failure.txt` if the message names it.
The development build also saves a [short log summary](docs/USAGE.md#if-the-automatic-report-is-missing)
when retries end.

Open [PoorDS4-report.html](PoorDS4-report.html) locally in a browser.
Choose a shareable text report or type the TV message. Add the game and
controllers, review the preview and select **Copy comment**. Paste it into
the relevant [issue](https://github.com/ItsBlurf/PoorDS4/issues).
The page works offline with reports from beta 2 onward.

## Tested on PS5 with beta 4

On firmware 11.60, all **10 games** below received DS4 input across
**13 launches**. We compared 30 short in-game reports with the detailed
readings and verified cleanup on all 12 completed PS5 sessions.

- **Risk of Rain 2** connected on all three launches. It needed one
  automatic retry when returning from A Way Out (PS4).
- **Hollow Knight: Silksong** and **Risk of Rain 2** kept receiving input
  while a separate accessory port stayed disconnected. The report now
  counts calls to other handles separately.
- **Marvel’s Spider-Man 2** kept the same game connection when we reset
  the DS4 reader through the diagnostic request.
- **Grand Theft Auto VI** received input in both the initial and
  extended checks. **A Way Out** stayed in native PS4 mode.

EA SPORTS FC 26, TEKKEN 8, Split Fiction, Elden Ring, PRAGMATA and
Resident Evil Requiem also received input after switching games.

See [tested editions and game versions](docs/FIRMWARE_SUPPORT.md#tested-games)
and [all beta results](docs/TESTING.md#firmware-beta-results).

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
