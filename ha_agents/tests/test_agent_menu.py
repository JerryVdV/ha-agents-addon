"""agent-menu: one key starts an agent; unknown keys are refused."""
import os
import subprocess
import unittest

from testlib import BIN_DIR

MENU = BIN_DIR / "agent-menu"
STUBS = ('clear() { :; }; claude() { echo "CLAUDE $*"; }; gemini() { echo "GEMINI $*"; }; '
         'bash() { echo "SHELL $*"; }; ')


class TestAgentMenu(unittest.TestCase):
    def run_menu(self, body, gemini="true"):
        env = dict(os.environ, AGENT_MENU_NO_MAIN="1", GEMINI_ENABLED=gemini, CLAUDE_FLAGS="--remote-control")
        return subprocess.run(["/bin/bash", "-c", f"source '{MENU}'\n{STUBS}{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_choices(self):
        r = self.run_menu("for k in 1 2 3 4 5; do run_choice $k; done")
        self.assertIn("CLAUDE --remote-control", r.stdout)
        self.assertIn("CLAUDE --continue --remote-control", r.stdout)
        self.assertIn("GEMINI \n", r.stdout)
        self.assertIn("GEMINI --resume latest", r.stdout)
        self.assertIn("SHELL --login", r.stdout)

    def test_unknown_key_and_disabled_gemini(self):
        r = self.run_menu("run_choice x; echo rc=$?; run_choice 3; echo rc=$?; run_choice 4; echo rc=$?", gemini="false")
        self.assertEqual(r.stdout.count("rc=1"), 3, r.stdout)
        self.assertNotIn("GEMINI", r.stdout)

    def test_menu_hides_gemini_when_disabled(self):
        r = self.run_menu("draw_menu", gemini="false")
        self.assertNotIn("Gemini", r.stdout)
        self.assertIn("Claude Code", r.stdout)

    def test_loop_returns_to_menu_after_an_agent_exits(self):
        # When input ends the menu execs a real login shell, which exits at once here.
        r = self.run_menu("main < <(printf '1x')")
        self.assertEqual(r.stdout.count("kies een agent"), 3, r.stdout)   # start, after claude, after x
        self.assertIn("CLAUDE", r.stdout)


if __name__ == "__main__":
    unittest.main()
