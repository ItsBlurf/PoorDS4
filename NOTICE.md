# Attribution

PoorDS4 would not have been possible without
[Ghostcontrol](https://github.com/StonedModder/Ghostcontrol-PS5-USB-Controller-Patcher)
and its author, StonedModder. Ghostcontrol supplied the original project base,
controller research, PS5 process-injection groundwork, and the early pad bridge
work from which PoorDS4 was developed. The public repository intentionally
remains a GitHub fork so that this relationship is visible alongside this
notice.

The application compatibility changes and host tests adapt work submitted
to PoorDS4 by [leolobato](https://github.com/ItsBlurf/PoorDS4/pull/60)
(high-linked application imports, 58716978) and
[jazscale](https://github.com/ItsBlurf/PoorDS4/pull/50)
(nested game discovery, 7278956b).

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

The current tree is deliberately limited to the wireless DualShock 4 bridge.
Ghostcontrol's USB controller implementations, launchers, research documents,
and compiled binaries are not redistributed here; their authorship remains in
the shared upstream Git history.

PoorDS4 is distributed under GPL-3.0-or-later. See [LICENSE](LICENSE).
