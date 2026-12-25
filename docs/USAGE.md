# Usage and troubleshooting

## Start and stop

Connect the DS4 to the console under the profile that will run the application,
then send the controller payload to the existing ELF loader. The loader commonly
listens on TCP port 9021. Start the game or homebrew normally.

The bridge remains in the background across application changes. Its source
reader uses the console's Sony input service. A PC Remote Play stream or virtual
controller is not required.

To replace or unload the bridge, save your game, close it and send
`PoorDS4-stop.elf` from the running version. Check the supervisor report
under `/data/poords4/` for `state=stopped` and verify the old process has
exited before sending the new build. The stop helper submits a request.
If the reported state is
`reader_stop_uncertain`, avoid reloading while the previous reader may
still be running. A stop request alone does not confirm shutdown.

If a stop reports `bridge_cleanup_failed`, save progress if possible and
close the current game before loading another build. The previous game
session may still contain controller functions from the stopped build.

If the supervisor reports `stale_recovery_failed` after an update, it is
waiting for that game process to exit. Save progress if possible, then
close and reopen the game. Leave the supervisor running.

PoorDS4 shuts down for standby to avoid reusing a stale game session.
After waking the console, check its status and relaunch it if stopped.

## Adding players

Give each local player their own signed-in profile. If the game misses a
new controller, try the recovery shortcut below. Some games open both a
gamepad and a special accessory for one profile. A disconnected accessory
can be normal even when the DS4 works. Check the gamepad separately.

## Using the PS5 menus

Tap PS for Control Center or hold PS to go Home. PoorDS4
keeps the DS4 connected to the game and sends neutral input while you use
the system menus. When you return, release any buttons or triggers held in
the menu and let the sticks center before using them again. The game may
keep running while you are away.

If PoorDS4 loses controller readings during menu navigation, it may treat
the first input on return as a held control. Release that button and press
again, or center the stick. Other controls can still be used.

## Changing controllers

When switching from a DualSense to a DS4, choose the same profile and let
the DualSense disconnect. A remaining DualSense device ID on an inactive
entry can be reused once the DS4 feed is live and its owner is unambiguous.
A connected native controller retains priority.

## Recovery shortcut

Hold **L1 + R1 + L2 + R2** on a connected, recognized DS4 to request
bridge recovery. Release the combination before starting the first hold
and before repeating it. PoorDS4 counts reports from each DS4 separately.
Repeated game reads of a single report cannot speed up the shortcut.

In-game recovery keeps existing controller assignments when possible.
A successful in-place reset now shows **PoorDS4: DS4 reader reset complete**.
The message confirms the reader restarted. A game's own reconnect prompt
may still require input. Release all four controls before trying again.

## Vibration

The bridge attempts to forward ordinary two-motor commands. Physical
rumble remains unresolved on 11.60. A game that sends only
adaptive-trigger settings or DualSense haptics may remain silent. In the
log, `nonzero_ack` counts acknowledged commands with motor strength and
`short_pulses` counts short requests recovered between polls. A native
acknowledgment cannot confirm physical movement.

### Experimental Bluetooth rumble

Off by default. Create an empty file named `/data/poords4/ds4-rumble` and
start PoorDS4 again to turn it on. Remove the file and start PoorDS4 again
to turn it off. The file is read only at startup.

PoorDS4 then also writes the game's ordinary two-motor commands
(`scePadSetVibration`) to the DS4 over the console's own Bluetooth link.
A game that only uses DualSense haptics stays silent, unless
[haptics](#experimental-haptics) are turned on as well.

A test runs once per start, before any game. About two seconds after a DS4 is
connected, PoorDS4 asks the pad which channel takes its commands, with reports
that keep the motors still. A second later both motors should turn once. The
light bar is not touched.

At the end, about ten seconds after the pad connected, the message **PoorDS4:
DualShock 4 rumble is ready** appears. It means that the chip took the test and
that the pad still sends input. Only you can tell whether it moved.

When the pad does not answer the question, there are four tests, one for each
likely channel: one vibration, then two in a row, three and four. Normally only
one of them is felt. The message is then **PoorDS4: rumble test over. How many
vibrations in a row did you feel?**

If the pad's input ends during this test, the message is **PoorDS4: DualShock 4
stopped answering, rumble is off** and nothing more is written until PoorDS4 is
started again. If no controller connects after that, restart the console and
remove the file.

Known limits and risks:

- It opens the console's Bluetooth chip beside the system's driver. This can
  stop every controller, DualSense included, until the console is restarted.
  It happened once with an early build of this version (13.60), and three times
  with the branch it is based on (13.42), which also saw one shutdown after rest
  mode. Save your game first and avoid rest mode while it is on.
- The likely cause on 13.60 was that the early build cancelled reads that were
  still pending in the chip.
  [BossQuickDock](https://github.com/ramalhoboss/BossQuickDock) found and fixed
  the same failure that way. PoorDS4 no longer cancels anything, and it has not
  happened on that console since. That is no proof for others.
- A headset that is plugged in makes the console turn the DS4's microphone on, and
  each command from PoorDS4 carries that setting as well. Twice the DS4's input
  ended after commands with the old setting, until it connected again. So the
  setting is read from the pad before a command, at most about ten times a second.
  Since then the DS4 went on working when a headset was plugged in. One plugged
  in during a vibration can still meet a few commands with the old setting. If
  the DS4 stops then, connect it again.
- PS5s have different Bluetooth chips. Only `0e8d:3603` (MediaTek) and
  `1286:2059` (Marvell/NXP) are used. On any other, such as `0e8d:3605` in the
  PS5 Pro, rumble stays off.
- Seen to vibrate: this version on one console on 13.60, chip `1286:2059`, with a
  first model DS4 (`054c:05c4`). The branch it is based on did on 13.42, chip
  `0e8d:3603`, with a CUH-ZCT2 class DS4 (`054c:09cc`); this version was not tried
  with that chip.
- The pad is recognized by its input, so rumble starts only while exactly one
  DS4 is connected. It stays with that pad when others join.
- A DS4 whose microphone is on sends its input in a longer report, `0x12` to
  `0x19` instead of `0x11`. It is recognized too, and its microphone is left on.
  When the microphone goes off during a vibration, a command can turn it on again.
- Nothing is written while the pad sends no input, for example out of range. The
  game then gets a pad with nothing pressed, instead of the last input for as
  long as the system repeats it.
- When a player goes on with a DualSense, rumble waits until the DS4 is back. A
  short vibration a few seconds after it has connected shows that rumble works
  again.
- Do not connect the DS4 to the console with a cable while this is on. It then
  sends nothing over Bluetooth, and the writer's read would take the first packet
  when it returns to wireless.
- Third-party pads that never send the full input report are not supported.

`DS4 RUMBLE` lines in `game-pad-bridge.log` tell how far it got:

| Line | Meaning |
| --- | --- |
| `off, no /data/poords4/ds4-rumble` | The file was missing at startup. |
| `connection=N is a DualShock 4` | The console says so, and rumble starts. `another controller` or `not known`: rumble waits, and the chip is left alone. |
| `chip open nodes 0.2=1286:2059/81/01` | The chip, and its endpoints for data from and to the pads. |
| `writer stopped: Bluetooth chip not opened, nodes ...` | No usable chip. The numbers are the errors of each device; `x` is another kind of device, and a `?` after a chip means that it is not one of the two known ones. |
| `look=1 link=0x...` | The pad's link was found. `link=0xffff` means it was not. `pending=1` means that a read is left to end by itself. |
| `interval_us=N ... interval_sent=N` | How often the pad sends input, in microseconds, and the value sent back to it in milliseconds so that this stays as it is. `pairs=0` means it could not be measured; then 8 is sent. With the microphone on, `0` is sent, which changes nothing. |
| `id=0x11 length=79 holds=c000 mode_sent=0x20` | The last input report seen: its number, its length, and two bytes that tell what it holds. `id=0x13 length=207 holds=c380` is one with sound from the microphone, and so is any with `80` or more in the second byte; then `mode_sent=0xa1` keeps the microphone on. |
| `the pad goes on after the reads` | The pad still sent input two seconds after the chip was read. The search for its control channel follows. |
| `control=0x41 answer=0 answer_ps4=-1` | The channel on which the pad confirmed commands, `0x0` if none. The answers are to the short report and, only when that was refused, to one with every setting as a PS4 sends it: `0` means accepted, `-1` none. |
| `answers=N from=0x... echo=1 rejects=0` | How many answers were read, and the console's channel they came on. `echo=1` means that the pad answered a plain Bluetooth echo, so what is written does reach it. |
| `serving=0x41/0x0 mode=0x.. flags=0x..` | How a game's values are sent. The second channel is used only when the pad did not accept anything on the first. When it confirms nothing, the channel that it confirmed before is used. |
| `the pad goes on after that; test vibration, groups=N` | It still did a second after the search. The test follows. |
| `writer test done, the pad goes on` | It also did two seconds after the test reports. |
| `writer stopped: the pad's input ended after ...` | `the chip was read`, `the search for its control channel` or `test reports`: the step after which the pad stopped. |
| `pad input stopped` / `back` | The pad sent nothing for 0.2 seconds, so writing paused. |
| `silent pad: written=N last=Nms ago value=L/S` | What had been written by then: how many reports, how long ago the last one was, and its values. |
| `audio mode changed from 0x20 to 0xa1` | The console turned the pad's microphone on, for example for a headset, and the commands follow. `0xa1` to `0x20`: off again. |
| `session vibrations=N strongest=L/S route_failed=0 slowest_us=N` | At the end of a game: how often it asked for vibration, and the strongest values. `0` means that the game sent none. `route_failed=1` means that the console refused its own vibration call, which ends this part of rumble for that session. Haptics do not depend on it. `slowest_us` is the longest time that this work held up the input loop, in microseconds. |
| `chip kept open: pending read=N report=N` | A transfer has not ended. The chip is closed when it does, because closing would cancel it. |
| `writer closed=1 written=N failed=N` | The chip is closed again. `closed=0`: PoorDS4 ended while a transfer was pending. |

### Experimental haptics

Off by default, and only together with `ds4-rumble`. Create a file named
`ds4-haptics` in `/data/poords4/` and start PoorDS4 again. It may hold a
strength from `0` to `100`; without a number it is 25.

- A lower number makes hits weaker, and lasting effects weaker and rarer. `100`
  is all that the motors can do and `0` is no vibration. The game's ordinary
  vibration follows it too.
- To find your own value, change the number while the game runs. After about two
  seconds the console's screen shows `DS4 rumble strength N of 100 from now on`,
  and the DS4 vibrates once with that strength. If neither comes, the file was
  not saved in that folder or under that name, or the number was the same.
- Capital letters, a space or `_` instead of the `-`, and `.txt` at the end do
  not matter. If there are several such files, the one saved last counts.
- The file must be there when PoorDS4 starts. Deleting it takes effect at the
  next start.

Effects below 9 % of full strength do not move the motors, so that they are not
on all the time.

Many PS5 games play their effects as audio for the DualSense's actuators.
PoorDS4 then measures that audio in the game and turns it into the DS4's two
motor speeds: lows to the large motor, highs to the small one, and an effect on
one side to the motor of that side. When a game also sends ordinary vibration,
the stronger value of each motor is used.

A DualSense plays the road or the engine of a car softly in the background all
the time. On a DS4 even a slow motor is easy to feel, so:

- What lasts fades to about a third within a second. A hit does not, and stands
  out.
- What would need next to no speed is left out. A low number therefore also
  means that the motors run for less of the time.
- The small motor (right) is weaker than the large one (left) at the same
  value. That is how a DS4 is built: its weight is smaller.

The least value that an effect gets is 25 of 255. On one DS4 every value from 5
on was felt with either motor. To find out what you can feel:

1. Write the word `test` instead of a number into the file while a game is open
   and PoorDS4 has said that rumble is ready. Open the game's pause menu and
   hold the pad as usual.
2. The screen announces nine vibrations from weak to strong with the large
   motor, and then nine with the small one. Count those that you feel. The
   values are 5, 10, 15, 20, 25, 35, 60, 120 and 255. It takes about 45 seconds,
   and the game's own effects are not felt meanwhile.
3. Write a number into the file again to go on. The strength does not change
   during the test.

What to expect:

- You feel when something happens, how strong it is and roughly on which side.
  Fine textures such as rain or gravel become a plain rumble. A DS4 has two
  motors with a weight and no actuators that could play them.
- Adaptive triggers cannot be reproduced. A DS4 has no motors in its triggers.
- It works only while the DS4 is the game's only controller. The audio does
  not tell which player it belongs to.
- Try `ds4-rumble` alone first. This part also hooks two audio functions in the
  game, which can crash a game that uses them in an unknown way. In the first one
  (`sceAudioOut2PortSetAttributes`) the audio is only read, and only after a copy
  taken from outside showed that it can be read and holds valid samples.
- With the second one (`sceAudioOut2PortGetState`) some games ask the console
  whether the pad has haptics at all, and play silence when it has none. GTA VI is one
  of them. While the DS4 is the game's only pad, PoorDS4 changes that one answer
  to what a DualSense would give. A DualSense gets the console's own answer.
- Tested with one game: GTA VI on 13.60. Without the changed answer it played
  silence. One player found `25` a good strength; at `5` it was much softer, and
  some effects were missing. No other game has been tested with this version.

| Line | Meaning |
| --- | --- |
| `DS4 HAPTICS off` | The file was missing at startup, or rumble is off. |
| `DS4 HAPTICS strength=N file=NAME files=N` | Read at startup, `from now on`: changed later. The file that counts, and how many there are with such a name. |
| `DS4 HAPTICS ready` | The hook is in the running game. `the game can ask about its pad`: so is the second one. |
| `the game is told that its pad has haptics` / `what the console says` | From here on the answer is changed, or not any more. |
| `the game cannot be read any more` | Normal when a game is closed. |
| `not available in this game` | The game does not import that function, or it could not be hooked. `haptic_import`, `haptic_hooks` and `state_hooks` in `game-pad-bridge-last.txt` tell which. |
| `off: not the game's only pad` | Another controller is active in the game. |
| `port=0x6000N frames=N blocks=N` | The game plays haptic audio in blocks of that length. |
| `audio blocks=N strongest=N% levels=N,N,N,N,N,N bands=L/H% strength=N motors=L/S average=L/S vibration=L/S asked=N said=0x../N/N result=0x0 changed=N` | Every 10 seconds, about the time since the last line: blocks played, the strongest audio, how many pieces of 5.33 ms were in each class (below 3 %, up to 9, 20, 40, 70 and 100 %), the average of lows and highs, the strength setting, the strongest and the average motor values made of it, and the strongest ordinary vibration as the game wants it. `strongest=0.0%` means that the game played silence. Then, since the game began: how often it asked about the pad, the console's own last answer (output, channels, volume; output `0x4` is a controller), and how many answers were changed. |
| `DS4 MOTORS test done` / `test ended at step N` | The motor test ran to its end, or was stopped because the pad or the game went away. |
| `given up: odd=N unreadable=N` | The audio was not in the known format, so it is no longer read. |
| `session port=... strongest=N% motors=L/S` | At the end of a game: the strongest audio, and the strongest motor values made of it. |

## Diagnostics

Send the matching build of `PoorDS4-status.elf` to export a bounded report.
Check `supervisor_live=1` and `bridge_snapshot_stable=1` before using
the controller counters. A changing snapshot gives a best-effort reading. The status payload is
read-only with respect to controller input. Runtime files are under
`/data/poords4/`, including:

- `game-pad-bridge-supervisor.txt` shows the current version, state and processes.
- `game-pad-bridge-status.txt` shows the reader, controller slots and game calls.
- `game-pad-bridge.log` records focus changes, health counters and recovery.
- `game-pad-bridge-last.txt` records the latest attachment attempt, including
  the game ID when available and the observed controller ports.
- `game-pad-bridge-first-failure.txt` holds the first failed installation report,
  preserved across later attempts. Waiting for an application or controller is
  not recorded as a failure. The report is limited to 64 KiB plus a completion
  marker; the marker also indicates whether the original report was truncated.

While waiting for a DS4, PoorDS4 logs the first scan and periodic reminders.
Stopping before connecting a DS4 is a normal shutdown. Logs rotate automatically.
For detailed discovery scans and per-controller summaries, create an empty
regular file named `/data/poords4/verbose`. Remove it
to return to normal detail. The setting is checked periodically while the bridge
is active and does not require a restart. These summaries use cached status;
they do not generate controller input or change controller assignments.

After saving a first-failure report for a bug report, remove that file if you
want the next installation failure captured. It is not overwritten automatically.

A successful transfer means the loader received the file. Check the payload's
startup/status output to establish that it executed and attached.

| Observation | What to check |
| --- | --- |
| Waiting for a source | DS4 connection, signed-in profile and Sony input-service availability. |
| Waiting for a game | Start a supported native application and obtain a fresh status report. |
| Source connected, no game calls | Application imports and the bridge installation result in the report. |
| Input stops after switching apps | Current game/source bindings and recovery state. |
| Repeated disconnect notice | Connection state, queued-read results and metadata reacquisition counts. |

### Interpreting a missed read

`read_fail` is a running count within the current input session. It records
times the reader could not supply a usable sample. One increment alone
does not identify a controller disconnect. Check whether `in` and `out`
continue increasing, whether the DS4 stays connected and whether you
noticed lost input. A repeated stall, a disconnect prompt or a missed
action is worth reporting with the surrounding log lines.

Games can read more than one handle per player. An increase in
`bridge_handle_mismatch_calls` may be a native read from a disconnected
special port. Compare the handles, port types and the active DS4 slot
before assuming that the gamepad disconnected.

### NBA 2K27 sticks work but buttons fail

Check `game_title_id` and `controller_connection_policy` in
`game-pad-bridge-last.txt` after starting the game. Expect `native-bounded`
for `PPSA35889` and `legacy` for every other edition. If reporting a failure,
list the controls that respond in the menus and on court, including D-pad,
face buttons, Options and stick clicks. Include the game update version.
No configuration file or extra payload is required.

### Continuing an Isaac co-op run

Isaac Repentance remembers the players in a saved co-op run. Continuing that
run with fewer controllers can show the game's reconnect screen even when the
first DS4 is connected and working. Reconnect controllers for the existing
players. A new one-player run can be used to check single-controller input,
but starting it replaces the current run. Resetting PoorDS4 does not remove
saved co-op players.

## Reporting a problem

Include the firmware, payload version/build, game or homebrew version,
controller models and connection order. Describe whether the problem occurs
at startup, while idle, during input, after hot-plug or after an app change.
Attach a fresh status report and relevant runtime log. Remove console addresses,
account identifiers and other private information before posting.

The [compatibility guide](FIRMWARE_SUPPORT.md) distinguishes recognized layouts
from console-tested behavior. [Testing](TESTING.md) describes the remaining
field coverage.
