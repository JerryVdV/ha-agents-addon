"""login-link-watcher: sign-in links in the terminal become HA notifications.

The script is sourced with LOGIN_LINK_NO_MAIN=1; `links_in_panes` is replaced by a shell
function that runs find_links on prepared terminal text (as pane %7), and a local HTTP server stands in for the
Supervisor proxy (LOGIN_LINK_SUPERVISOR_URL) and records the service calls.
"""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from testlib import BIN_DIR, SUPERVISOR_TOKEN as TOKEN

WATCHER = BIN_DIR / "login-link-watcher"

CLAUDE_URL = ("https://claude.ai/oauth/authorize?code=true&client_id=9d1c250a-e61b-44d9-88ed-5944d1962f5e"
              "&response_type=code&redirect_uri=https%3A%2F%2Fconsole.anthropic.com%2Foauth%2Fcode%2Fcallback"
              "&scope=org%3Acreate_api_key+user%3Aprofile&code_challenge=abc&state=xyz")
GOOGLE_URL = ("https://accounts.google.com/o/oauth2/v2/auth?redirect_uri=https%3A%2F%2Fcodeassist.google.com"
              "%2Fauthcode&access_type=offline&scope=openid&code_challenge=def&state=uvw&client_id=681255809395")


class Supervisor:
    def __init__(self):
        self.calls = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.calls.append({"path": self.path, "auth": self.headers.get("Authorization"),
                                    "json": json.loads(body or b"{}")})
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"[]")

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()


@unittest.skipUnless(shutil.which("jq") and shutil.which("curl"), "jq and curl are required")
class TestLoginLinkWatcher(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.sup = Supervisor()
        self.addCleanup(self.sup.close)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.screen = self.tmp / "screen.txt"

    def run_watcher(self, body, screen, notify_service=""):
        self.screen.write_text(screen)
        env = dict(os.environ, LOGIN_LINK_NO_MAIN="1", SUPERVISOR_TOKEN=TOKEN,
                   LOGIN_LINK_SUPERVISOR_URL=self.sup.url, LOGIN_LINK_STATE=str(self.tmp / "seen"),
                   LOGIN_LINK_NOTIFY_SERVICE=notify_service)
        r = subprocess.run(["bash", "-c", f"source '{WATCHER}'\nlinks_in_panes() {{ find_links %7 < '{self.screen}'; }}\n{body}"],
                           env=env, capture_output=True, text=True, timeout=30, check=False)
        return r

    def test_finds_claude_gemini_and_github_links(self):
        screen = (f"Browser didn't open? Use the url below to sign in:\n\n{CLAUDE_URL}\n\n"
                  f"Please visit the following URL to authorize the application:\n\n{GOOGLE_URL}\n"
                  "! First copy your one-time code: 4AB7-4529\nOpen this URL to continue in your web browser: "
                  "https://github.com/login/device\nhttps://example.com/not-a-login\n")
        r = self.run_watcher("links_in_panes", screen)
        rows = [line.split("\t") for line in r.stdout.strip().splitlines()]
        self.assertIn(["Claude", CLAUDE_URL, "%7", ""], rows)
        self.assertIn(["Gemini (Google)", GOOGLE_URL, "%7", ""], rows)
        self.assertIn(["GitHub", "https://github.com/login/device", "%7", "4AB7-4529"], rows)
        self.assertEqual(len(rows), 3, r.stdout)

    def test_link_broken_over_rows_by_the_program_is_joined(self):
        # Antigravity breaks its sign-in link over rows itself (not tmux soft wraps).
        url = ("https://accounts.google.com/o/oauth2/auth?access_type=offline&client_id=107.apps."
               "googleusercontent.com&redirect_uri=https%3A%2F%2Fantigravity.google%2Foauth-callback"
               "&response_type=code&state=abc")
        rows = [url[i:i + 40] for i in range(0, len(url), 40)]
        screen = ("Your browser should open automatically. If not:\n\n"
                  + "\n".join(" " + r + "   " for r in rows)
                  + "\n\n If you aren't automatically redirected, paste the authorization code below:\n")
        r = self.run_watcher("links_in_panes", screen)
        rows_out = [line.split("\t") for line in r.stdout.strip().splitlines()]
        self.assertEqual(rows_out, [["Antigravity (Google)", url, "%7", ""]], r.stdout)

    def test_new_link_creates_notification_once(self):
        r = self.run_watcher("check_once; check_once; echo RC=$?", f"text\n{CLAUDE_URL}\n")
        self.assertIn("RC=1", r.stdout)   # second check: nothing new
        creates = [c for c in self.sup.calls if c["path"].endswith("/persistent_notification/create")]
        self.assertEqual(len(creates), 1, self.sup.calls)
        msg = creates[0]["json"]
        self.assertEqual(msg["notification_id"], "ha_agents_login_link")
        self.assertIn(f"]({CLAUDE_URL})", msg["message"])
        self.assertEqual(creates[0]["auth"], f"Bearer {TOKEN}")

    def test_push_to_phone_with_url_and_code(self):
        screen = "one-time code: ABCD-1234\nhttps://github.com/login/device\n"
        self.run_watcher("check_once", screen, notify_service="notify.mobile_app_phone")
        push = [c for c in self.sup.calls if c["path"].endswith("/notify/mobile_app_phone")]
        self.assertEqual(len(push), 1, self.sup.calls)
        self.assertEqual(push[0]["json"]["data"]["url"], "https://github.com/login/device")
        self.assertIn("ABCD-1234", push[0]["json"]["message"])
        # the code button points at the pane the link was shown in
        self.assertEqual(push[0]["json"]["data"]["actions"][0]["action"], "HA_AGENTS_CODE_7")
        note = [c for c in self.sup.calls if c["path"].endswith("/persistent_notification/create")][0]
        self.assertIn("ABCD-1234", note["json"]["message"])

    def test_links_on_screen_at_start_are_not_announced(self):
        # main() seeds the state with what is already visible; emulate its first line.
        r = self.run_watcher('mkdir -p "$(dirname "$STATE")"; links_in_panes | '
                             "awk -F'\\t' '{print $2\" \"$4}' > \"$STATE\"; check_once; echo RC=$?",
                             f"{GOOGLE_URL}\n")
        self.assertIn("RC=1", r.stdout)
        self.assertEqual(self.sup.calls, [])

    def test_token_not_in_curl_argv(self):
        # The token may only appear in the here-string fed to `curl -H @-`, never as an argument.
        for line in WATCHER.read_text().splitlines():
            if "Bearer" in line and not line.lstrip().startswith("#"):
                self.assertTrue(line.strip().startswith("<<<"), line)
        self.assertIn("-H @-", WATCHER.read_text())

if __name__ == "__main__":
    unittest.main()
