"""login-link (Menu -> 6, the 🔑 in the tab bar) and the input bar in the web terminal.

login-link is sourced with LOGIN_LINK_NO_MAIN=1 and `tmux` replaced by a shell function
that records its arguments; LOGIN_LINK_CURRENT points at a temp file.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from testlib import ADDON, BIN_DIR

SCRIPT = BIN_DIR / "login-link"
MENU = BIN_DIR / "agent-menu"
WATCHER = BIN_DIR / "login-link-watcher"
BAR = ADDON / "rootfs" / "usr" / "share" / "ttyd" / "input-bar.html"
URL = "https://accounts.google.com/o/oauth2/v2/auth?client_id=x&state=y"
FAKE_TMUX = ('tmux() { case "$1" in display) [ "$4" = "%3" ] && echo %3 ;; '
             'capture-pane) cat "$SCREEN" 2>/dev/null ;; *) printf "TMUX %s\\n" "$*" ;; esac; }; ')


class TestLoginLink(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.current = self.tmp / "current"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pending(self, name="Gemini (Google)", pane="%3", code=""):
        self.current.write_text(f"{name}\t{URL}\t{pane}\t{code}\n")

    def run_bash(self, script, body, stdin=""):
        env = dict(os.environ, LOGIN_LINK_CURRENT=str(self.current), LOGIN_LINK_NO_MAIN="1",
                   AGENT_MENU_NO_MAIN="1", SCREEN=str(self.tmp / "screen"))
        env.pop("TMUX", None)
        return subprocess.run(["bash", "-c", f"source '{script}'\n{FAKE_TMUX}{body}"], env=env, input=stdin,
                              capture_output=True, text=True, timeout=30, check=False)

    # ---- tab bar

    def test_status_shows_key_only_when_a_link_waits(self):
        self.assertEqual(self.run_bash(SCRIPT, "status").stdout, "")
        self.pending()
        self.assertIn("🔑 Inloggen", self.run_bash(SCRIPT, "status").stdout)

    def test_open_tab_without_link_only_shows_a_message(self):
        r = self.run_bash(SCRIPT, "open_tab")
        self.assertIn("TMUX display-message", r.stdout)
        self.assertNotIn("new-window", r.stdout)
        self.pending()
        no_tab = 'tmux() { [ "$1" = select-window ] && return 1; printf "TMUX %s\\n" "$*"; }; '
        r = self.run_bash(SCRIPT, no_tab + "open_tab")
        self.assertIn("new-window -n inloggen", r.stdout)
        self.assertIn(f"LOGIN_LINK_CURRENT={self.current}", r.stdout)

    # ---- the sign-in tab

    def test_link_is_one_osc8_hyperlink(self):
        self.pending()
        r = self.run_bash(SCRIPT, "show", stdin="\n")
        self.assertIn(f"\033]8;;{URL}\033\\▶ Inloggen bij Gemini (Google)\033]8;;\033\\", r.stdout)

    def test_code_goes_to_the_pane_that_asked(self):
        self.pending()
        r = self.run_bash(SCRIPT, "sleep() { :; }; show", stdin=" 4/0AbC-d_e \n")
        self.assertIn("TMUX send-keys -t %3 -l -- 4/0AbC-d_e", r.stdout)
        self.assertIn("TMUX send-keys -t %3 Enter", r.stdout)
        self.assertIn("TMUX select-window -t %3", r.stdout)

    def test_control_characters_are_stripped_from_the_code(self):
        self.pending()
        r = self.run_bash(SCRIPT, "sleep() { :; }; show", stdin="ab\033[2Jc\n")
        self.assertIn("-l -- ab[2Jc", r.stdout)

    def test_closed_tab_is_reported_not_typed_elsewhere(self):
        self.pending(pane="%9")
        r = self.run_bash(SCRIPT, "show", stdin="code\n")
        self.assertNotIn("send-keys", r.stdout)
        self.assertIn("niet meer open", r.stdout)

    def test_device_code_is_shown_without_code_prompt(self):
        self.pending(name="GitHub", code="ABCD-1234")
        r = self.run_bash(SCRIPT, "show", stdin="x")
        self.assertIn("ABCD-1234", r.stdout)
        self.assertNotIn("Code:", r.stdout)

    # ---- menu option 6

    def test_menu_option_6(self):
        r = self.run_bash(MENU, "GEMINI_ENABLED=true draw_menu")
        self.assertIn("6", r.stdout)
        self.pending()
        r = self.run_bash(MENU, "GEMINI_ENABLED=true draw_menu")
        self.assertIn("wacht op inloggen", r.stdout)
        r = self.run_bash(MENU, "export TMUX=/s,1,0; open_window() { echo OPEN \"$@\"; }; run_choice 6")
        self.assertIn("OPEN inloggen /usr/local/bin/login-link", r.stdout)

    # ---- watcher keeps the notification while the agent waits

    def test_watcher_keeps_link_while_visible_and_finishes_after(self):
        self.pending()
        screen = self.tmp / "screen"
        screen.write_text(f"Please visit\n{URL}\nEnter the authorization code:")
        r = self.run_bash(WATCHER, "still_waiting && echo WAITING")
        self.assertIn("WAITING", r.stdout)
        screen.write_text("Gemini CLI ready")
        r = self.run_bash(WATCHER, "still_waiting || echo DONE; dismiss() { echo DISMISS; }; finish_link")
        self.assertIn("DONE", r.stdout)
        self.assertIn("DISMISS", r.stdout)
        self.assertFalse(self.current.exists())


class TestInputBar(unittest.TestCase):
    def test_bar_markup_and_script(self):
        s = BAR.read_text()
        self.assertIn("hag-btn", s)
        self.assertIn("window.term", s)
        self.assertIn("'load'", s, "must be added after ttyd's Preact app renders")
        self.assertNotRegex(s, r"<script[^>]+src=", "no external scripts")

    @unittest.skipUnless(shutil.which("node"), "node is required")
    def test_script_parses(self):
        js = BAR.read_text().split("<script>")[1].split("</script>")[0]
        r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0,'utf8'))"],
                           input=js, capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "node is required")
    def test_key_bar_sends_terminal_sequences(self):
        harness = Path(__file__).parent / "keybar_harness.js"
        def keys(mode):
            r = subprocess.run(["node", str(harness), str(BAR), mode], capture_output=True, text=True,
                               timeout=30, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)
        k = keys("normal")
        self.assertEqual(k["Esc"], "\x1b")
        self.assertEqual(k["⇧Tab"], "\x1b[Z")
        self.assertEqual(k["↑"], "\x1b[A")
        self.assertEqual(k["↓"], "\x1b[B")
        self.assertEqual(k["⏎"], "\r")
        self.assertEqual(k["Ctrl+C"], "\x03")
        self.assertEqual(k["Ctrl+O"], "\x0f")
        self.assertEqual(keys("app")["↑"], "\x1bOA", "application cursor mode uses SS3")

    def test_dockerfile_injects_bar_before_body_end(self):
        d = (ADDON / "Dockerfile").read_text()
        self.assertIn("COPY rootfs/usr/share/ttyd/input-bar.html", d)
        self.assertTrue(re.search(r"replace\('</body>', bar\+'</body>'\)", d))


if __name__ == "__main__":
    unittest.main()
