# PoorDS4

Play native PS5 games and homebrew with a wireless DualShock 4 (DS4).
Start PoorDS4 once. It follows you between games and keeps each player's
input separate, including when a DualSense is connected.

**[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.7/PoorDS4.elf)** · v0.3.1-beta.7 (prerelease)

One file starts the controller bridge and dashboard. Check activity,
capture a report or stop PoorDS4 from your phone or PC.
[Stay on v0.3.0](https://github.com/ItsBlurf/PoorDS4/releases/tag/v0.3.0)
if the stable release works for you.

## New in this beta

- **Dashboard actions:** fixes Stop and diagnostic saves in Firefox and WebKit browsers.
- **Clearer reports:** shows the saved game ID, session and time, and warns
  when games, controllers or labels change after capture.
- **Recovery:** a recognized DS4 can request a fresh setup attempt after
  setup stops. Reset requests also work while waiting for reader recovery.
  Failed cleanup keeps the existing wait for the affected app to close.
  An unconsumed reset file no longer causes repeated reader restarts.
- **Menu fallback:** when the overlay monitor is unavailable, system-intercepted
  reports guard that player's held controls until release.

**14.x status:** successful beta 6 reports cover some 14.42 games and
PS5SX3 on 14.00. Setup and reconnection failures remain under investigation.
See [firmware evidence and limits](docs/FIRMWARE_SUPPORT.md#v031-beta7).

[Release notes](RELEASE_NOTES.md) |
[Compatibility](docs/FIRMWARE_SUPPORT.md) |
[Troubleshooting](docs/USAGE.md) |
[Report a bug](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml)

## Quick start

Use your existing working PS5 homebrew setup and ELF loader.

1. Download **PoorDS4.elf** above.
2. Connect your DS4 and choose your PS5 profile. Give each player a separate profile.
3. Send the ELF once, then open a game.

**Upgrading?** Save and close your game, then stop the old version before
sending the new one. Wait for the PoorDS4 stopped notification.
Older builds without the dashboard use their matching stop helper.

**Missing input?** If the DS4 works in the PS5 menu, release all four shoulder
buttons, then hold **L1 + R1 + L2 + R2** together. A successful in-place
refresh shows **PoorDS4: DS4 reader reset complete**; the game can keep its
controller connected. If the dashboard asks you to close the affected app,
save a report and your progress, then close it.

## During play

| Action | What to expect |
| --- | --- |
| Tap PS or go Home | Use PS5 menus without controlling your game. Release held controls and center the sticks when returning. |
| Change from DualSense to DS4 | Choose the same profile and let the DualSense disconnect. Use the shortcut if needed. |
| A game also checks accessories | The ordinary gamepad can receive input while a special accessory stays disconnected. |
| Wake from standby | Check status and reload PoorDS4 if it stopped. |

## Test and send a report

1. Keep the game open and try the D-pad, a stick and X.
2. On your phone or PC on the same network, open the address shown in
   the PS5 notification (port **5914**). Add the game, controller order,
   loader/runtime versions and what happened.
3. Choose **Capture 10 seconds** and try the controls. Review and copy
   the comment into your GitHub issue.

**Setup stopped?** Choose **Use latest only** and follow the dashboard's
recovery advice. **Page won't open?** Send a cropped photo of the PoorDS4 notification.

The page also has **Download report**, **Save diagnostics** and **Stop PoorDS4**.
Nothing posts automatically. See [the reporting guide](RELEASE_NOTES.md#how-to-send-logs-on-github)
or [advanced troubleshooting](docs/USAGE.md#diagnostics).

## What was checked

The final beta 7 candidate had advancing connected reads in **ten PS5
games on 11.60 with one DS4**. Checks also covered A Way Out's native PS4
path, repeated Risk of Rain 2 launches, attaching to an already-open game
and a software reader reset in Spider-Man 2.

Chrome, Firefox and WebKit saved diagnostics on the PS5; Stop was followed by
confirmed process exit. Host tests covered controller routing, recovery and reporting, including four-player
interception fallback cases. GTA VI recorded one isolated read rejection
while reads continued; see the detailed results.
See [test scope and results](docs/TESTING.md#beta-7-verification).

## Known limits

- **DS4 vibration remains unavailable.**
- Physical Bluetooth reconnect, late pairing, real multiplayer, live DualSense
  swaps and 14.x hardware were not part of the local console checks.
- Multiplayer checks used modeled players. Controller routing is unchanged.
- **NBA 2K27** has a title-specific workaround for `PPSA35889`.
  NBA gameplay, Stellar Blade's remapping menu and Need for Speed Unbound
  still need live checks.
- PC5, Playden, individual Wine games and collections that change
  executables can behave differently after the launcher closes.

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
