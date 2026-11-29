"""playwright-mcp-launch: finds the Playwright Browser add-on via the Supervisor and execs
playwright-mcp with its CDP endpoint.

A local HTTP server stands in for the Supervisor (PLAYWRIGHT_SUPERVISOR_URL) and
PLAYWRIGHT_MCP_BIN points at `echo`, so the "launch" just prints the arguments it got.
The argv check uses a fake `curl` on PATH and is skipped where fakes cannot be executed
(AppArmor in the add-on container forbids exec from /tmp).
"""
import json
import os
import shutil
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from testlib import BIN_DIR, SUPERVISOR_TOKEN as TOKEN, exec_tmpdir, run_cli

LAUNCH = BIN_DIR / "playwright-mcp-launch"

FAKE_CURL = """#!/bin/bash
printf '%s\\n' "$*" >> "$FAKE_CURL_ARGS"
exec {real} "$@"
"""


class Supervisor:
    def __init__(self, status=200, addons=()):
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.requests.append({"path": self.path, "auth": self.headers.get("Authorization")})
                body = json.dumps({"data": {"addons": [{"slug": s} for s in addons]}}).encode() \
                    if status == 200 else b"<html>oops</html>"
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class TestPlaywrightMcpLaunch(unittest.TestCase):
    def setUp(self):
        self.tmp, self.can_exec = exec_tmpdir("pw-launch-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.env = dict(os.environ, SUPERVISOR_TOKEN=TOKEN, PLAYWRIGHT_MCP_BIN=shutil.which("echo"))
        self.env.pop("PLAYWRIGHT_CDP_HOST", None)

    def launch(self, addons=(), status=200):
        sup = Supervisor(status, addons)
        self.addCleanup(sup.close)
        self.env["PLAYWRIGHT_SUPERVISOR_URL"] = sup.url
        code, out, err = run_cli(["bash", LAUNCH, "--extra"], self.env, timeout=30)
        return code, out, err, sup.requests

    def test_underscore_slug_becomes_a_hyphenated_host(self):
        code, out, _, reqs = self.launch(["core_ssh", "a1b2c3d4_playwright_browser"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "--cdp-endpoint http://a1b2c3d4-playwright-browser:9222 --extra")
        self.assertEqual(reqs, [{"path": "/addons", "auth": f"Bearer {TOKEN}"}])

    def test_hyphenated_slug_matches_too(self):
        code, out, _, _ = self.launch(["local-playwright-browser"])
        self.assertEqual((code, out.strip()), (0, "--cdp-endpoint http://local-playwright-browser:9222 --extra"))

    def test_no_playwright_addon_exits_1(self):
        code, out, err, _ = self.launch(["core_ssh"])
        self.assertEqual((code, out), (1, ""))
        self.assertIn("not found", err)

    def test_supervisor_error_exits_1(self):
        code, out, err, _ = self.launch(["x_playwright_browser"], status=500)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("not found", err)

    def test_configured_host_wins_without_asking_the_supervisor(self):
        self.env["PLAYWRIGHT_CDP_HOST"] = "my-host"
        code, out, _, reqs = self.launch(["x_playwright_browser"])
        self.assertEqual((code, out.strip(), reqs), (0, "--cdp-endpoint http://my-host:9222 --extra", []))

    def test_token_is_not_on_the_curl_command_line(self):
        fakebin = os.path.join(self.tmp, "bin")
        os.mkdir(fakebin)
        real = shutil.which("curl")
        self.assertIsNotNone(real)
        with open(os.path.join(fakebin, "curl"), "w", encoding="utf-8") as f:
            f.write(FAKE_CURL.format(real=real))
        os.chmod(os.path.join(fakebin, "curl"), 0o755)
        if not self.can_exec:
            self.skipTest(f"cannot execute a fake curl from {self.tmp} (AppArmor in the add-on container?)")
        log = os.path.join(self.tmp, "curl-args")
        self.env.update({"PATH": fakebin + os.pathsep + self.env.get("PATH", ""), "FAKE_CURL_ARGS": log})
        code, out, _, reqs = self.launch(["x_playwright_browser"])
        self.assertEqual(code, 0)
        self.assertEqual(reqs[0]["auth"], f"Bearer {TOKEN}")
        with open(log, encoding="utf-8") as f:
            argv = f.read()
        self.assertIn("-sf -m 10", argv)
        self.assertNotIn(TOKEN, argv)


if __name__ == "__main__":
    unittest.main()
