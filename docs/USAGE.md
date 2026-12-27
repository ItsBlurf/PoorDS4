# Usage and troubleshooting

## Start and stop

[Download PoorDS4.elf](https://github.com/ItsBlurf/PoorDS4/releases/download/v0.3.1-beta.7/PoorDS4.elf).
Connect your DS4, select your PS5 profile and send the file to your ELF
loader once. Open your game. The dashboard starts automatically.

The bridge remains in the background across application changes. Its source
reader uses the console's Sony input service. A PC Remote Play stream or virtual
controller is not required.

To replace or unload PoorDS4, save and close your game. Open the
[dashboard](#poords4-web), choose **Stop PoorDS4** and confirm. This ends
the bridge for every player and stops the dashboard. Wait for the PS5 notification
confirming that PoorDS4 has stopped before sending `PoorDS4.elf` again. A lost connection
alone does not prove that the bridge stopped.

On an older build, use the stop helper that came with that build. If you
already have a file manager, creating an empty
`/data/poords4/stop-game-pad-bridge` file also requests a normal shutdown.
Check `/data/poords4/game-pad-bridge-supervisor.txt` for `state=stopped`.
If you previously tested a standalone web helper, make sure it has
exited so the built-in dashboard can use the same port.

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

If the overlay monitor is unavailable, a system-intercepted report also
guards that player's held controls on return. Release the held control once;
the other players keep their own input.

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

If the dashboard says **Game setup stopped**, choose **Use latest only**
and copy or download the report first. A recognized DS4 can then use the shortcut to
request a fresh controller scan and another bounded setup attempt.

For **Game connection failed**, **Game cleanup failed**, **Previous session
recovery failed** or **Recovery incomplete**, save the report and your progress, then close the
affected app. Leave PoorDS4 running and check the next status. The shortcut
does not override those cleanup waits.

## Vibration

The bridge attempts to forward ordinary two-motor commands. Physical
rumble remains unresolved on 11.60. A game that sends only
adaptive-trigger settings or DualSense haptics may remain silent. In the
log, `nonzero_ack` counts acknowledged commands with motor strength and
`short_pulses` counts short requests recovered between polls. A native
acknowledgment cannot confirm physical movement.

## Diagnostics

### PoorDS4 Web

PoorDS4 starts the dashboard when you send `PoorDS4.elf`. You can play
without opening it. Beta 4 has no web panel.

1. On a phone or PC on the same network, open the address shown in the
   PS5 notification.
   If you missed it, use the PS5's IPv4 address and port **5914**,
   for example `http://YOUR-PS5-IP:5914/`.
2. Check the game ID, DS4 reader and player slots. Readings update
   every five seconds. Choose **Download report** for one text file.
3. For missing input, keep the game open. Add the game, controller order,
   loader/runtime versions and what happened. Choose **Capture 10 seconds**
   and try a stick or the D-pad. Leave the tab visible.
4. Review the comment, then copy and paste it into the relevant issue.
   If the browser only selects the text, use its Copy command.

**Optional diagnostics** saves a detailed status file and a shareable
`PoorDS4-report.txt` in `/data/poords4/` on the console. Keep the detailed
file private. The browser receives only the shareable report. Notes stay
in your browser and nothing is posted automatically.

Anyone on the local subnet can see status, save diagnostics and request
shutdown. Use a trusted network. The panel retries if the network or port
is unavailable. Playing does not require the page to be open. Closing the
tab stops the automatic updates. **Stop PoorDS4** shuts down the whole
payload. A fresh send starts it again.

Saved captures show their game ID, session and time. Take a fresh capture
for each game or controller setup. If you intend to share an earlier test,
check the warning and notes before choosing **Copy saved capture**.
The PS5 clock may differ from your phone. Increasing reads show the game
is requesting input; the player must confirm the response on screen.

### Quick report

1. Keep the game open and try the D-pad, a stick and X.
2. Open the dashboard address from the PS5 notification. Add the game,
   controller order, loader/runtime versions and what happened.
3. Choose **Capture 10 seconds** and try the controls, or **Use latest only**
   if setup stopped. Review and copy the comment into your GitHub issue.

If the page will not open, share a cropped photo of the PoorDS4 notification.
If it names `PoorDS4-failure.txt`, that file is another reporting option.

The optional [offline report page](../PoorDS4-report.html) accepts saved
reports. Older builds without the dashboard need their matching status
helper. The offline page prepares a comment without controlling your PS5
or posting anything.

### If the automatic report is missing

On 14.x, PoorDS4 also records a short `[PoorDS4] TEST` line when setup
exhausts its retries. It goes to the normal PoorDS4 log and the system
log. A tester can share just that line with the game name. No debugger
or extra service is needed. Keep full logs private.

If you already saved a log on your PC, the following command prints up
to five matching summaries from a complete text file up to 8 MiB.

```sh
python tools/summarize_reports.py --log "game-pad-bridge.log"
```

`not_ready` means the final attempt ended before setup finished.
`memory_permission_failed` requires a matching completed failure
record. `saved=0` means the shareable file could not be updated.
An older file may remain. Use the photo or the latest matching summary.

### Troubleshooting

**No startup notification on 14.x?** Check for a fresh
`/data/poords4/game-pad-bridge.log` naming the version you sent.
An older log may belong to a previous session. If there is no new log,
record the firmware, loader and runtime versions and any loader message.
Avoid sending a second copy while the first may still be running.

**If PoorDS4 starts but a game ignores the controller**, leave the game
open at its menu. Try a button and a stick, then download a report
from the dashboard. On earlier builds, use the matching status helper
and copy `/data/poords4/PoorDS4-report.txt` before switching apps.
If saving fails, the old file may still be there. Check its modification
time. Review it before posting. It includes the time, firmware and title
ID where available. It omits account IDs, addresses and raw input.

For intermittent problems, save one copy, wait a few seconds in the same
game and save another under a different name. Compare the reader and game
counts. If the state is `capture_changed`, wait for the game to settle and
capture again. `supervisor_unverified` means the helper could not confirm a
live matching build. Check the version and the startup notification.

`pending_title_id` names a waiting or skipped app. A recent setup failure
is shown only for a completed record up to two minutes old with the same
firmware, build, process and title. Another attempt in the same launch is
possible. `unconfirmed` means there is no matching evidence of failure.
An active connection alone cannot tell us whether the game responded.

If a report names the pending title and shows
`recent_setup=memory_permission_failed`, PoorDS4 identified the app
and a recent setup attempt failed. `game_skipped` means retries ended
for that launch. PoorDS4 skips the controller check in this
state, so `reader=unverified` tells you nothing about a disconnect.
With zero sessions you cannot judge player assignments from this run.

Compare `matched_calls` and each active slot's read counts between
captures. `other_handle_calls` can include a separate accessory port.
When available, `disconnected_samples` covers all handles. It can rise
during normal play in Risk of Rain 2 and Silksong. If sample counts are
unavailable, the helper omits the totals. A reset can restart the
reader counters. Take a fresh pair of captures after a reset.
If `reader=unverified` appears, the reader may have been updating during
capture or the last read may have failed. Save a second report in the
same game. An empty queue alone does not mean the DS4 disconnected.

### When PoorDS4 cannot identify one game

On 14.x, PoorDS4 checks again sooner if two apps overlap during launch.
The development build also checks once more after a switch during a
long wait if there is time before the next check. The usual startup
delay still applies. If multiple apps remain visible for ten seconds,
PoorDS4 prompts once per session.
Save your progress, close other games or launchers and return to the
game you want to play. Leave PoorDS4 running. It checks again on its own.

If `state=waiting_for_unique_game` persists at the main menu, save the
report and a second copy ten seconds later. Include the game name and
version, any launcher used and your firmware and runtime versions.
The DS4 can be connected even though no game has received input.

Beta 3 and later show `wait_reason` and `wait_reports`. PoorDS4 saves an
update about once every five seconds. Two matching updates can miss
a switch or a different reason in between.

In the development build, compare `heartbeat_epoch` first. The same value
means both files can describe the same check, even if `captured_epoch`
changed. `wait_checks` counts checks with the current reason and
`wait_observed_ms` measures the time between the first and last of those
checks. Changing apps, restarting the reader, seeing another result or
missing five seconds of checks starts a new count. Check `sessions` and
`output_frames` to see whether PoorDS4 had already served a game.

The reader sequence, last result, queue and fallback counters help
distinguish an empty queue from repeated failures.

| Reason | What the report shows |
| --- | --- |
| `multiple_games` or `multiple_apps` | More than one game or app could be active. Save progress before closing other games or launchers. |
| `incomplete_list` or `inconsistent_list` | PoorDS4 could not verify the app list. |
| `list_limit` | More entries were present than PoorDS4 could check. |
| `unknown` | The report did not provide a reliable reason. |

Do not start another copy of PoorDS4. An old setup failure can remain
on disk until a new setup happens. Check the version before associating
that file with this launch.

### Detailed files for local troubleshooting

Check `supervisor_live=1` before interpreting the reader. Use game counters
only with a stable, active bridge. A connected DS4 with `bridge_active=0`
does not prove the game received input. Runtime files under `/data/poords4/`
include the following.

- `game-pad-bridge-supervisor.txt` shows the current version, state and processes.
- `game-pad-bridge-status.txt` shows the reader, controller slots and game calls.
- `game-pad-bridge.log` records focus changes, health counters and recovery.
- `game-pad-bridge-last.txt` records the latest attachment attempt, including
  the game ID when available and the observed controller ports.
- `game-pad-bridge-first-failure.txt` holds the first failed installation report,
  preserved across later attempts. It may belong to a previous game.
  Waiting for an application or controller is
  not recorded as a failure. The report is limited to 64 KiB plus a completion
  marker; the marker also indicates whether the original report was truncated.

### Compare saved reports on a PC

From this source checkout, run the following with Python 3.10 or newer.
It reads `game-pad-bridge-status.txt` and, if available,
`game-pad-bridge-last.txt` from the same folder. When no game is identified,
it also checks the build recorded in `game-pad-bridge-first-failure.txt`
if present. It does not
connect to a console or upload files.

```sh
python tools/summarize_reports.py "path/to/one-launch"
```

The summary compares the build, process and title where available. A
mismatch means the two reports should be interpreted separately. Agreement
alone cannot establish they describe the same attempt. The summary omits
account IDs, process IDs, network details and raw controller data. Check
the output before sharing and include the app name, version, firmware,
loader and runtime versions in your report.

### More detail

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
Follow the [GitHub reporting steps](../RELEASE_NOTES.md#how-to-send-logs-on-github).
If the game ignores the DS4, use **Capture 10 seconds** in that game.
Review your comment and leave out account details, addresses and raw input.

The [compatibility guide](FIRMWARE_SUPPORT.md) distinguishes recognized layouts
from console-tested behavior. [Testing](TESTING.md) describes the remaining
field coverage.
