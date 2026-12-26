# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the production web listener with a loopback-only status fixture."""
import http.client
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(os.environ.get("POORDS4_TEST_ROOT", Path(__file__).resolve().parents[1]))
MOCK = r'''
#include <stdio.h>
#include <unistd.h>
#include <signal.h>
#include "report_web.h"
#include "version.h"
static volatile sig_atomic_t stop;
static void finish(int s) { (void)s; stop=1; }
int main(void) {
    if (poords4_web_start() != 0 || poords4_web_start() == 0) return 1;
    signal(SIGTERM, finish);
    while (!stop && !poords4_web_stop_requested()) usleep(1000);
    poords4_web_shutdown();
    return 0;
}
static int reads;
int poords4_web_sample(char *out, size_t size, int save) {
    ++reads;
    if (reads == 2 || (save && reads == 5)) return -1;
    return snprintf(out,size,"PoorDS4 support report 1\nversion=" POORDS4_VERSION "\n"
        "firmware=0x11600005\ncaptured_epoch=170000000%d\nstate=waiting_for_game\n"
        "game_title_id=UNKNOWN\nreader=connected\nbridge=unconfirmed\n",reads);
}
'''


@unittest.skipUnless(sys.platform.startswith("linux"), "POSIX socket tests run in Linux or WSL")
class WebCompanion(unittest.TestCase):
    def test_report_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fixture, page = folder / "fixture.c", folder / "page.c"
            fixture.write_text(MOCK)
            html = ROOT / "web/index.html"
            subprocess.run([sys.executable, str(ROOT / "tools/embed_report_page.py"),
                            str(html), str(page)], check=True)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            app = folder / "dashboard"
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-O2", "-Wall",
                            "-Wextra", "-Werror", "-DPOORDS4_WEB_HOST_TEST", "-pthread",
                            "-I", str(ROOT / "payload"),
                            f"-DWEB_PORT={port}", str(ROOT / "payload/report_web.c"),
                            str(fixture), str(page), "-o", str(app)], check=True)
            proc = subprocess.Popen([str(app)], stdout=subprocess.PIPE, text=True)
            try:
                import select
                import time
                self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
                marker = proc.stdout.readline()
                self.assertIn(f"host=127.0.0.1:{port}", marker)
                def request(path="/api/report", method="GET", **headers):
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    try:
                        conn.request(method, path, headers=headers)
                        response = conn.getresponse()
                        self.assertEqual(response.getheader("Cache-Control"), "no-store")
                        self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
                        self.assertIn("frame-ancestors 'none'", response.getheader("Content-Security-Policy"))
                        return response.status, response.read()
                    finally:
                        conn.close()

                status, content = request("/")
                self.assertEqual(status, 200)
                self.assertEqual(content, html.read_text(encoding="utf8").encode("utf8"))
                self.assertNotIn("code=", marker)
                self.assertNotIn(b'X-PoorDS4-Code', content)
                self.assertNotIn(b'id="login"', content)
                self.assertEqual(request(Host="example.invalid")[0], 403)
                self.assertEqual(request(Origin="http://example.invalid")[0], 403)
                self.assertEqual(request(method="POST")[0], 404)
                self.assertEqual(request("/api/stop")[0], 404)
                origin = f"http://127.0.0.1:{port}"
                for action in ("stop", "diagnostics"):
                    route = "/api/" + action
                    headers = {"X-PoorDS4-Action": action}
                    self.assertEqual(request(route, "POST", Origin=origin)[0], 403)
                    self.assertEqual(request(route, "POST", **headers)[0], 403)
                    self.assertEqual(request(route, "POST", Origin="http://example.invalid", **headers)[0], 403)
                    self.assertEqual(request(route, "POST", Origin=origin, **{"Content-Length":"1"}, **headers)[0], 400)
                    self.assertEqual(request(route, "POST", Origin=origin, **{"X-PoorDS4-Action":"other"})[0], 403)
                self.assertEqual(request("/api/report?file=raw")[0], 404)
                first = request()
                self.assertEqual(first[0], 200)
                self.assertIn(b"reader=connected", first[1])
                self.assertEqual(request(), first)
                time.sleep(1.1)
                self.assertEqual(request()[0], 503)
                time.sleep(1.1)
                self.assertIn(b"captured_epoch=1700000003", request()[1])
                self.assertEqual(request("/")[0], 200)
                save = {"X-PoorDS4-Action":"diagnostics", "Origin":origin}
                self.assertEqual(request("/api/diagnostics", "POST", **save), (200, b"Saved"))
                self.assertIn(b"captured_epoch=1700000004", request()[1])
                self.assertEqual(request("/api/diagnostics", "POST", **save)[0], 409)
                time.sleep(1.6)
                self.assertEqual(request("/api/diagnostics", "POST", **save)[0], 503)
                self.assertEqual(request()[0], 503)
                self.assertEqual(request("/api/stop", "POST", Origin=origin,
                                         **{"X-PoorDS4-Action":"stop"}), (202, b"Stop requested"))
                self.assertEqual(proc.wait(timeout=3), 0)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
                proc.stdout.close()

            # A busy network port cannot take down the rest of the payload.
            with socket.socket() as blocker:
                blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                blocker.bind(("127.0.0.1", port))
                blocker.listen()
                proc = subprocess.Popen([str(app)], stdout=subprocess.PIPE, text=True)
                time.sleep(0.3)
            try:
                self.assertIsNone(proc.poll())
                self.assertTrue(select.select([proc.stdout], [], [], 7)[0])
                self.assertIn("POORDS4_WEB_READY", proc.stdout.readline())
                self.assertEqual(request("/")[0], 200)
                with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
                    client.sendall(b"GET /api/report HTTP/1.1\r\nHost:")
                    time.sleep(.1)
                    proc.terminate()
                    self.assertEqual(proc.wait(timeout=1), 0)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
                proc.stdout.close()


    def test_controller_snapshot_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            app = folder / "capture"
            src = ROOT / "tests/fixtures/web_capture.c"
            subprocess.run([os.environ.get("POORDS4_HOST_CC", "gcc"), "-O2", "-Wall",
                            "-Wextra", "-Werror", "-pthread", "-DPOORDS4_WEB",
                            "-I", str(ROOT / "payload"), str(src), "-o", str(app)], check=True)
            subprocess.run([str(app)], check=True, timeout=10)
