# DS4 rumble

Experimental and off by default. Two files in `/data/poords4/` turn it on:

| File | What it does |
| --- | --- |
| `ds4-rumble` | Writes the game's ordinary two-motor vibration (`scePadSetVibration`) to the DS4, over the Bluetooth link that the console already has to it. |
| `ds4-haptics` as well | Turns the haptic audio that many games play for a DualSense into the DS4's two motor speeds. |

## Before you turn it on

**It can stop every controller, DualSense included, until the console is
restarted.** PoorDS4 opens the console's Bluetooth chip beside the system's
driver. The failure happened once with an early build of this version (13.60),
and three times with the branch it is based on (13.42), which also saw one
shutdown after rest mode. The likely cause on 13.60 was that the early build
cancelled reads that were still pending in the chip;
[BossQuickDock](https://github.com/ramalhoboss/BossQuickDock) found and fixed the
same failure that way. PoorDS4 no longer cancels anything, and it has not happened
on that console since. That is no proof for others.

- Save your game first, and avoid rest mode while it is on.
- Do not connect the DS4 with a cable while it is on.
- If no controller connects any more, restart the console and delete the files.

Tested on one console only: 13.60, Bluetooth chip `1286:2059`, a first model DS4
(`054c:05c4`), GTA VI. The branch it is based on ran on 13.42 with chip
`0e8d:3603` and a CUH-ZCT2 class DS4 (`054c:09cc`); this version was not tried
with that chip. On every other chip, such as `0e8d:3605` in the PS5 Pro, rumble
stays off.

## Turn it on

1. Create an empty file `/data/poords4/ds4-rumble`, without `.txt` at the end.
2. Start PoorDS4 again. The files are only looked for at startup.
3. Connect the DS4, as the only one, before you start a game. After about five
   seconds both motors turn once, and about four seconds later the screen says
   that rumble is ready. Before that, PoorDS4 asks the pad which channel takes
   its commands, with reports that keep the motors still.
4. Try a game that uses vibration. If that works, add `ds4-haptics` for the
   haptic effects.

Delete the files and start PoorDS4 again to turn it off.

| Message, after **PoorDS4:** | Meaning |
| --- | --- |
| DualShock 4 rumble is ready | The chip took the test, and the pad still sends input. Only you can tell whether it moved. |
| rumble test over. How many vibrations in a row did you feel? | The pad did not answer, so there were four tests, one for each likely channel: one vibration, then two in a row, three and four. Normally only one of them is felt. Mention the number in a report. |
| DualShock 4 not found for rumble | Its input was not recognized. Connect it again, as the only DS4. |
| DualShock 4 stopped answering, rumble is off | Its input ended during the test. Nothing more is written until PoorDS4 is started again. |
| DualShock 4 rumble is not available | The Bluetooth chip is not a known one, could not be opened, or took no report. The log tells which. |
| DualShock 4 rumble stopped | The chip does not take reports any more. Nothing more is written until PoorDS4 is started again. |

## Haptics and strength

`ds4-haptics` needs `ds4-rumble` and must be there when PoorDS4 starts as well. It
may hold a strength from `0` to `100`; without a number it is 25. The strength
counts for the game's ordinary vibration too.

- A lower number makes hits weaker, and lasting effects weaker and rarer. `100`
  is all that the motors can do and `0` is no vibration. One player found `25` a
  good strength in GTA VI. At `5` it was much softer, and some effects were
  missing.
- The number can be changed while a game runs. After about two seconds the screen
  shows `DS4 rumble strength N of 100 from now on`, and the DS4 vibrates once with
  that strength. If neither comes, the file was not saved in that folder or under
  that name, or the number was the same.
- Capital letters, a space or `_` instead of the `-`, and `.txt` at the end do not
  matter for this file. If there are several such files, the one saved last counts.

Lows go to the large motor, highs to the small one, and an effect on one side to
the motor of that side. When a game also sends ordinary vibration, the stronger
value of each motor is used. A DualSense plays the road or the engine of a car
softly in the background all the time, but on a DS4 even a slow motor is easy to
feel. So what lasts fades to about a third within a second, while a hit does not,
and effects below 9 % of full strength are left out.

To find out what you can feel, write the word `test` instead of a number into the
file while a game is open and rumble is ready. Open the game's pause menu and hold
the pad as usual. Nine vibrations from weak to strong follow with the large motor
(left), and then nine with the small one (right), which is weaker at the same
value. The values are 5, 10, 15, 20, 25, 35, 60, 120 and 255 of 255; no effect gets
less than 25. It takes about 45 seconds. Then write a number into the file again.

## Limits

- You feel when something happens, how strong it is and roughly on which side.
  Fine textures such as rain or gravel become a plain rumble, and adaptive triggers
  cannot be reproduced: a DS4 has two motors with a weight, and none in its
  triggers.
- Rumble starts only while exactly one DS4 is connected, because the pad is
  recognized by its input. It stays with that pad when others join.
- Haptics work only while the DS4 is the game's only controller. The audio does not
  tell which player it belongs to.
- Haptics hook two audio functions in the game, which can crash a game that uses
  them in an unknown way. In `sceAudioOut2PortSetAttributes` the audio is only read,
  and only after a copy taken from outside showed that it can be read and holds
  valid samples. With `sceAudioOut2PortGetState` some games, such as GTA VI, ask
  whether the pad has haptics, and play silence when it has none. While the DS4 is
  the game's only pad, that one answer is changed to what a DualSense would give. A
  DualSense gets the console's own answer.
- A headset that is plugged in makes the console turn the DS4's microphone on, and
  each command from PoorDS4 carries that setting as well. Twice the DS4's input
  ended after commands with the old setting, until it connected again. So the
  setting is read from the pad before a command, at most about ten times a second.
  Since then the DS4 went on working when a headset was plugged in. One plugged in
  during a vibration can still meet a few commands with the old setting. If the DS4
  stops then, connect it again.
- Nothing is written while the pad sends no input, for example out of range. The
  game then gets a pad with nothing pressed, instead of the last input for as long
  as the system repeats it.
- When a player goes on with a DualSense, rumble waits until the DS4 is back. A
  short vibration a few seconds after it has connected shows that rumble works
  again.
- Third-party pads that never send the full input report are not supported.

## Log lines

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

`DS4 HAPTICS` and `DS4 MOTORS` lines:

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
