# PoorDS4 v0.3.1-beta.6

**[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.6/PoorDS4.elf)**

This one file includes the controller bridge and dashboard.

1. Connect your DS4 and choose your PS5 profile.
2. Send `PoorDS4.elf` to your ELF loader once.
3. Open a game and try the D-pad, left stick and X button.

**Upgrading?** Save and close your game and stop the old version first.

**14.x: please test.** Beta 6 fixes the memory-permission failure that
stopped game setup on 14.x (`error=code_mprotect_rx`), using the approach a
[14.42 report](https://github.com/ItsBlurf/PoorDS4/issues/71#issuecomment-8099517834)
found. Earlier firmware is unchanged. In-game input on 14.x is not yet
confirmed, so if you are on 14.x please try a game and send the reports below.

## How to send logs on GitHub

Keep the game open. On a phone or PC on the same network, visit the
address shown in the PS5 notification (port **5914**).

Choose **Capture 10 seconds** and try the controls. Add the game,
controller order, loader and runtime versions. Review and copy the comment
to [#66](https://github.com/ItsBlurf/PoorDS4/issues/66) or
[#67 for 14.10](https://github.com/ItsBlurf/PoorDS4/issues/67).

If the page won’t open, share a cropped photo of the PS5 notification instead.

## Testing and credits

The development build showed input in 10 PS5 games on 11.60 with one
wireless DS4. Physical co-op is unverified. DS4 vibration remains unavailable.

Thanks to ReLyf47, SomeoneWithoutAname, Nessim69 and 311budz for the
14.x reports, and to the [PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk).
The 14.x memory-permission fix follows the `max_protection` approach from
mja00's kstuff-ng work, extended by Fenix46, which 311budz confirmed for
PoorDS4; see [NOTICE](NOTICE.md).

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
