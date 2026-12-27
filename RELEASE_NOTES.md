# PoorDS4 v0.3.1-beta.7

**[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.7/PoorDS4.elf)**

One ELF includes the controller bridge and dashboard.

## What's changed

- **Recovery:** prevents repeated reader restarts from an unconsumed reset file.
  Reset requests can retry stopped setup and are handled during reader recovery.
- **Menus:** guards held controls for the affected player when the overlay
  monitor is unavailable and the system intercepts input.
- **Dashboard:** fixes Stop/diagnostic saves in Firefox and WebKit and explains
  when the affected app must close.
- **Reports:** shows the saved game ID, session and time, with warnings before
  copying readings from a changed test.
- **Diagnostics:** a failed setup now names the exact step that was refused
  (including which allocation call on 14.x), and a read that returns no input
  records why — so reports pinpoint the cause. Input handling is unchanged.

## What was tested

The final candidate had connected reads in **ten PS5 games on 11.60 with one
DS4**, A Way Out's native PS4 path, repeated Risk of Rain 2 launches and an
in-game software reader reset. Browser checks covered Chrome, Firefox and WebKit.
Host tests covered recovery, player isolation and the missing-monitor fallback.

This build adds the diagnostics above; its controller, reader and in-game bridge
code is byte-identical to that candidate. It was re-verified on 11.60 with a
clean boot, error-free DS4 reads, and Risk of Rain 2 and GTA VI bridged with
input flowing through game switches and exit.

GTA VI recorded one isolated read rejection while input continued.
Physical reconnect, real multiplayer and 14.x hardware remain unverified locally.
Community beta 6 reports confirm some 14.42 games and PS5SX3 on 14.00;
other failures remain open. **Vibration remains unavailable.**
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
