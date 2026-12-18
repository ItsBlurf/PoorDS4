# Firmware and compatibility

PoorDS4 requires a jailbroken PS5 environment with the SDK services and remote
syscall support used by the bridge. Firmware recognition and successful game
input are separate checks.

## Layout profiles

The current source contains exact profile candidates for:

| Firmware | Profile identifier |
| --- | --- |
| 6.02 | `0x06020004` |
| 8.60 | `0x08600004` |
| 10.01 | `0x10010000` |
| 11.60 | `0x11600005` |
| 12.40 | `0x12400009` |

An exact profile is accepted only when its runtime fingerprints and ABI checks
match. Structural discovery can recognize other compatible layouts, but a
firmware number alone does not establish support. Unknown or inconsistent
layouts are reported rather than assumed compatible.

## v0.3.0-beta.1

The NBA 2K27 workaround is limited to `PPSA35889`, the edition identified
in [issue #52](https://github.com/ItsBlurf/PoorDS4/issues/52). The
[original fork](https://github.com/carnagexix/nba2k27-fix/blob/c124508a3b6e1e61058a3c0186583da56dd467e6/README.md)
reports working digital controls on 11.60. This beta has isolated PS5 test
coverage. Neither NBA 2K27 nor Stellar Blade gameplay has been verified
with this build. The live game results below belong to RC10.

## RC10 on firmware 11.60

One physical DS4 delivered input to all ten games below. The same RC10
process followed nine game switches. The checks compared two reports per
game to confirm the game ID, controller assignment and increasing reads.
They covered startup and input delivery. Gameplay coverage varies.

| Games | Observation |
| --- | --- |
| FC 26, TEKKEN 8, Split Fiction | The DS4 remained assigned and read counts increased. |
| Risk of Rain 2 | The gamepad received DS4 data. The accessory stayed neutral. Reader recovery kept the same handle. |
| Hollow Knight: Silksong | The standard port received DS4 data. A player also reported working DS4 gameplay. |
| Elden Ring | A controller opened after attachment and acquired its DS4 input. |
| PRAGMATA, Resident Evil Requiem | The active controller received input with no mismatched calls in the paired checks. |
| Marvel's Spider-Man 2, GTA VI | The active controller received input across the final game switches. |

### Still needs testing

- Physical co-op with multiple DS4s or guest profiles, different orders
  of connection and live DualSense-to-DS4 swaps on RC10. Automated checks
  use up to four modeled controllers.
- Need for Speed Unbound. Two earlier captures showed the accessory
  opening before the standard pad. RC10 passed both replays, but the
  original records did not identify the game.
- PC5, Playden, individual Wine titles and games that replace their
  launcher with a different executable. The layout tests cover specific
  cases. Check actual input after the transition.
- Other firmware and controller combinations. DS4 rumble remains unresolved.
  DualSense haptics and adaptive trigger effects require different hardware.

## Earlier builds

On 11.60, players confirmed Eden input and Isaac Repentance gameplay with
a DS4 alone or alongside a DualSense. A later Isaac report exposed a
longer handle lookup loop. The corrected lookup passed captured-code
tests and delivered connected input in a live session. The affected
tester's exact setup still needs a gameplay retest. A saved co-op run
can also require the original players to reconnect.

For a useful report, include the firmware, build, game ID and version,
controller order and fresh diagnostics. See [usage](USAGE.md) and
[testing](TESTING.md).
