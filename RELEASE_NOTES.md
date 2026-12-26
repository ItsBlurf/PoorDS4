# PoorDS4 v0.3.1-beta.4

On **PS5 firmware 14.x**, PoorDS4 now retries sooner if it can’t tell
which game is open. We still need players on 14.x to confirm it works.
Please don’t update your console just to test this beta.

## How to test

1. Extract `PoorDS4-v0.3.1-beta.4.zip`. If PoorDS4 is running, save your
   progress, close the game and run the old version’s `PoorDS4-stop.elf`.
   Wait for PoorDS4 to stop.
2. Connect your wireless DS4, select your profile and run `PoorDS4.elf`
   **once** through your ELF loader.
3. Open a PS5 game. In the main menu, try the D-pad, left stick and X button.

**If it works**, tell us in [#66](https://github.com/ItsBlurf/PoorDS4/issues/66)
which game and firmware you tested.

## How to send logs on GitHub

If the game ignores your DS4, **leave the game open**.

1. Run `PoorDS4-status.elf` from the beta 4 ZIP.
2. After the save notification, use FTP or a web file manager to copy
   `/data/poords4/PoorDS4-report.txt` to your PC as `report-1.txt`.
3. Wait 10 seconds and try the controls again. Run `PoorDS4-status.elf`
   again and copy the new report to your PC as `report-2.txt`.
4. Drag both files into a comment on [#66](https://github.com/ItsBlurf/PoorDS4/issues/66)
   or [#67 for firmware 14.10](https://github.com/ItsBlurf/PoorDS4/issues/67).
   Include the game, PS5 firmware, loader and kstuff versions.

**No report?** Tell us what appeared on screen and what your loader said.

## Test results

One DS4 worked across 13 launches of 10 PS5 games on 11.60.
Live co-op remains unverified. DS4 vibration is unavailable.
Full results are in `docs/TESTING.md` inside the ZIP.

## Contributors

Thanks to Aleksei Kulaev, Gezine, EchoStretch and the
[PS5 payload SDK contributors](https://github.com/ps5-payload-dev/sdk)
for the firmware updates, and to yungmyrx, poelleke, owen18991085-ops and ReLyf47
for the 14.x reports.

A huge shoutout to [reyzinhoplayoliver-design](https://github.com/reyzinhoplayoliver-design)
/ `ElCauaRey` on Discord for helping with a lot of testing and finding bugs!

[Support development](https://github.com/ItsBlurf/PoorDS4#donations--support)
