# PoorDS4 v0.3.1-beta.5

**Send just `PoorDS4.elf`.** The built-in dashboard lets you check
controller activity, download reports and stop PoorDS4 from your phone
or PC.

**14.x gameplay remains unverified.** Beta 5 reports the final setup
result when a game fails to start receiving input. The 14.42 permission
issue remains open. Please don’t update just to test.

## How to test

1. Save and close your game. Stop any older version using its own stop
   helper and wait for the TV confirmation.
2. Extract `PoorDS4-v0.3.1-beta.5.zip`. Connect the DS4, choose your
   profile and send `PoorDS4.elf` once.
3. Open a PS5 game and try the D-pad, left stick and X button.

## How to send logs on GitHub

Keep the game open. On a phone or PC on the same network, visit the
address shown on the TV (port **5914**).

Choose **Capture 10 seconds** and try the controls. Add the game,
controller order, loader and runtime versions. Review and copy the comment
to [#66](https://github.com/ItsBlurf/PoorDS4/issues/66) or
[#67 for 14.10](https://github.com/ItsBlurf/PoorDS4/issues/67).
If the page won’t open, share a cropped photo of the TV message instead.

Use a trusted network. Anyone on it can choose **Stop PoorDS4**.

## Testing and credits

The development build showed input in 10 PS5 games on 11.60 with one
wireless DS4. Physical co-op is unverified. DS4 vibration remains unavailable.

Thanks to ReLyf47, SomeoneWithoutAname, Nessim69 and 311budz for the
14.x reports, and to the [PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk).

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
