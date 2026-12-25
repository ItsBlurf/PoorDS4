# Attribution

[ItsBlurf](https://github.com/ItsBlurf/PoorDS4) develops PoorDS4 as a
wireless DualShock 4 bridge for PS5 games and homebrew. PoorDS4 handles
player assignments, menu input, controller recovery and game switching.

The project originated as a fork of StonedModder's
[Ghostcontrol](https://github.com/StonedModder/Ghostcontrol-PS5-USB-Controller-Patcher),
which provided the original controller research and early bridge code.

## Contributions to PoorDS4

The application compatibility changes and host tests adapt work submitted
to PoorDS4 by [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60)
(high-linked application imports, 58716978) and
[jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50)
(nested game discovery, 7278956b).

### Community contributions and reports

- [carnagexix](https://github.com/carnagexix/nba2k27-fix/commit/9494acd873000352de2761ddf657e966c7fa2b4a)
  identified and tested the NBA 2K27 connection-type workaround.
  PoorDS4 adapts it for one title ID with a bounded native value check.
  [bornaradusin](https://github.com/bornaradusin/PoorDS4/tree/199126a98b158093b8aad8eaf0951ea850df41a7)
  credited that source and demonstrated testing both information calls.
  Our tests use PoorDS4's existing multiplayer fixture.
- [bobrass, PR #51](https://github.com/ItsBlurf/PoorDS4/pull/51)
  suggested collecting app focus, timestamps and return behavior in
  bug reports. [leolobato's Playden notes](https://github.com/leolobato/PoorDS4/releases/tag/v0.2.0-link-base.1)
  informed the runtime and launch-order questions.
- [congresstart, #52](https://github.com/ItsBlurf/PoorDS4/issues/52)
  supplied the title ID and NBA controller reports.
  [ElCauaRey, #14](https://github.com/ItsBlurf/PoorDS4/issues/14)
  documented Stellar Blade remapping and tested earlier builds.
- [K2-16, #8](https://github.com/ItsBlurf/PoorDS4/issues/8) and
  [#26](https://github.com/ItsBlurf/PoorDS4/issues/26) contributed
  multiplayer reports and the layout used by the routing fixture.
  [yayo1702, #12](https://github.com/ItsBlurf/PoorDS4/issues/12)
  opened the firmware thread used for port-order comparisons.
- Related approaches reviewed include imports by
  [freekvlier, #37](https://github.com/ItsBlurf/PoorDS4/pull/37)
  and controller isolation and player ownership by
  [rpromas, #41](https://github.com/ItsBlurf/PoorDS4/pull/41)
  and [#42](https://github.com/ItsBlurf/PoorDS4/pull/42).
  PoorDS4 retains its own routing and import implementations.

### Compatibility reports

These reports informed the test cases and open compatibility questions.
A report here does not imply the reporter tested this release.

- [sammy00007, #62](https://github.com/ItsBlurf/PoorDS4/issues/62)
  and [yayo1702, #12](https://github.com/ItsBlurf/PoorDS4/issues/12#issuecomment-5775029011)
  for Need for Speed Unbound reports and controller diagnostics.
- [nicolasmardonest-ops, #59](https://github.com/ItsBlurf/PoorDS4/issues/59)
  for PC5 and [K2-16, #54](https://github.com/ItsBlurf/PoorDS4/issues/54)
  for emulator compatibility.
- [JeoGit, #47](https://github.com/ItsBlurf/PoorDS4/issues/47),
  [ck95mh5bky-svg, #58](https://github.com/ItsBlurf/PoorDS4/issues/58)
  and [ThePhantom410, #24](https://github.com/ItsBlurf/PoorDS4/issues/24)
  for launcher and game-mode transitions.
- [HaidarShariefa, #39](https://github.com/ItsBlurf/PoorDS4/issues/39),
  [AkremKaroui, #28](https://github.com/ItsBlurf/PoorDS4/issues/28)
  and [FCGre, #10](https://github.com/ItsBlurf/PoorDS4/issues/10)
  for trigger and multiplayer reports.

## Dependencies and research

PoorDS4 also depends on and gratefully acknowledges:

- [ps5-payload-sdk](https://github.com/ps5-payload-dev/sdk), maintained by John
  Törnblom and its contributors, for the PS5 payload toolchain, headers, loader
  ABI, kernel helpers, and mdbg interfaces;
- [kstuff-lite](https://github.com/EchoStretch/kstuff-lite), maintained by
  EchoStretch and based on the original kstuff research, for the remote-syscall
  ABI used to allocate the game-owned bridge mapping.

The first-failure report and runtime diagnostic-logging options were inspired by
the community work of [RustedByte93](https://github.com/RustedByte93/PoorDS4-Homebrew)
and [Paliddo86](https://github.com/Paliddo86/PoorDS4), respectively.

The input focus work used [ShadowMountPlus](https://github.com/drakmor/ShadowMountPlus)
by drakmor as a reference for the ShellCore app ID and overlay event flags,
and [SharpProspero](https://github.com/SvenGDK/SharpProspero) by SvenGDK for
the intercepted pad flag. The supervisor filter and tests were written for PoorDS4.

The [OpenOrbis contributors](https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain)
provided the public pad declarations used to check standard and accessory
port meanings. See [the comparison](docs/TESTING.md#standard-pad-preference).

Ghostcontrol's history also credits ItsDeidara, da-chemizt, Fsociety,
Adailton Silva and sonik-br for earlier controller work.
Ghostcontrol's USB implementations and binaries are outside this release.

The experimental Bluetooth rumble writer (`payload/ds4_bt_writer.h`) is adapted
from [Raid-evel's ds4-rumble-0.3.0 branch](https://github.com/Raid-evel/PoorDS4/tree/ds4-rumble-0.3.0)
(1034ddf, GPL-3.0-or-later), including its console findings. That work credits
AnyPad PS5 by elmonomalvad0 (GPL-3.0-or-later) for the way to the console's
Bluetooth chip, without including its source, and the PS Developer Wiki
("DS4-BT") for the output report. That pending transfers must not be cancelled
was learned from BossQuickDock by ramalhoboss (GPL-3.0), and the Marvell/NXP
chip's descriptor from an AnyPad fork by brunocdasilva79-dev. The longer input
reports, and the byte that keeps the microphone on, are described in
[hbashton's DS4Windows fork](https://github.com/hbashton/DS4Windows),
[PadForge](https://github.com/hifihedgehog/PadForge) by hifihedgehog and
[ds4mac](https://github.com/khallmark/ds4mac) by khallmark. The report with every
setting follows the PS4 traffic that
[SensePost](https://sensepost.com/blog/2020/dual-pod-shock-emotional-abuse-of-a-dualshock/)
published, and that the pad's channel numbers differ was seen in a
[linux-bluetooth trace](https://www.spinics.net/lists/linux-bluetooth/msg42771.html).
No code of any of these is included, but the check models that descriptor.

That GTA VI plays its haptics only when `sceAudioOut2PortGetState` reports a
controller on the haptic port is known from the notes of
[FruityMusic](https://github.com/hadobedo/FruityMusic) by hadobedo
(GPL-3.0-or-later). No code of it is included.

The experimental haptics (`payload/haptic_tap_game.h`, `payload/ds4_haptics.h`
and their part of `payload/wireless_ds4.c`) are adapted from the same branch
(696b2ea and 1034ddf, GPL-3.0-or-later): the hook on
`sceAudioOut2PortSetAttributes` with its gateway and the handling of an optional
import, the integer sample conversion, the split into lows for the large motor
and highs for the small one, the threshold of 9 %, and the rule for effects on
one side. That work credits
[KytyPS5 pull request 1397](https://github.com/KytyPS5/KytyPS5/pull/1397) by
HamsterCL for the idea of splitting the audio into two bands.

PoorDS4 is distributed under GPL-3.0-or-later. See [LICENSE](LICENSE).
