# PoorDS4 v0.3.1-beta.7

**[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.7/PoorDS4.elf)**

One ELF includes the controller bridge and dashboard.

## What's changed

- **Dashboard fixes:** Stop and diagnostic saves work in Firefox and WebKit browsers.
- **Reports that stay clear:** saved captures show their game ID, session and time.
  Changing games or controller labels warns before copying older readings.
- **Recovery fixes:** recognized DS4 reset requests can retry a stopped setup
  with fresh controller discovery. Reset requests are also handled during reader
  recovery. Failed cleanup waits for the affected app to close.

## What was tested

On **11.60 with one wireless DS4**, the dev.9 code prepared for this beta
had advancing connected reads in **ten PS5 games**, native PS4 input in A Way Out,
repeated Risk of Rain 2 launches and a software reader reset in Spider-Man 2.
Dashboard diagnostics passed in Chrome, Firefox and WebKit; Stop was confirmed
by process exit. The beta 7 release build was checked on PC.

Physical reconnect, real multiplayer and 14.x hardware remain unverified locally.
Beta 6 users reported working input in some 14.42 games and PS5SX3 on 14.00;
other setup/recovery failures remain open. **Vibration is unchanged and unavailable.**
[Full test scope](https://github.com/ItsBlurf/PoorDS4/blob/v0.3.1-beta.7/docs/TESTING.md#beta-7-verification).

## How to send logs on GitHub

**Upgrading?** Save and close your game. Stop the old version and wait for the
PoorDS4 stopped notification before sending the new ELF.

1. Connect your DS4, select your profile and send **PoorDS4.elf** once.
   Open a game and try the D-pad, left stick and X.
2. On a phone or PC on the same network, open the address shown in the
   PS5 notification (port **5914**). Add the game, controller order,
   loader/runtime versions and what happened.
3. Choose **Capture 10 seconds** and try the controls. Review and copy
   the comment to your issue, [#66](https://github.com/ItsBlurf/PoorDS4/issues/66)
   or [#67 for 14.10](https://github.com/ItsBlurf/PoorDS4/issues/67).

**Setup stopped?** Choose **Use latest only** and follow the dashboard's advice.
**Page won't open?** Share a cropped photo of the PoorDS4 notification.

## Thanks

Thanks to ReLyf47 for the reconnection and dashboard reports; kamelpro413-eng,
joanescluz, SomeoneWithoutAname, Nessim69 and 311budz for compatibility reports;
and the [PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk).
Credits for the earlier 14.x work include mja00, Fenix46 and ng643;
see [NOTICE](https://github.com/ItsBlurf/PoorDS4/blob/v0.3.1-beta.7/NOTICE.md).

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
