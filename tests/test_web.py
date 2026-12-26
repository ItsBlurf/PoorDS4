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
static int reads;
int poords4_web_sample(char *out, size_t size) {
    ++reads;
    if (reads == 2) return -1;
    return snprintf(out,size,"PoorDS4 support report 1\nversion=0.3.1-dev.7\n"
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
                            "-Wextra", "-Werror", "-DPOORDS4_WEB_HOST_TEST",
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
            finally:
                proc.terminate()
                proc.wait(timeout=5)
                proc.stdout.close()
