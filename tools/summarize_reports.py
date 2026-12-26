"""Compare two saved PoorDS4 reports offline, without echoing private fields."""
import argparse
import re
import stat
from pathlib import Path


def read_report(path, limit):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            return ""
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
    except OSError:
        return ""
    if len(data) != info.st_size or not data.endswith(b"\n") or b"\0" in data:
        return ""
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def field(text, key, pattern=r"[0-9]{1,20}"):
    values = re.findall(r"^" + re.escape(key) + r"=(.*)$", text, re.M)
    if len(values) == 1 and re.fullmatch(pattern, values[0]):
        return values[0]
    return None


def game_wait_message(state, supervisor):
    if state == "waiting_for_unique_game":
        reasons = {
            "multiple_games": "More than one game was visible.",
            "multiple_apps": "More than one app was eligible.",
            "list_limit": "The app list reached its limit.",
            "incomplete_list": "The app list was incomplete.",
            "inconsistent_list": "The app list was inconsistent.",
        }
        reason = field(supervisor, "wait_reason", r"[a-z_]{1,32}")
        why = reasons.get(reason, "The exact reason was not recorded.")
        count = field(supervisor, "wait_reports")
        observations = f" Consecutive observations {count}." if count else ""
        return f"Could not identify a single game (waiting_for_unique_game). {why}{observations}"
    if state == "waiting_for_next_game":
        return "Waiting for the next game."
    if state == "waiting_for_game":
        return "Waiting for a game."
    return None


# These are the only values emitted from a saved log. Klog prefixes can
# contain unrelated task details. Never print a source line or its prefix.
TEST_LINE = re.compile(
    r"\[PoorDS4\] TEST version=\d{1,4}\.\d{1,4}\.\d{1,4}(?:-[a-z]{1,12}\d{0,4}(?:\.\d{1,4})?)? "
    r"firmware=0x14\d{2}[0-9a-f]{4} title=(?:[A-Z]{4}\d{5}|UNKNOWN) "
    r"state=game_skipped attempts=[1-9]\d{0,2} "
    r"outcome=(?:memory_permission_failed|failed|not_ready|unconfirmed) saved=[01]$",
    re.ASCII | re.MULTILINE,
)


def log_summaries(path):
    text = read_report(path, 8 * 1024 * 1024)
    lines = [match.group() for match in TEST_LINE.finditer(text)]
    return lines[-5:] or ["No complete PoorDS4 test summaries found. Keep the raw log private."]


def summarize(folder):
    raw = read_report(folder / "game-pad-bridge-status.txt", 65536)
    last = read_report(folder / "game-pad-bridge-last.txt", 1048576)
    report, separator, supervisor = raw.partition("--- supervisor ---\n")
    if not separator or not supervisor.endswith("\nreport_complete=1\n"):
        return ["Status report missing or incomplete. Capture it again with the app open."]
    if field(report, "supervisor_live") != "1":
        return ["No verified live supervisor in this capture. Check the build and startup log."]

    version = r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:-[a-z]{1,12}[0-9]{0,4}(?:\.[0-9]{1,4})?)?"
    title = r"[A-Z]{4}[0-9]{5}"
    build = field(supervisor, "version", version)
    state = field(supervisor, "state", r"[a-z0-9_]{1,48}")
    pid = field(supervisor, "game_pid", r"[1-9][0-9]{0,9}")
    active_title = field(report, "game_title_id", title)
    pending = field(report, "pending_title_id", title)
    if not state or not build:
        return ["Incomplete or conflicting supervisor identity. Capture again."]
    if "status_capture_epoch=" in report:
        captured = field(report, "status_capture_epoch")
        heartbeat = field(supervisor, "heartbeat_epoch")
        if not captured or not heartbeat or not -1 <= int(captured) - int(heartbeat) <= 20:
            return ["Stale or inconsistent supervisor heartbeat at capture. Capture again."]
    waiting = state in {"waiting_game_ready", "waiting_game_launch_grace",
                        "waiting_game_modules", "waiting_bridge_ready", "game_skipped", "bridge_ready_failed",
                        "bridge_cleanup_failed", "stale_recovery_failed", "recovery_incomplete",
                        "recovering_wireless_controller"}
    if ((pending and not waiting) or (active_title and state != "active")
            or (state != "active" and field(report, "bridge_active") == "1")):
        return ["Inconsistent pending and active app evidence. Capture again."]
    app = active_title or pending
    label = "pending title" if waiting else "app"
    if state == "game_skipped":
        label = "skipped title"
    answer = [f"Status build {build}, {label} {app or 'unknown'}."]
    if "status_helper_version=" in report and field(report, "status_helper_version", version) != build:
        return ["Status helper and running build do not match. Capture with matching files."]
    if state == "native_ps4_passthrough":
        return answer + ["Native PS4 controller handling."]
    wait = game_wait_message(state, supervisor)
    if wait:
        answer.append(wait)
    seq = field(report, "reader_seq")
    if state == "game_skipped":
        answer.append("Setup retries ended for this launch. The status helper skips the controller check in this state.")
    elif field(report, "reader_snapshot_result") != "0":
        answer.append("No valid controller snapshot.")
    elif (field(report, "reader_ready") != "1" or field(report, "reader_stop") != "0"
          or field(report, "reader_last_result") != "0" or not seq
          or not 0 < int(seq) <= 0xFFFFFFFF or int(seq) % 2):
        answer.append("DS4 connection unverified. Capture another report.")
    elif field(report, "reader_connected") == "1":
        good = field(report, "reader_queued_success_frames")
        bad = field(report, "reader_queued_error_frames")
        answer.append(f"DS4 connected. Queued reads {good or 'unknown'}, errors {bad or 'unknown'}.")
    else:
        answer.append("DS4 connection unconfirmed.")
    if (state == "active" and pid and pid == field(report, "bridge_pid")
            and field(report, "reader_snapshot_result") == "0"
            and field(report, "bridge_snapshot_result") == "0"
            and all(field(report, key) == "1" for key in
                    ("reader_ready", "bridge_ready", "bridge_active", "bridge_snapshot_stable"))):
        answer.append("Active bridge. Compare two captures to confirm input is advancing.")
    else:
        sessions = field(supervisor, "sessions")
        frames = field(supervisor, "output_frames")
        answer.append(f"No stable active bridge in this snapshot. Cumulative sessions {sessions or 'unknown'}, output frames {frames or 'unknown'}.")

    if state == "game_skipped" and any(
            key in supervisor for key in ("setup_outcome=", "setup_attempts=", "setup_epoch=")):
        outcome = field(supervisor, "setup_outcome", r"[a-z_]{1,32}")
        count = field(supervisor, "setup_attempts", r"[1-9]\d{0,2}")
        epoch = field(supervisor, "setup_epoch")
        capture = field(report, "status_capture_epoch")
        if (not pending or pending != field(supervisor, "setup_title", title)
                or not count or not epoch or not capture
                or not 0 <= int(capture) - int(epoch) <= 120):
            return answer + ["The final setup details could not be verified for this capture."]
        message = {
            "not_ready": "Setup did not finish before retries ended.",
            "memory_permission_failed": "The last setup reported a memory permission failure.",
            "failed": "The last setup reported a failure.",
        }.get(outcome, "The final cause could not be verified.")
        return answer + [f"Setup attempts {count}. {message}"]
    if wait:
        first = read_report(folder / "game-pad-bridge-first-failure.txt", 1048576)
        for name, text in (("Last setup", last), ("First failure", first)):
            previous = field(text, "poords4_version", version)
            if previous and previous != build:
                answer.append(f"{name} report is from a different build ({previous}).")
        return answer + ["No setup result can be attributed to this capture."]
    if not re.search(r"\nresult=-?[0-9]+\n\Z", last):
        answer.append("Last setup report missing or incomplete. Collect both files before switching apps.")
        return answer
    fw = field(last, "firmware", r"0x[0-9]{4}[a-fA-F0-9]{4}")
    firmware = f"{int(fw[2:4])}.{fw[4:6]}" if fw else "unknown"
    latest = field(last, "game_title_id", title)
    answer.append(f"Last setup report for {latest or 'unknown'} on firmware {firmware}.")
    other = field(last, "pid", r"[1-9][0-9]{0,9}")
    previous = field(last, "poords4_version", version)
    if ((pid and other and pid != other) or (build and previous and build != previous)
            or (app and latest and app != latest)):
        return answer + ["Mismatch. Do not attribute this setup result to the status capture. Collect both files from one launch."]
    elif not all((pid, other, build, previous, app, latest)):
        return answer + ["Cannot confirm that the reports describe the same launch."]
    else:
        answer.append("Build, app and process agree. Separate attempts in one launch are still possible.")
    if (field(last, "error", r"[a-z_]+") == "code_mprotect_rx"
            and field(last, "result", r"-?[0-9]+") == "-1"):
        answer.append("A memory permission request failed in the last setup report.")
        if state in {"waiting_game_ready", "game_skipped"} and pending:
            answer.append("The app was identified before the failure. This capture cannot establish player routing.")
    elif field(last, "result", r"-?[0-9]+") == "1":
        answer.append("Last setup completed. This alone does not confirm gameplay.")
    else:
        answer.append("Last setup did not report success.")
    return answer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("folder", type=Path, nargs="?", help="Local folder containing the detailed reports")
    source.add_argument("--log", type=Path, help="Read only the last five PoorDS4 test summaries from a saved log")
    args = parser.parse_args()
    print("\n".join(log_summaries(args.log) if args.log else summarize(args.folder)))
