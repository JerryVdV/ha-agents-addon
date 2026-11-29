"""terminal-input: text from HA events is typed into the terminal's tmux session.

The script is sourced with TERMINAL_INPUT_NO_MAIN=1 and `tmux` is replaced by a shell
function that records its arguments, so no tmux server is needed.
"""
import json
import os
import shutil
import subprocess
import unittest

from testlib import BIN_DIR

SCRIPT = BIN_DIR / "terminal-input"
# Fake tmux: records send-keys; pane %7 and windows claude/gemini exist in session claude.
FAKE_TMUX = ('tmux() { case "$1" in '
             'display) [ "$4" = "%7" ] && echo claude ;; '
             'list-windows) printf "claude\\ngemini\\n" ;; '
             '*) printf "TMUX %s\\n" "$*" ;; esac; }; ')


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestTerminalInput(unittest.TestCase):
    def run_bash(self, body):
        env = dict(os.environ, TERMINAL_INPUT_NO_MAIN="1")
        return subprocess.run(["bash", "-c", f"source '{SCRIPT}'\n{FAKE_TMUX}{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def handle(self, event):
        return self.run_bash(f"handle_event {json.dumps(json.dumps(event))}")

    def test_push_reply_is_typed_with_enter(self):
        r = self.handle({"event_type": "mobile_app_notification_action",
                         "data": {"action": "HA_AGENTS_CODE", "reply_text": " 4/0AbCd-xyz "}})
        self.assertIn("TMUX send-keys -t claude: -l -- 4/0AbCd-xyz", r.stdout)
        self.assertIn("TMUX send-keys -t claude: Enter", r.stdout)

    def test_push_reply_goes_to_the_pane_that_showed_the_link(self):
        r = self.handle({"event_type": "mobile_app_notification_action",
                         "data": {"action": "HA_AGENTS_CODE_7", "reply_text": "4/0Gem"}})
        self.assertIn("TMUX send-keys -t %7 -l -- 4/0Gem", r.stdout)
        self.assertIn("TMUX send-keys -t %7 Enter", r.stdout)

    def test_unknown_pane_falls_back_to_active_tab(self):
        r = self.handle({"event_type": "mobile_app_notification_action",
                         "data": {"action": "HA_AGENTS_CODE_99", "reply_text": "x"}})
        self.assertIn("TMUX send-keys -t claude: -l -- x", r.stdout)

    def test_type_text_event_with_tab_target(self):
        r = self.handle({"event_type": "ha_agents_type_text", "data": {"text": "ja", "target": "gemini"}})
        self.assertIn("TMUX send-keys -t claude:=gemini -l -- ja", r.stdout)
        r = self.handle({"event_type": "ha_agents_type_text", "data": {"text": "ja", "target": "x; rm -rf /"}})
        self.assertIn("TMUX send-keys -t claude: -l -- ja", r.stdout)

    def test_other_notification_actions_are_ignored(self):
        r = self.handle({"event_type": "mobile_app_notification_action",
                         "data": {"action": "ALARM_OFF", "reply_text": "rm -rf /"}})
        self.assertNotIn("send-keys", r.stdout)

    def test_type_text_event_without_enter(self):
        r = self.handle({"event_type": "ha_agents_type_text", "data": {"text": "yes", "enter": False}})
        self.assertIn("TMUX send-keys -t claude: -l -- yes", r.stdout)
        self.assertNotIn("Enter", r.stdout)

    def test_control_characters_and_newlines_are_removed(self):
        r = self.run_bash('clean_text "$(printf \'ab\\033[2Jc\\nrm -rf /\\x03\')"; echo')
        self.assertEqual(r.stdout.strip(), "ab[2Jc rm -rf /")
        self.assertNotIn("\x1b", r.stdout)

    def test_text_is_capped(self):
        r = self.run_bash('clean_text "$(printf "a%.0s" $(seq 1 2000))" | wc -c')
        self.assertEqual(r.stdout.strip(), "512")

    def test_empty_text_is_not_typed(self):
        r = self.handle({"event_type": "ha_agents_type_text", "data": {"text": "  "}})
        self.assertNotIn("send-keys", r.stdout)
        self.assertIn("empty text ignored", r.stderr)


if __name__ == "__main__":
    unittest.main()
