"""agent-launch: tabs for the auto-launched agents, waiting while one is still downloading."""
import os
import subprocess
import unittest

from testlib import BIN_DIR

LAUNCH = BIN_DIR / "agent-launch"


class TestAgentLaunch(unittest.TestCase):
    def run_launch(self, body, **env_extra):
        env = dict(os.environ, AGENT_LAUNCH_NO_MAIN="1", **env_extra)
        for k in ("TMUX", "AUTO_LAUNCH_CLAUDE", "AUTO_LAUNCH_GEMINI", "AUTO_LAUNCH_AGY",
                  "AUTO_LAUNCH_ARGS", "START_MENU", "CLAUDE_FLAGS", "AGY_LAUNCH_ARGS", "AGY_FLAGS",
                  "AUTO_LAUNCH_CODEX", "AUTO_LAUNCH_LOCAL"):
            env.pop(k, None)   # the add-on's own environment sets these
        stubs = ('tmux() { [ "$1" = list-windows ] && { printf "%s\\n" ${HAVE:-}; return 0; }; echo "TMUX $*"; }; '
                 'claude() { echo "CLAUDE $*"; }; agy() { echo AGY; }; gemini() { echo GEMINI; }; agent-run() { "$@"; }; '
                 'exec() { echo "EXEC $*"; exit 0; }; clear() { :; }; ')
        return subprocess.run(["/bin/bash", "-c", f"source '{LAUNCH}'\n{stubs}{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_tabs_for_agy_and_gemini_then_claude_here(self):
        r = self.run_launch("export TMUX=/s,1,0 AUTO_LAUNCH_AGY=true AUTO_LAUNCH_GEMINI=true "
                            "AUTO_LAUNCH_CLAUDE=continue AUTO_LAUNCH_ARGS=--continue; main")
        self.assertIn("TMUX new-window -d -n agy /usr/local/bin/agent-launch --run agy Antigravity agy", r.stdout)
        self.assertIn("TMUX new-window -d -n gemini", r.stdout)
        self.assertIn("CLAUDE --continue", r.stdout)

    def test_agy_tab_gets_launch_args(self):
        r = self.run_launch("export TMUX=/s,1,0 AUTO_LAUNCH_AGY=true "
                            "AGY_LAUNCH_ARGS='--continue --remote-control'; main")
        self.assertIn("--run agy Antigravity agy --continue --remote-control", r.stdout)

    def test_existing_tab_is_not_opened_twice(self):
        r = self.run_launch("export TMUX=/s,1,0 AUTO_LAUNCH_AGY=true HAVE=agy; main")
        self.assertNotIn("new-window", r.stdout)

    def test_without_claude_the_window_becomes_the_menu(self):
        r = self.run_launch("export TMUX=/s,1,0 AUTO_LAUNCH_AGY=true START_MENU=true; main")
        self.assertIn("EXEC /usr/local/bin/agent-menu", r.stdout)

    def test_waits_while_the_agent_downloads(self):
        r = self.run_launch("sleep() { :; }; WAIT_SECONDS=4; PATH=/nonexistent; "
                            "wait_for not-downloaded-yet Antigravity; echo rc=$?")
        self.assertIn("is still downloading", r.stdout)
        self.assertIn("rc=1", r.stdout)

    def test_run_in_tab_runs_the_agent(self):
        r = self.run_launch("run_in_tab agy Antigravity agy")
        self.assertIn("AGY", r.stdout)
        self.assertIn("EXEC bash --login", r.stdout)


if __name__ == "__main__":
    unittest.main()
