# Attribution

PoorDS4 is maintained by [ItsBlurf](https://github.com/ItsBlurf/PoorDS4).
It began as a fork of
[Ghostcontrol](https://github.com/StonedModder/Ghostcontrol-PS5-USB-Controller-Patcher)
by StonedModder. Ghostcontrol supplied the original project base,
controller research, PS5 process-injection groundwork, and the early pad bridge
work from which PoorDS4 was developed. The public repository intentionally
remains a GitHub fork so that this relationship is visible alongside this
notice.

The application compatibility changes and host tests adapt work submitted
to PoorDS4 by [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60)
(high-linked application imports, 58716978) and
[jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50)
(nested game discovery, 7278956b).

## Community contributions and reports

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
A report here does not imply the reporter tested this beta.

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
The current tree is deliberately limited to the wireless DualShock 4 bridge.
Ghostcontrol's USB controller implementations, launchers, research documents,
and compiled binaries are not redistributed here; their authorship remains in
the shared upstream Git history.

PoorDS4 is distributed under GPL-3.0-or-later. See [LICENSE](LICENSE).
