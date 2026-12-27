# Testing

## Host regression suite

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The suite compiles production functions with modeled Sony APIs and memory
transfers. It covers the following behavior.

- State and queued reads, sample bounds, native passthrough and disconnected sources.
- Bounded first-failure capture, partial I/O errors and optional diagnostic logging.
- Empty-read continuity without duplicate events.
- Control Center and full app switches, including overlapping states, stale
  input, failed polls, intercepted samples and held controls on return.
- Connection metadata and source generations.
- Import/NID matching, ordinary relocations and SDK symbol extents.
- Controller attribution, high client indexes and source-user ordering.
- Anchored table discovery before clients open, first information queries,
  recreated handles, duplicate-user clients and native index reuse.
- Four independent production reader feeds through queued and state acquisition,
  and distinct per-player packets through all five game input callbacks.
- Source rediscovery, handle ownership, snapshot interleavings and image recovery.
- Delayed metadata after a successful open, bounded probe lifetime, pending-probe
  shutdown and close-failure handling, plus bounded V1/V2 discovery status reads.
- Trigger request/query guards and concurrent per-player cache publication.
- Active DS4 vibration routing, menu suppression and old requests during recovery.
- Incomplete joins, player reassignment, secondary withdrawal and lost writes.
- Reset rearming, stale supervisor identities and malformed development settings.
- Partial setup failures, ownership changes and interrupted report replacement.
- Linux and WSL exercise the embedded dashboard, port recovery, local
  diagnostic saves, stop requests and slow browser connections.
- Snapshot handoff tests cover delayed replies, game and reader changes,
  all four source slots, shutdown and recovery after a failed request.

`tests/checks/` contains the compiled controls. `tests/fixtures/client-layout.json`
is a small, readable table derived from a reported layout: its users are sample
identifiers, padding is cleared, and its source provenance is retained.

The optional `check_trigger_effect_readback.py` accepts `--reference` pointing
to a separately obtained KytyPS5 `controller.cpp` for a differential comparison.
The default suite requires no downloaded game files, private logs or console.

## Beta 7 verification

### Scope and builds

The final beta 7 candidate (`345ada1b…`) ran on **11.60 with one DS4**.
Its game and reader callback bytes match published v0.3.0 and betas 5/6.
That comparison detects changes; it does not establish correctness or treat
0.3.0 as a stability oracle. Shared code was checked against independent
behavior contracts, which exposed the missing-observer interception gap.

The shipped build (`641d805a…`) adds supervisor-side diagnostics on top of that
candidate; its game and reader callback bytes are byte-identical to it (verified
with `check_copied_code`), so the observations below carry over. The shipped
build was re-verified on 11.60: a clean boot with error-free DS4 reads, and Risk
of Rain 2 and GTA VI bridged with input flowing through game switches and a
clean game exit. A Way Out could not be launched for the passthrough re-check on
this run (not installed); that path is unchanged from the candidate above.

The following console observations establish connected input reads and
lifecycle behavior. Physical button response and full gameplay require
player confirmation.

### Final-candidate console observations

Ten PS5 titles had advancing connected DS4 samples across 12 PS5 sessions.
Slots two through four remained inactive. Each number below is an increase
within one paired capture; intervals vary and these are not benchmarks.

| Title | Title ID | Added connected samples |
| --- | --- | --- |
| Risk of Rain 2 | `PPSA06516` | 208, 206 |
| EA SPORTS FC 26 | `PPSA27360` | 1441 |
| Hollow Knight: Silksong | `PPSA12544` | 599 |
| TEKKEN 8 | `PPSA10595` | 336 |
| Split Fiction | `PPSA08560` | 347 |
| Elden Ring | `PPSA04609` | 346 |
| PRAGMATA | `PPSA02530` | 1044 |
| Resident Evil Requiem | `PPSA31246` | 1039 |
| Marvel's Spider-Man 2 | `PPSA08338` | 690, 687, 693 |
| Grand Theft Auto VI | `PPSA38500` | 323, 173 |
| A Way Out | `CUSA08004` | native PS4 |

- **Game changes:** completed the listed sequence and attached to an already
  running Spider-Man 2. Cold/warm Risk of Rain 2 launches reached active sessions.
- **Accessory ports:** Risk of Rain 2 and Silksong retained their extra
  disconnected accessory while the ordinary gamepad received fresh input.
- **A Way Out:** followed native PS4 passthrough without a PS5 bridge session.
- **Software reset:** in Spider-Man 2 a normal reset-file request created a
  fresh reader. Game, bridge and session stayed unchanged; connected reads
  continued and the marker was consumed.
- **Health:** all 137 captured periodic records had equal accepted
  input/output counts and zero stale frames, write failures, bridge-health
  failures or expired leases.
- **One rejected read:** GTA VI's read-rejection counter increased to one by
  23,400 accepted updates and remained at one through 51,000. The game stayed
  connected with advancing reads. Existing logs cannot distinguish a rejected
  concurrent snapshot from a transfer or native-read error for that event.
  Its effect on a very short button press is unverified.

The reader deliberately rejects inconsistent or failed snapshots after bounded
attempts. Independent copy-interleaving and single-miss tests verify that rejection
and recovery behavior. No validation was weakened or retry budget widened to
hide the observed event.

Earlier beta 7 revision `8b74fefe…` also passed idle/in-game normal software
resets, real ten-second Silksong capture, attaching to open Silksong and
three-browser diagnostics. Firefox Stop was followed by confirmed process exit
and reader shutdown. The final revision retains that HTTP and shutdown code.

### Fresh host checks

- **53 controller/supervisor/reporting tests passed on Linux.** Windows passed
  51 with two POSIX socket tests skipped.
- Reset-file failure cases reject unconsumed triggers in active/waiting paths,
  then accept a legitimate request after the error clears. The old paths fail
  the behavioral regression. All five exit-wait states are covered.
- The unavailable-observer regression covers **40 cases / 1,400 checks** across
  four player slots, held buttons/sticks/triggers/touch, independent new controls
  and release/repress. Monitor-present behavior stays unchanged. Always-on and
  always-off fallback mutations both fail. Strict Windows/Linux and Linux
  address/undefined/bounds sanitizer checks pass.
- Actual SDK callback models passed two million reads, 10,560 join orders,
  9,216 reorders, 354,240 generation checks, 69,120 drop/rejoin cycles and
  245,760 mixed-player checks. Sony APIs/controller events were modeled.
- Chrome 150, Firefox 156 and WebKit 26.6 passed all five recovery-wait screens,
  capture identity changes, offline drafts, clipboard fallback, slow/failed
  actions, keyboard, phone/desktop layout and accessibility checks.
- All 13 saved beta 6 community reports retained their actual title IDs and
  success/failure states in the dashboard. This is reporting compatibility.
- Two clean pinned-SDK builds produced identical final ELFs. ELF/copied-code
  audits passed; the private focus struct and slot offset remain 192/32 bytes.

### Still needs hardware evidence

Physical Bluetooth reconnect and late pairing, the shoulder-button gesture,
real multiplayer, live DualSense swaps, missing-overlay-monitor behavior,
standby recovery and 14.x hardware were not exercised locally. Need for Speed
Unbound, NBA 2K27 and Stellar Blade were unavailable. Vibration is unresolved.

Admitted source-handle reuse without a visible generation change remains a
physical protocol assumption; no demonstrated failure justified changing reader
identity handling. Game callbacks independently recheck live native-controller
metadata before attributing cached DS4 input.

[Community firmware reports](FIRMWARE_SUPPORT.md#v031-beta7) are separate from
local tests. Their partial successes do not certify all games or 14.x versions.
Earlier sections below retain results for their named builds.

## Beta 5 verification

The beta 5 release ELF was built and checked on PC. Its controller
reader and game input routines match the tested dev.8 binaries byte for
byte. Automated checks exercised the dashboard, shutdown requests and
controller routing. Simulated firmware labels test how reports display.
They cannot establish gameplay on a physical 14.x console.

### Development build on firmware 11.60

A single `PoorDS4.elf` started the controller and dashboard. A browser saved
diagnostics while idle, canceled a stop and then confirmed a stop. The
controller reader stopped and the process exited. Sending the same ELF
again restored both functions. During the next run all 15 PS5 launches
across [ten games](FIRMWARE_SUPPORT.md#tested-games) showed advancing
controller reads, including four launches of Risk of Rain 2. A Way Out
ran twice with native PS4 input. We used one physical DS4.

All 36 diagnostic saves succeeded. During continuous polling one refresh
could not get a consistent snapshot as a game started. The next refresh
showed an active session. The captured game and reader routines matched
the beta 4 and dev.7 binaries byte for byte. The mixed-controller tests
used modeled inputs. Real multiplayer and 14.x gameplay are unverified.

## Native validation

With a DS4, compare the same game menu before and after each check.
Tap PS, move through Control Center using the D-pad, then tap PS again.
Repeat with a long PS press and return from Home. The game should stay on
the original selection until you make a fresh input in the game. Check the
log for `game input neutral` and `game input resumed`. A nonzero
`menu_button_samples` counts reports with buttons converted to neutral,
including repeated samples while a button was held.

For a changed build, verify source connection and packet progress before testing
application callbacks. Check representative state-read and queued-read consumers,
application handoff, normal shutdown/reinjection and native controller isolation.
Keep the ELF/source hash and relevant output with the result.

SDK compilation and final ELF inspection establish build/ABI properties.
Host models establish the tested code contracts. Console logs establish the
observed source and game paths. Physical button response, controller join order
and motor delivery require their own field evidence.

Changes with those software/runtime checks complete can still need broader
gameplay testing. Report that remaining scope alongside the test result.

## Firmware beta results

### Beta 4 timing comparison

**Simulated events.** The wait test runs the supervisor's timing code with
a simulated clock. It does not open a game or send controller input.
One test alternates a 200 ms overlap with 2,300 ms of clear time. The
original schedule hits the next overlap just as the 1,500 ms launch wait
would end. It still has no session at 30 seconds. The new schedule
finishes the same launch wait after 1,750 ms. No delay was shortened for
Risk of Rain 2, which still waits ten seconds.

In 45,149 synthetic combinations of overlap duration and period, 40,849
passed on both schedules. Another 410 reached readiness with the new
schedule. Both timed out in 3,890 cases. The corrected wait also passed
a focus-change case where an early check initially displaced the next
scheduled check. Persistent conflicts still block readiness. These counts
describe the test inputs, not the likelihood of success on a console.

**PC and console checks.** The final source passed 43 tests on both
Windows and Linux. The isolated PS5 test on 11.60 repeated the timing
comparison and passed two million simulated reads, 21,120 player joins
and 69,120 disconnect and rejoin cycles. Physical co-op remains unverified.

The first beta 4 candidate delivered input with one wireless DS4 in the
same ten games on 11.60. All nine switches neutralized input and cleaned
up. Two writes missed as Elden Ring exited. The next game received input.

### Corrected beta 4 on PS5 firmware 11.60

The corrected main ELF ran with one wireless DS4 across 13 launches of
the same [ten installed PS5 games](FIRMWARE_SUPPORT.md#tested-games).
All 12 completed PS5 sessions sent neutral input before cleanup. Every
cleanup succeeded. All 15 pairs of active reports showed new connected
samples and advancing player-one reads. Slots two through four remained
inactive. We verified 33 saved reports, including two in native PS4 mode
and one before opening a game.

- Risk of Rain 2 connected three times. The launch after A Way Out took
  one automatic retry. No other game needed a retry.
- The diagnostic reset in Spider-Man 2 restarted the reader on the first
  attempt. The same game connection stayed active. One missed read was
  recorded after reset. The count stayed at one through 4,200 accepted
  updates with no write failures.
- A Way Out (PS4, CUSA08004, 01.01) stayed in native PS4 mode. No PS5
  session started and PoorDS4 output did not advance while it was open.
- The 14.x timing branch was exercised through simulated events only.
  The physical reset gesture, actual co-op and 14.x gameplay remain
  unverified. The vibration limitation is unchanged.

### Local beta 3 checks

The 14.42 report from [FC 27](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8084007923)
shows beta 2 receiving DS4 input with no active game. The current
reader and status reports agree on 11,316 queued reads, zero queue
errors and 1,232 fallbacks. Both setup reports are from beta 1. The
latest setup file is identical to the older upload. It cannot explain
the FC 27 session. The PC tool now identifies both older files.

On firmware 11.60, one wireless DS4 delivered input to the same ten
[PS5 games](FIRMWARE_SUPPORT.md#tested-games) tested with beta 2.
Each game was launched once. All nine switches showed neutral input
and successful cleanup. Paired captures showed advancing reader and
game counters, the same input APIs as beta 2, one assigned player
and three inactive slots.

- Risk of Rain 2 connected after three automatic retries.
- Elden Ring opened its controller after the first capture. A later
  pair recorded 482 matched calls without a controller change.
- Three writes missed as Split Fiction exited. The game was no longer
  running at the next check. Cleanup succeeded, and the following game
  received input. No change was made to controller routing or vibration.

All 42 Windows and Linux tests passed on each platform. Isolated tests
on PS5 covered two million simulated reads, 21,120 player joins and
69,120 rejoin cycles. These do not verify live multiplayer or gameplay
on 14.x. The distinct waiting reasons were tested with synthetic cases.


**v0.3.1-beta.2 on PS5 firmware 11.60.** One wireless DS4 delivered input
across [ten installed games](FIRMWARE_SUPPORT.md#tested-games), 12 launches
and 11 switches. Each switch showed neutral input and successful game
cleanup. The game input APIs matched beta 1 for all ten titles.

We compared 14 pairs of short reports with the detailed captures. In all
28 active captures the title, input counts and four player slots matched.
Only player one was active. Two more captures showed the wait between
games and the pending title while Risk of Rain 2 was starting. The saved
files were read back from the PS5. The notification was not verified on TV.

| Check | Observation |
| --- | --- |
| Risk of Rain 2 | The three launches needed one, one and four retries. The first session recorded one missed read by 19,800 accepted updates. Input continued. |
| Silksong | 774 new gamepad calls and 774 other-handle calls. The disconnected-sample count also increased by 774. |
| Spider-Man 2 | Two missed reads were recorded by 1,200 accepted updates before the diagnostic reset. Recovery took one attempt and preserved the game session. |
| GTA VI | In one comparison the reader moved from a fallback sample back to queued input. Three empty queue polls matched three fallbacks. Queued reads increased by 1,052 with zero queue errors. |
| Isolated PS5 checks | Two million simulated reads, 21,120 joins, 69,120 rejoin cycles and 500,000 launch decisions passed. |

The periodic health records showed no write or bridge health failures.
The game exit feedback errors remain a separate vibration limitation.
Short reports can identify a waiting title or a disconnected reader.
Investigating an intermittent miss may still require a local log excerpt.
Physical co-op and 14.x gameplay remain unverified.

**v0.3.1-beta.2 on PC.** All 40 tests passed on Windows and Linux.
The report tests cover connected and waiting
states, mismatched launches, changes during capture, stale data, partial
files, save failures and removal of private fields. The game and reader
implementations are unchanged from beta 1. An offline replay rejected the
mixed beta 1 files from issue 66. A separate synthetic match identified
the setup failure category.

The PC simulation completed two million reads across 100,000 focus changes
with no errors. It also covered 21,120 player join configurations, 69,120
disconnect and rejoin cycles and 190 checks across 13 recorded layouts.
These results do not establish physical multiplayer support on 14.x.

**v0.3.1-beta.1 on PS5 firmware 11.60.** The packaged bridge started,
the status helper produced fresh reports and one wireless DS4 delivered
input to [ten installed games](FIRMWARE_SUPPORT.md#tested-games). The
same bridge stayed running across 12 launches and 11 game switches.
Every switch sent neutral input and completed cleanup. No virtual input
was sent to a game.

### Live controller checks

We compared 14 pairs of status reports. Each pair had the same game
process and controller handle, advancing reader timestamps and game
samples, one active DS4 assigned to its profile and three inactive slots.
The games used the same controller read functions as in R52.

The counts below cover two snapshots per row. Samples include accessory
responses. Matching calls include controller queries as well as reads.
The intervals varied, so compare the two counts within each row.

| Launch | Game or check | Samples | Added matching calls |
| ---: | --- | ---: | ---: |
| 1 | Risk of Rain 2 | 178 to 645 | 235 |
| 2 | EA SPORTS FC 26 | 1,597 to 3,023 | 3,699 |
| 3 | Hollow Knight: Silksong | 2,848 to 4,309 | 784 |
| 4 | Risk of Rain 2 | 396 to 1,219 | 413 |
| 5 | TEKKEN 8 | 163 to 666 | 503 |
| 6 | Split Fiction | 636 to 1,083 | 447 |
| 7 | Elden Ring | 725 to 1,830 | 1,105 |
| 8 | PRAGMATA | 1,771 to 2,743 | 972 |
| 9 | Resident Evil Requiem | 1,852 to 2,894 | 1,042 |
| 10 | Marvel's Spider-Man 2 | 3,855 to 4,512 | 1,095 |
| 10 | Same session after reset | 6,615 to 7,353 | 1,230 |
| 11 | Risk of Rain 2 | 966 to 2,170 | 706 |
| 11 | Same session, later check | 3,538 to 4,266 | 366 |
| 12 | Grand Theft Auto VI | 395 to 511 | 232 |

- **System menu.** During the first Risk of Rain 2 session the game
  retained focus while a PS5 overlay was open. PoorDS4 sent 117 neutral
  packets, suppressed four button samples and resumed input afterward.
- **Startup.** Risk of Rain 2 connected after two, zero and four automatic
  retries. The last launch took five seconds of scheduled retry delays
  after the usual ten-second wait for this edition. One retry remained.
  Elden Ring needed one retry. No game exhausted its startup attempts.
- **Accessory ports.** Risk of Rain 2 and Silksong queried an extra
  disconnected port. The ordinary controller still received fresh input.
- **In-game reset.** A diagnostic request in Spider-Man 2 restarted the
  reader on its first attempt. The game kept the same controller handle
  and session. The reset notification succeeded and input continued.
- **Game exit.** The feedback cleanup code `-3` appeared when the previous
  game was gone. Controller cleanup succeeded. Physical vibration remains
  unconfirmed and should be treated as unavailable.

### GTA VI follow-up

The game's controller reads showed stick movement and both trigger inputs.
One primary-controller read was rejected between 3,600 and 4,200 accepted
updates. The counter stayed at one through 39,000. All 65 periodic reports
had equal input and output counts, zero stale frames, zero write failures
and no expired input leases. Earlier GTA VI sessions also had isolated
misses, including five by 124,200 accepted updates on R50 and two by 28,200
on R51. The exact cause and whether a brief tap was missed are unknown.

After a system overlay took control, input stayed neutral through exit.
The final summary recorded 39,580 inputs and 39,569 outputs. The gap of
11 occurred after the last equal checkpoint, separately from the earlier
rejected read. RC10 and R51 each had a gap of ten on GTA VI exit under
similar conditions. The final summary showed zero handle mismatches
and zero expired leases. PoorDS4 returned to waiting for a game.

### Automated coverage

| Environment | Checks that passed |
| --- | --- |
| Isolated controller model running on PS5 | Two million reads over 100,000 focus cycles, 19,040 menu histories and 500,000 startup decisions |
| Modeled multiplayer on PS5 | 21,120 join configurations, 18,432 reorders, 69,120 disconnect and rejoin cycles, 354,240 handle checks and 141,696 metadata checks |
| Windows and Linux | 33 tests on each platform, with ten additional sanitizer checks on Linux |
| Local controller models | 245,760 mixed-player checks, 14,408 single-miss scenarios across four primary positions and 2,048 trigger and release scenarios |
| Captured layouts | v0.3.0 and the beta returned identical results across 20 saved layouts, 280 client checks and 6,720 metadata checks |
| Release builds | Two clean Linux builds produced identical ELFs. All three passed layout checks. The compiled reader and game input code matched v0.3.0 byte for byte. |

The release build also rejected SDK v0.43 and the unmodified v0.50 ZIP,
then replaced all three older ELFs when rebuilt with the pinned SDK.
See [build instructions](BUILD.md) for the exact toolchain.

### Community report on 14.42

[ReLyf47’s beta logs](https://github.com/ItsBlurf/PoorDS4/issues/66#issuecomment-8080613907)
show the startup notification and a connected DS4. The status report
recorded 7,419 successful queued reads, zero queued read errors, zero game
sessions and zero output frames. The status helper did produce a report
even though there was no visible confirmation.

The last setup report identifies a different launch. It lists `PPSA99058`,
an ID used by Overdrive, and records a memory permission failure after
the controller library checks passed. This does not establish the cause
of any other launch failure. No 14.x game has been confirmed working
in this test series.

### Remaining checks

The tests establish startup and input delivery for the listed game versions.
Physical co-op, live DualSense handoff, the physical shoulder-button
gesture, standby recovery, the stop helper and other firmware versions
still need checks on this beta. The multiplayer figures above use modeled players.

## Firmware beta checks

For the current beta, record each stage separately for each firmware and runtime.

1. Send `PoorDS4.elf` once and confirm the startup notification.
2. On the same network, open the address shown in the PS5 notification.
   Check the displayed version and DS4 reader, then open a game and capture ten seconds.
3. Check physical buttons and sticks, Control Center, Home, the
   four-button reset and switching games.
4. With multiple controllers, verify each profile controls its own
   player. Disconnect and reconnect one pad while another stays active.
5. Save and close the game, then choose **Stop PoorDS4** and confirm.
   Wait for the PS5 notification before starting the same ELF again.

Earlier console results below apply to their named builds.

## v0.3.0 coverage

The live observations below identify the test build used for each run.
The stable version changes the version string from R52 and keeps the
same controller implementation.

### R52 launch timing

R52 waits 10 seconds after detecting Risk of Rain 2 (`PPSA06516`) before
its first setup attempt. The original 1.5-second wait remains for all
other titles. Discovery, stop requests and the existing retry limits
remain in effect.

On 11.60, the game received DS4 input when started before PoorDS4 and
after switches from FC 26, Silksong and Spider-Man 2. Both the ordinary
pad and the disconnected accessory were checked. Earlier builds sometimes
succeeded with the original timing too. These checks support a timing
workaround and do not establish the underlying cause of the allocation
failure. A cold boot after a full console restart was not tested.

One DS4 supplied input to all ten games listed in the
[compatibility guide](FIRMWARE_SUPPORT.md). The live reset used a
diagnostic request. Physical co-op remains unverified. All 33 tests
passed on Windows and Linux. All 13 compiled controller functions
matched R51. No stick thresholds changed.

All twelve game switches completed cleanup. Spider-Man 2 reported one
cumulative read miss. The counter stayed at one through 2,400 accepted
and forwarded frames. No sampled health report showed a stale frame,
failed write or lease expiration. An isolated PS5 model tested 500,000
startup decisions, including interruption and unrelated title IDs.
The PC stress run also covered 50,000 randomized menu sequences.

### R51 follow-up

On firmware 11.60 with only a DualSense connected, the bridge waited
for a DS4 and stopped cleanly on request. The status helper confirmed
shutdown. During 36 scans, candidate log entries fell from 360 to 10.
Both runs used the same polling delay. A host test covers a late arrival
after 10,000 unsuccessful scans, verbose logging and failed cleanup.

The isolated PS5 run used modeled controller data. It passed 19,040
menu transitions, all 65,536 stick coordinate pairs, 942 touch rows,
100,000 menu cycles with two million reads, 69,120 disconnect and recovery
cycles, 21,120 join configurations and 18,432 secondary reorders.
The join tests repeat layouts under both controller information policies.
Missing, repeated and intercepted samples were tested separately from
ordinary menu navigation. The PC model also checked 245,760 reads when
only one of two players lost valid menu input.

All 13 copied reader and game functions matched R50 byte for byte.
Changes to menu handling run in the supervisor. Recorded layouts
matched R50 in 160 routing checks and 3,840 controller information
responses. Later live DS4 checks on R51 showed that Risk of Rain 2
occasionally needed to be open before starting the bridge.

### R50 live PS5 checks

One wireless DS4 on firmware 11.60 served [ten games](FIRMWARE_SUPPORT.md)
in a single R50 session. The previous build exited cleanly before the
R50 build started. Paired status reports confirmed a stable bridge, advancing
reader timestamps, published packets and matching calls for every game.
The input APIs used by each game matched its RC10 observations.

- **Control Center.** Risk of Rain 2 received 4,744 neutral packets during
  the overlay, including two samples with physical button input. The log
  recorded input resuming on return.
- **Recovery.** A diagnostic connection timed out. The next log continued
  from the same game, reader and bridge, with 45,600 delivered frames
  compared with 1,800 before the gap. The earlier request had used an
  expired session identifier and no reset was logged. A fresh request
  for the current session triggered one successful reader recovery.
  The game stayed open and the controller handle stayed the same.
  A later GTA VI log recorded a reset triggered by the physical reader
  and successful recovery in one attempt.
- **Game switches.** All nine departures sent neutral input and completed
  bridge cleanup. None of the ten saved intervals, including the reset,
  reported stale frames. The 138 periodic health reports showed no write
  failures, bridge health failures or input lease expirations. A feedback
  cleanup code of `-3` after exit means the old game mapping was gone.
- **Early samples.** Disconnected counts in FC 26 (16), TEKKEN 8 (3) and
  Spider-Man 2 (6) stayed flat between reports. Both RC10 and R50
  reproduced this pattern when queried before the first DS4 packet.
  The live counters cannot pinpoint when those early samples occurred.
- **Missed read.** Spider-Man 2 recorded one cumulative miss at 3,000
  accepted frames and still only one at 4,200. All 4,200 reached the game
  bridge. The exact reason for the miss is unknown. The single-miss
  regression covered 3,602 cases. See [earlier observations](TESTING.md#single-missed-read).

### Reproducibility and automated checks

All 32 R51 tests passed on Windows and Linux. Ten compiled checks passed under
AddressSanitizer and UndefinedBehaviorSanitizer. Two clean builds with
PS5 Payload SDK 0.43 and LLVM 23.1.3 produced identical release ELFs.
ELF layout checks and both copied-code audits passed. The reader and
ten of the twelve game callbacks matched RC10 byte for byte. Only the
two controller information callbacks changed among those functions.

The packaged RC10 and R50 callbacks ran on Linux with modeled system
calls. Both passed 160 routing checks and returned the same metadata
digest over 3,840 responses from the ten RC10 layouts and the R50 Risk
of Rain 2 layout. Elden Ring used the later handle observed after startup.
A separate comparison covered 4,960 steady samples after varying the
number of early reads from zero to 30 across five input APIs. The reader
passed 280 ownership and lifecycle checks. The reset shortcut rearmed on
all four modeled slots.

### Modeled controller behavior

The routing test checks 1,680 complete responses, including guard bytes,
across both information APIs, seven touch geometries, five type bytes,
success and failure, three policy values and four controller roles.
It distinguishes the two DS4 players by connection count and checks
native DualSense and unknown handles against the original result.

The isolated PS5 run passed those cases, 5,280 join orders, 4,608 secondary
player reorders, 40 same-profile swaps, 35,840 port checks and 190 checks
replaying 13 captured layouts. It used local
buffers and modeled platform calls. No game received those test inputs.

A separate 240-case comparison matched RC10 exactly with the default
policy. For the NBA profile, 72 responses differed only at byte 10.
Of these, 64 involved fallback and eight involved preserving a usable
native value. The two branches have not been isolated in gameplay.

### Why the exception is narrow

[RC47](https://github.com/ItsBlurf/PoorDS4/commit/c2919702086b4c36ef927762f07c33183fb8fb0f)
introduced the forced value alongside extended controller information
and other changes. The [Stellar Blade report](https://github.com/ItsBlurf/PoorDS4/issues/14)
does not isolate which change prevented the remapping crash. PoorDS4
keeps that game's metadata intact. Before broadening the policy, verify
the following with physical controllers.

- NBA 2K27 on the reported edition, both in menus and during play. Include
  Options, L3/R3, two players, a reconnect and a return from Control Center.
- Stellar Blade on its previous policy. Open and leave button remapping,
  then check both stick clicks in play. Check again after switching titles.
- Isaac co-op with separate profiles, a late join and a mixed DualSense
  and DS4 session. Avoid replacing a saved run during a test.

## RC10 results

The Windows and Linux suites cover 31 tests. The PS5 build used SDK 0.43
and LLVM 23.1.3. Check both the reader and game code with the commands in
[Build](BUILD.md). See [firmware support](FIRMWARE_SUPPORT.md) for the
live game checks.

### Single missed read

The Silksong session logged one cumulative read miss by 1,800 accepted
and forwarded frames. RC9 had also recorded intermittent misses. Health
lines are periodic, so they cannot pin a single failed read to the moment
of a focus change. A controller snapshot can be rejected when it changes
during a copy, is unavailable or reports an error. No cause was isolated
for this sample.

The host test varies the position of one failure across 1,801 polling
cycles for both a focus change and Control Center. It checks that a failed
read does not advance the published sequence, focus loss still sends
neutral input, and fresh controls work after release. Reader tests also
verify recovery on all four slots after a rejected snapshot. A short
press that occurs entirely between valid snapshots can still go unseen.

### Standard pad preference

The Risk of Rain 2 and Silksong captures
opened a standard port followed by a special port for one user. Two
older [issue 12](https://github.com/ItsBlurf/PoorDS4/issues/12#issuecomment-5775029011)
captures show them in reverse order. They do not identify individual games.
RC10 prefers the ordinary pad over a disconnected special port
for that user, preserving the single-recipient rule. A disconnected
special port by itself does not block a same-profile switch back to DS4.
Two ordinary clients still make a retained DualSense identity ambiguous.

The host routing controls exercise two table strides, both port orders,
late opens, high indexes, four independent sources, native DualSense input,
the controller information query and all five read APIs. Metadata checks
and late bindings are included in the read cases.

The port interpretation follows the saved 11.60 library lookup and the
public OpenOrbis [API declarations](https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/blob/master/include/orbis/Pad.h)
and [port values](https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/blob/master/include/orbis/_types/pad.h).
Validate against the loaded library on each firmware before claiming support.
RC10 passed 35,840 modeled standard and accessory reads, 5,280 multiplayer
layouts, 4,608 secondary reorders and 40 profile-switch cases. Separate
recorded-layout tests passed 190 checks over 13 layouts. Hardware tests
used one physical DS4. There is no direct NFS Unbound gameplay result.

## Earlier validation

### 0.2.1-rc8 and rc9 application compatibility

Host tests cover launcher exit, ordinary game precedence, multiple eligible
games, incomplete and truncated paths, malformed records and PS4 passthrough.
Import tests use an explicit high link address. They check full slot ownership,
invalid lengths, wraparound, missing metadata and a later clean scan.
RC9 runs the production module lookup in the host model. It checks mixed
imports with an unreadable final name, segment boundaries, unmapped targets
and process names truncated exactly at the directory separator.

For games that change executables, compare the launcher and gameplay
reports. Verify the title and input again after entering the second mode.
For Wine applications, check the running game separately from its launcher.

### 0.2.1-rc7 on 11.60

Each of 5,280 modeled layouts opens a subset of the game clients before
installation and the rest afterward. The matrix includes both supported
table strides, high client indexes, every player order, and two to four
players including zero or one native DualSense. Every DS4 must deliver its
own buttons through all five read paths. A missing initial status must
never select a physical controller index as a game slot. The four-player
cases also reorder secondary readers in place.

The release game code passed this matrix in a Linux harness. The compiled
reader detected a fresh shortcut in all four positions and did not fire
when the reader started with the combination held. Menu controls include
a sweep of all 256 stick values. These are software checks. Physical co-op
and unavailable titles still need independent gameplay evidence.

### 0.2.1-rc6 on 11.60

Earlier output mocks treated a client handle as a hardware ID. The updated
tests use distinct IDs for every physical feed, reject a failed lookup and
exercise a changed ID on the same handle. Both the single-reader and
four-player tests failed against the previous implementation.

The optional motor test measured variation within 13 windows, with 32 fresh
reports in each. It exercised both motors together and separately. The
median variation in the first motion vector was slightly lower in the six
nonzero windows than in the seven quiet windows. The API acknowledged all
15 requests, including the short pulse and stop after the measured series.
These measurements do not show physical rumble. The controller was not
instrumented with an external sensor. The normal build has no test pulses.

### 0.2.1-rc5 on 11.60

The compiled callbacks ran against 40 modeled same-profile transitions.
The DS4 recovered both before and after a reader refresh. Active DualSense
input, other users and ambiguous clients have separate controls. The pulse
test covers six durations at 33 offsets, with menu, resume, restart and
expiry checks. A short PS5 qualification used the SDK fixture and an
actual source reader. All five commands were acknowledged, including two
nonzero commands, and the reader reported neutral at the end. This test
does not measure motor motion.

During replacement, one live Spider-Man 2 session could not accept the
new build. The guard blocked another attempt in that process. The same
RC5 supervisor served fresh sessions of FC 26, TEKKEN 8, Split Fiction and
Spider-Man 2. Each showed advancing reads and zero handle mismatches in
paired reports. No physical controller swap or multiplayer play was observed.

### 0.2.1-rc4 on 11.60

With one physical DS4, the same supervisor served FC 26, TEKKEN 8,
Marvel's Spider-Man 2, Split Fiction and FC 26 again. Each title showed
increasing game reads, connected samples and zero handle mismatches in two
live reports. FC 26 retained its controller through a reader refresh and
the native API acknowledged fresh vibration commands. The tests observed
application startup and controller traffic. They did not measure motor
movement or exercise gameplay. The physical Control Center check was on rc2.

### Earlier builds

Earlier builds on 11.60 have user-confirmed Eden input and Isaac
Repentance gameplay with one DS4 and with a DS4 plus DualSense. A saved
two-player Isaac run was also compared with the game's parser and live player
assignments; its reconnect screen cleared after starting a new one-player run.
That saved-session behavior is not evidence of a controller bridge regression.
Several physical DS4s, additional join orders and wider firmware combinations
remain separate field checks.

Mixed DS4/DualSense gameplay has also been checked with either controller as
player one, reconnecting either device, and reopening a saved co-op run. Both
players retained independent input. These checks used one DS4 and one DualSense.

The latest table-locator correction is covered by longer lookup loops, both
record strides, extended registers, native-first ordering, high client indexes,
invalid records and ambiguous-table rejection. Captured failing instructions
select the correct table in host and PS5 controls; the previous locator selects
a synchronization record instead. At the time of that correction, the copied
reader and game callbacks were unchanged from the earlier gameplay-tested
build. Live Isaac reads also accept
connected DS4 input on the console. Gameplay in the affected tester setup still
needs a retest.
