"""agent-menu: one key starts an agent; unknown keys are refused."""
import os
import subprocess
import unittest

from testlib import BIN_DIR

MENU = BIN_DIR / "agent-menu"
STUBS = ('clear() { :; }; claude() { echo "CLAUDE $*"; }; gemini() { echo "GEMINI $*"; }; '
         'bash() { echo "SHELL $*"; }; agent-run() { "$@"; }; ')


class TestAgentMenu(unittest.TestCase):
    def run_menu(self, body, gemini="true"):
        env = dict(os.environ, AGENT_MENU_NO_MAIN="1", GEMINI_ENABLED=gemini, CLAUDE_FLAGS="--remote-control")
        env.pop("TMUX", None)   # inline mode unless a test sets TMUX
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

    def test_menu_hides_claude_when_disabled(self):
        env_body = "CLAUDE_ENABLED=false; draw_menu; run_choice 1; echo rc=$?"
        r = self.run_menu(env_body)
        self.assertNotIn("Claude Code", r.stdout)
        self.assertIn("rc=1", r.stdout)

    def test_menu_hides_gemini_when_disabled(self):
        r = self.run_menu("draw_menu", gemini="false")
        self.assertNotIn("Gemini", r.stdout)
        self.assertIn("Claude Code", r.stdout)

    def test_loop_returns_to_menu_after_an_agent_exits(self):
        # When input ends the menu execs a real login shell, which exits at once here.
        r = self.run_menu("main < <(printf '1x')")
        self.assertEqual(r.stdout.count("choose an agent"), 3, r.stdout)   # start, after claude, after x
        self.assertIn("CLAUDE", r.stdout)


    # ---- inside tmux: each agent gets its own window (tab) and keeps running

    TMUX_STUB = ('tmux() { echo "TMUX $*"; [ "$1" = select-window ] && [ -n "${HAVE:-}" ] '
                 '&& [[ "$*" == *":=$HAVE"* ]]; }; ')

    def run_tmux(self, body, have=""):
        return self.run_menu(f"export TMUX=/tmp/sock,1,0 HAVE={have}; {self.TMUX_STUB}{body}")

    def test_tmux_opens_a_named_window_per_agent(self):
        r = self.run_tmux("run_choice 1; run_choice 3; run_choice 5")
        self.assertIn("TMUX new-window -n claude", r.stdout)
        self.assertIn("claude --remote-control", r.stdout)
        self.assertIn("TMUX new-window -n gemini", r.stdout)
        self.assertIn("TMUX new-window -n shell", r.stdout)
        self.assertNotIn("CLAUDE ", r.stdout)   # not run inline
        # targets are window names in the current session, never the session "claude"
        self.assertIn("select-window -t :=claude", r.stdout)
        self.assertNotIn("-t =claude", r.stdout)

    def test_tmux_jumps_to_a_running_agent_instead_of_starting_another(self):
        r = self.run_tmux("run_choice 2", have="claude")
        self.assertIn("TMUX select-window -t :=claude", r.stdout)
        self.assertNotIn("new-window", r.stdout)

    def test_tmux_resume_choices_start_with_resume_flags(self):
        r = self.run_tmux("run_choice 2; run_choice 4")
        self.assertIn("claude --continue --remote-control", r.stdout)
        self.assertIn("gemini --resume latest", r.stdout)

    def test_menu_text_explains_tabs_in_tmux(self):
        r = self.run_tmux("draw_menu")
        self.assertIn("own tab", r.stdout)


if __name__ == "__main__":
    unittest.main()
