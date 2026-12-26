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
    app = field(report, "game_title_id", title) or field(report, "pending_title_id", title)
    answer = [f"Status build {build or 'unknown'}, app {app or 'unknown'}."]
    if "status_helper_version=" in report and field(report, "status_helper_version", version) != build:
        return ["Status helper and running build do not match. Capture with matching files."]
    if field(report, "reader_snapshot_result") != "0":
        answer.append("No valid controller snapshot.")
    elif field(report, "reader_connected") == "1":
        good = field(report, "reader_queued_success_frames")
        bad = field(report, "reader_queued_error_frames")
        answer.append(f"DS4 connected. Queued reads {good or 'unknown'}, errors {bad or 'unknown'}.")
    else:
        answer.append("DS4 connection unconfirmed.")
    if field(report, "bridge_active") == "1" and field(report, "bridge_snapshot_stable") == "1":
        answer.append("Active bridge. Compare two captures to confirm input is advancing.")
    else:
        sessions = field(supervisor, "sessions")
        frames = field(supervisor, "output_frames")
        answer.append(f"No stable active bridge in this snapshot. Sessions {sessions or 'unknown'}, output frames {frames or 'unknown'}.")

    if not re.search(r"\nresult=-?[0-9]+\n\Z", last):
        answer.append("Last setup report missing or incomplete. Collect both files before switching apps.")
        return answer
    fw = field(last, "firmware", r"0x[0-9]{4}[a-fA-F0-9]{4}")
    firmware = f"{int(fw[2:4])}.{fw[4:6]}" if fw else "unknown"
    latest = field(last, "game_title_id", title)
    answer.append(f"Last setup report for {latest or 'unknown'} on firmware {firmware}.")
    pid = field(supervisor, "game_pid", r"[1-9][0-9]{0,9}")
    other = field(last, "pid", r"[1-9][0-9]{0,9}")
    previous = field(last, "poords4_version", version)
    if ((pid and other and pid != other) or (build and previous and build != previous)
            or (app and latest and app != latest)):
        answer.append("Mismatch. Do not attribute this setup result to the status capture. Collect both files from one launch.")
    elif not all((pid, other, build, previous, app, latest)):
        answer.append("Cannot confirm that the reports describe the same launch.")
    else:
        answer.append("Build, app and process agree. Separate attempts in one launch are still possible.")
    if field(last, "error", r"[a-z_]+") == "code_mprotect_rx":
        answer.append("A memory permission request failed in the last setup report.")
    elif field(last, "result", r"-?[0-9]+") == "1":
        answer.append("Last setup completed. This alone does not confirm gameplay.")
    else:
        answer.append("Last setup did not report success.")
    return answer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Local folder containing both .txt reports")
    print("\n".join(summarize(parser.parse_args().folder)))
