"""0.9.0: agents only take disk space when switched on, the Claude update channel, the
task runner as an opt-in, and a graceful stop.

addon-start is sourced with ADDON_START_NO_MAIN=1; npm and the CLIs are shell functions.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from testlib import BIN_DIR

START = BIN_DIR / "addon-start"


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAgentOptions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.options({})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def npm_log(self):
        p = self.tmp / "npm.log"
        return p.read_text() if p.exists() else ""

    def options(self, opts):
        (self.data / "options.json").write_text(json.dumps(opts))

    def run_bash(self, body):
        env = dict(os.environ, ADDON_START_NO_MAIN="1", OPTIONS_FILE=str(self.data / "options.json"),
                   DATA_DIR=str(self.data), HOME_DIR=str(self.tmp / "root"), RUN_DIR=str(self.tmp / "run"),
                   GEMINI_PIN_FILE=str(self.tmp / "pin"), NPMLOG=str(self.tmp / "npm.log"))
        return subprocess.run(["bash", "-c", f"source '{START}'\n{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    # ---- update channel, never downgrade

    def test_claude_follows_the_dist_tag(self):
        r = self.run_bash('cli_version() { echo 2.1.300; }; '
                          'run_npm() { shift; echo "NPM $*" >> \"$NPMLOG\"; [ "$1" = view ] && echo 2.1.326; return 0; }; '
                          'update_cli @anthropic-ai/claude-code claude auto_update_claude stable')
        self.assertIn("NPM view @anthropic-ai/claude-code@stable version", self.npm_log())
        self.assertIn("NPM install -g --no-fund --no-audit @anthropic-ai/claude-code@2.1.326", self.npm_log())

    def test_never_downgrades_to_an_older_stable(self):
        r = self.run_bash('cli_version() { echo 2.1.332; }; '
                          'run_npm() { shift; echo "NPM $*" >> \"$NPMLOG\"; [ "$1" = view ] && echo 2.1.326; return 0; }; '
                          'update_cli @anthropic-ai/claude-code claude auto_update_claude stable')
        self.assertIn("up to date", r.stdout)
        self.assertNotIn("NPM install", self.npm_log())

    def test_channel_option_reaches_the_update(self):
        self.options({"claude_update_channel": "latest"})
        r = self.run_bash('has_avx() { return 0; }; update_cli() { echo "UPDATE $*"; }; install_extra_npm() { :; }; '
                          'install_antigravity() { :; }; remove_gemini() { :; }; background_jobs true; wait')
        self.assertIn("UPDATE @anthropic-ai/claude-code claude auto_update_claude latest", r.stdout)

    # ---- Gemini: installed when on, removed when off

    def test_gemini_installed_at_pinned_version_when_on(self):
        (self.tmp / "pin").write_text("0.71.1\n")
        r = self.run_bash('cli_version() { echo 0.71.1; }; run_npm() { shift; echo "NPM $*" >> \"$NPMLOG\"; }; install_gemini')
        self.assertIn("NPM install -g --no-fund --no-audit @google/gemini-cli@0.71.1", self.npm_log())

    def test_gemini_removed_when_off_but_settings_kept(self):
        npm = self.data / "npm-cli"
        (npm / "bin").mkdir(parents=True)
        (npm / "bin" / "gemini").write_text("x")
        (self.data / "gemini").mkdir()
        (self.data / "gemini" / "settings.json").write_text("{}")
        r = self.run_bash('run_npm() { shift; echo "NPM $*" >> \"$NPMLOG\"; return 1; }; remove_gemini')
        self.assertIn("NPM uninstall -g @google/gemini-cli", self.npm_log())
        self.assertFalse((npm / "bin" / "gemini").exists())
        self.assertTrue((self.data / "gemini" / "settings.json").exists())

    def test_background_jobs_follow_the_switches(self):
        self.options({"gemini_enabled": False, "antigravity_enabled": False})
        stubs = ('has_avx() { return 0; }; update_cli() { :; }; install_extra_npm() { :; }; '
                 'install_gemini() { echo INSTALL_GEMINI; }; remove_gemini() { echo REMOVE_GEMINI; }; '
                 'install_antigravity() { echo INSTALL_AGY; }; remove_antigravity() { echo REMOVE_AGY; }; ')
        r = self.run_bash(stubs + "background_jobs true; wait")
        self.assertIn("REMOVE_GEMINI", r.stdout)
        self.assertIn("REMOVE_AGY", r.stdout)
        self.options({"gemini_enabled": True})
        r = self.run_bash(stubs + "background_jobs true; wait")
        self.assertIn("INSTALL_GEMINI", r.stdout)
        self.assertIn("INSTALL_AGY", r.stdout)   # Antigravity defaults to on

    def test_gemini_is_off_by_default(self):
        r = self.run_bash('echo "G=$(opt_bool gemini_enabled false) A=$(opt_bool antigravity_enabled true)"')
        self.assertIn("G=false A=true", r.stdout)

    def test_antigravity_binary_removed_when_off(self):
        agy = self.data / "agy" / "bin"
        agy.mkdir(parents=True)
        (agy / "agy").write_text("x")
        self.run_bash("remove_antigravity")
        self.assertFalse((agy / "agy").exists())

    # ---- Claude Code: downloaded on first start (0.10.0)

    def test_claude_installed_from_the_channel_on_first_start(self):
        self.options({"claude_update_channel": "stable"})
        npm = self.data / "npm-cli" / "bin"
        r = self.run_bash('has_avx() { return 0; }; '
                          f'cli_version() {{ [ "$1" = "{npm}/claude" ] && echo 2.1.326; }}; '
                          'run_npm() { shift; echo "NPM $*" >> "$NPMLOG"; }; install_claude')
        self.assertIn("NPM install -g --no-fund --no-audit @anthropic-ai/claude-code@stable", self.npm_log())
        self.assertIn("Claude Code 2.1.326 installed", r.stdout)

    def test_claude_not_reinstalled_when_present(self):
        self.run_bash('cli_version() { echo 2.1.332; }; run_npm() { shift; echo "NPM $*" >> "$NPMLOG"; }; install_claude')
        self.assertEqual(self.npm_log(), "")

    def test_claude_without_avx_uses_the_fallback_search(self):
        r = self.run_bash('has_avx() { return 1; }; cli_version() { :; }; claude_fallback() { echo FALLBACK; }; install_claude')
        self.assertIn("FALLBACK", r.stdout)

    def test_claude_removed_when_off(self):
        npm = self.data / "npm-cli" / "bin"
        npm.mkdir(parents=True)
        (npm / "claude").write_text("x")
        self.options({"claude_enabled": False})
        r = self.run_bash('run_npm() { return 1; }; has_avx() { return 0; }; install_extra_npm() { :; }; '
                          'remove_gemini() { :; }; install_antigravity() { :; }; background_jobs false; wait')
        self.assertIn("Claude Code removed", r.stdout)
        self.assertFalse((npm / "claude").exists())

    def test_remote_control_server_starts_after_first_install(self):
        r = self.run_bash('install_claude() { echo INSTALL; }; cli_version() { echo 2.1.326; }; '
                          'start_remote_control_server() { echo "RC $1"; }; install_extra_npm() { :; }; '
                          'remove_gemini() { :; }; install_antigravity() { :; }; background_jobs false true /w; wait')
        self.assertLess(r.stdout.index("INSTALL"), r.stdout.index("RC /w"))

    def test_claude_duplicate_binary_is_pruned(self):
        pkg = self.data / "npm-cli" / "lib" / "node_modules" / "@anthropic-ai" / "claude-code"
        (pkg / "bin").mkdir(parents=True)
        (pkg / "bin" / "claude.exe").write_text("binary")
        dup = pkg / "node_modules" / "@anthropic-ai" / "claude-code-linux-arm64-musl"
        dup.mkdir(parents=True)
        (dup / "claude").write_text("binary")
        r = self.run_bash('cli_version() { echo 2.1.326; }; prune_claude_duplicate')
        self.assertFalse(dup.exists())
        self.assertTrue((pkg / "bin" / "claude.exe").exists())
        self.assertIn("duplicate copy", r.stdout)

    def test_duplicate_kept_when_the_copy_does_not_run(self):
        pkg = self.data / "npm-cli" / "lib" / "node_modules" / "@anthropic-ai" / "claude-code"
        (pkg / "bin").mkdir(parents=True)
        (pkg / "bin" / "claude.exe").write_text("binary")
        dup = pkg / "node_modules" / "@anthropic-ai" / "claude-code-linux-arm64-musl"
        dup.mkdir(parents=True)
        self.run_bash('cli_version() { :; }; prune_claude_duplicate')
        self.assertTrue(dup.exists())

    # ---- graceful stop

    def test_graceful_stop_hangs_up_agents_then_stops_terminal(self):
        r = self.run_bash('tmux() { case "$1" in list-panes) printf "111\\n222\\n" ;; *) echo "TMUX $*" ;; esac; }; '
                          'kill() { echo "KILL $*"; }; sleep() { echo "SLEEP $*"; }; TTYD_PID=999; graceful_stop')
        out = r.stdout
        self.assertIn("KILL -HUP 111", out)
        self.assertIn("KILL -HUP 222", out)
        self.assertLess(out.index("KILL -HUP 222"), out.index("SLEEP"))
        self.assertLess(out.index("SLEEP"), out.index("TMUX kill-server"))
        self.assertIn("KILL -TERM 999", out)


if __name__ == "__main__":
    unittest.main()
