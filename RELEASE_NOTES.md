# PoorDS4 v0.3.1-beta.1

**This beta is for players who get no PoorDS4 startup notification on PS5
firmware 14.x.** If v0.3.0 already works for you, you can stay on it.

## What's new

- The bridge, status helper and stop helper now recognize **14.00, 14.10,
  14.20, 14.22, 14.23, 14.40 and 14.42** at startup.
- All earlier SDK firmware entries are still present. Controller handling,
  game compatibility settings and multiplayer routing are unchanged.

The older SDK could exit before PoorDS4 displayed a notification. That may
explain [#66](https://github.com/ItsBlurf/PoorDS4/issues/66) and
[#67](https://github.com/ItsBlurf/PoorDS4/issues/67). **Gameplay on 14.x
has not been verified.** Your loader and runtime must support your firmware.
Do not update your PS5 just to try this beta.

## Try the beta

Extract `PoorDS4-v0.3.1-beta.1.zip` and keep the three files together.

1. If PoorDS4 is running, save your progress and close the game. Send
   the previous version's `PoorDS4-stop.elf` and confirm shutdown.
2. Connect the DS4 and select your profile. Use a separate profile for
   each additional player.
3. Send `PoorDS4.elf` once through your ELF loader, then launch a game.
   Leave PoorDS4 running when switching games.

## What to check

Look for the startup notification, then try buttons and sticks in a game.
Open Control Center, return to the game and try switching games.
DS4 vibration remains unavailable.

When [reporting a problem](https://github.com/ItsBlurf/PoorDS4/issues/new?template=bug_report.yml),
include the firmware, loader and runtime versions and whether the notification
appeared. Check for a fresh log marked `version=0.3.1-beta.1 build=fw-dfcd88c`.
If PoorDS4 started, run the matching status helper while the problem is visible.
Remove account details and console addresses before sharing logs.

## Contributors

Thanks to Aleksei Kulaev, Gezine, EchoStretch and the
[PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk)
for the firmware updates, and to yungmyrx, poelleke and owen18991085-ops
for the 14.x reports.

## Special thanks

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

The included `NOTICE.md` lists contributors, community reports and sources.

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
