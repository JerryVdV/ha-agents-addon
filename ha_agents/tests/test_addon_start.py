"""addon-start: the add-on's startup script.

The script is sourced with ADDON_START_NO_MAIN=1 and all paths pointed at a temp dir;
commands that would touch the real system (ttyd, socat, npm, the claude CLI, the stdin
runner) are replaced by shell functions, so these tests run anywhere bash and jq exist.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from testlib import ADDON

SCRIPT = ADDON / "rootfs" / "usr" / "local" / "bin" / "addon-start"


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAddonStart(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.home = self.tmp / "root"
        self.legacy = self.tmp / "legacy"
        self.data.mkdir()
        self.home.mkdir()
        self.options({})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def options(self, opts):
        (self.data / "options.json").write_text(json.dumps(opts))

    def run_bash(self, body, check=True):
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "ADDON_START_NO_MAIN": "1",
            "OPTIONS_FILE": str(self.data / "options.json"),
            "DATA_DIR": str(self.data),
            "LEGACY_DIR": str(self.legacy),
            "HOME_DIR": str(self.home),
            "RUN_DIR": str(self.tmp / "run"),
            "ADDON_CLAUDE_MD": str(self.tmp / "missing-CLAUDE.addon.md"),
            "ADDON_AGENTS_MD": str(ADDON / "AGENTS.addon.md"),
        }
        r = subprocess.run(["bash", "-c", f"source '{SCRIPT}'\n{body}"], env=env,
                           capture_output=True, text=True, timeout=60, check=False)
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def read_json(self, path):
        return json.loads(Path(path).read_text())

    # ------------------------------------------------------------------ JSON safety

    def test_invalid_settings_are_backed_up_and_reset(self):
        f = self.tmp / "settings.json"
        f.write_text('{"permissions": {"allow": [}')
        self.run_bash(f"ensure_json_object '{f}'")
        self.assertEqual(self.read_json(f), {})
        self.assertEqual(len(list(self.tmp.glob("settings.json.invalid.*"))), 1)

    def test_empty_settings_file_counts_as_invalid(self):
        f = self.tmp / "settings.json"
        f.write_text("")
        self.run_bash(f"ensure_json_object '{f}'")
        self.assertEqual(self.read_json(f), {})

    def test_json_edit_leaves_file_untouched_on_error(self):
        f = self.tmp / "x.json"
        f.write_text('{"a": 1}')
        r = self.run_bash(f"json_edit '{f}' '.a | error(\"boom\")' || echo FAILED")
        self.assertIn("FAILED", r.stdout)
        self.assertEqual(self.read_json(f), {"a": 1})
        self.assertEqual(list(self.tmp.glob("x.json.*")), [])

    # ------------------------------------------------------------------ persistence

    def test_legacy_state_is_copied_once_without_npm_global(self):
        (self.legacy / "projects" / "p" / "memory").mkdir(parents=True)
        (self.legacy / "projects" / "p" / "memory" / "MEMORY.md").write_text("old")
        (self.legacy / "npm-global" / "bin").mkdir(parents=True)
        (self.legacy / ".claude.json").write_text('{"x": 1}')
        self.run_bash("migrate_legacy")
        claude = self.data / "claude"
        self.assertEqual((claude / "projects/p/memory/MEMORY.md").read_text(), "old")
        self.assertEqual(self.read_json(claude / ".claude.json"), {"x": 1})
        self.assertFalse((claude / "npm-global").exists())
        # second run must not overwrite newer state
        (claude / "projects/p/memory/MEMORY.md").write_text("new")
        self.run_bash("migrate_legacy")
        self.assertEqual((claude / "projects/p/memory/MEMORY.md").read_text(), "new")
        self.assertTrue((self.legacy / ".claude.json").exists(), "legacy dir must be left alone")

    def test_home_paths_are_symlinked_into_data(self):
        self.run_bash("setup_persistence")
        for path, target in [(".claude", "claude"), (".claude.json", "claude/.claude.json"),
                             (".config/claude-code", "claude/config"), (".config/gh", "gh"),
                             (".config/antigravity", "gemini/antigravity-config"),
                             (".gemini", "gemini")]:
            p = self.home / path
            self.assertTrue(p.is_symlink(), path)
            self.assertEqual(Path(os.readlink(p)), self.data / target)
        self.assertEqual(oct((self.data / "claude").stat().st_mode & 0o777), "0o700")

    # ------------------------------------------------------------------ Claude config

    def test_settings_merge_drops_stale_rules_and_keeps_user_rules(self):
        claude = self.data / "claude"
        claude.mkdir()
        (claude / "settings.json").write_text(json.dumps({
            "permissions": {"allow": ["Glob(/homeassistant/**)", "Read(/config/**)", "Bash(ls:*)"]},
            "mcpServers": {"homeassistant": {"env": {"HASS_TOKEN": "secret"}}},
            "theme": "dark",
        }))
        self.options({"enable_remote_control": True})
        self.run_bash("configure_claude_settings")
        s = self.read_json(claude / "settings.json")
        allow = s["permissions"]["allow"]
        self.assertIn("Bash(ls:*)", allow)
        self.assertIn("Read(/homeassistant/**)", allow)
        self.assertNotIn("Glob(/homeassistant/**)", allow)
        self.assertNotIn("Read(/config/**)", allow)
        self.assertNotIn("secret", json.dumps(s))
        self.assertTrue(s["remoteControlAtStartup"])
        self.assertEqual(s["theme"], "dark")

    def test_mcp_servers_written_without_touching_user_servers(self):
        claude = self.data / "claude"
        claude.mkdir()
        (claude / ".claude.json").write_text(json.dumps({
            "mcpServers": {"mine": {"command": "my-mcp"}, "playwright": {"command": "old"}},
            "projects": {"/homeassistant": {}},
        }))
        self.options({"enable_mcp": True, "enable_playwright_mcp": False})
        self.run_bash("configure_mcp")
        j = self.read_json(claude / ".claude.json")
        self.assertEqual(j["mcpServers"]["mine"], {"command": "my-mcp"})
        self.assertEqual(j["mcpServers"]["homeassistant"]["command"], "hass-mcp")
        self.assertNotIn("playwright", j["mcpServers"])
        self.assertIn("projects", j)

    # ------------------------------------------------------------------ Gemini CLI

    def test_gemini_settings_merged_without_token(self):
        g = self.data / "gemini"
        g.mkdir()
        (g / "settings.json").write_text(json.dumps({
            "ui": {"theme": "Dracula"},
            "context": {"fileName": "MY.md"},
            "mcpServers": {"mine": {"command": "x"}},
        }))
        self.options({"gemini_auth": "api_key", "gemini_approval_mode": "auto_edit", "gemini_model": "gemini-2.5-pro"})
        self.run_bash("export SUPERVISOR_TOKEN=tok-secret HA_TOKEN=tok-secret; configure_gemini")
        st = self.read_json(g / "settings.json")
        self.assertEqual(st["ui"]["theme"], "Dracula")
        self.assertEqual(st["mcpServers"]["mine"], {"command": "x"})
        self.assertEqual(st["mcpServers"]["homeassistant"]["env"]["HA_TOKEN"], "$HA_TOKEN")
        self.assertNotIn("tok-secret", json.dumps(st))
        self.assertEqual(st["security"]["auth"]["selectedType"], "gemini-api-key")
        self.assertEqual(st["general"]["defaultApprovalMode"], "auto_edit")
        self.assertFalse(st["general"]["enableAutoUpdate"])
        self.assertEqual(st["model"]["name"], "gemini-2.5-pro")
        self.assertEqual(sorted(st["context"]["fileName"]), ["AGENTS.md", "GEMINI.md", "MY.md"])
        trust = self.read_json(g / "trustedFolders.json")
        self.assertEqual(trust["/homeassistant"], "TRUST_FOLDER")

    def test_gemini_google_auth_is_default_and_model_kept(self):
        g = self.data / "gemini"
        g.mkdir()
        (g / "settings.json").write_text(json.dumps({"model": {"name": "user-choice"}}))
        self.run_bash("configure_gemini")
        st = self.read_json(g / "settings.json")
        self.assertEqual(st["security"]["auth"]["selectedType"], "oauth-personal")
        self.assertEqual(st["model"]["name"], "user-choice")

    def test_gemini_api_key_is_not_exported_to_the_whole_terminal(self):
        # agent-run gives the key to Gemini only (tests/test_agent_run.py)
        self.options({"gemini_auth": "api_key", "gemini_api_key": "AIza-test-key"})
        r = self.run_bash('unset GEMINI_API_KEY; gemini_env; echo "KEY=${GEMINI_API_KEY:-none} NB=$NO_BROWSER"')
        self.assertIn("KEY=none NB=true", r.stdout)
        self.options({"gemini_auth": "api_key"})
        r = self.run_bash('gemini_env; echo "KEY=${GEMINI_API_KEY:-none}"')
        self.assertIn("KEY=none", r.stdout)
        self.assertIn("gemini_api_key is empty", r.stderr)

    def test_gemini_disabled_skips_configuration(self):
        self.options({"gemini_enabled": False})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("TERMINAL", r.stdout)
        self.assertFalse((self.data / "gemini" / "settings.json").exists())

    def test_api_key_never_written_to_disk(self):
        self.options({"gemini_auth": "api_key", "gemini_api_key": "AIza-secret-key"})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("TERMINAL", r.stdout)
        for p in self.data.rglob("*"):
            if p.is_file() and p.name != "options.json":
                self.assertNotIn("AIza-secret-key", p.read_text(errors="ignore"), str(p))

    # ------------------------------------------------------------------ house rules

    def test_agent_rules_installed_and_user_rules_kept(self):
        self.run_bash("setup_agent_rules")
        agents = self.data / "agents"
        self.assertIn("house rules for every agent", (agents / "AGENTS.md").read_text())
        (agents / "AGENTS.user.md").write_text("Antwoord altijd in het Nederlands.\n")
        self.run_bash("setup_agent_rules")
        self.assertEqual((agents / "AGENTS.user.md").read_text(), "Antwoord altijd in het Nederlands.\n")
        gem = (self.data / "gemini" / "AGENTS.md").read_text()
        self.assertIn("house rules for every agent", gem)
        self.assertIn("Antwoord altijd in het Nederlands.", gem)

    def test_user_rules_seeded_once_from_legacy(self):
        self.legacy.mkdir()
        (self.legacy / "AGENTS.user.md").write_text("legacy rules")
        self.run_bash("setup_agent_rules")
        self.assertEqual((self.data / "agents" / "AGENTS.user.md").read_text(), "legacy rules")
        (self.legacy / "AGENTS.user.md").write_text("changed later")
        self.run_bash("setup_agent_rules")
        self.assertEqual((self.data / "agents" / "AGENTS.user.md").read_text(), "legacy rules")

    def test_claude_md_imports_shared_rules(self):
        text = (ADDON / "CLAUDE.addon.md").read_text()
        self.assertIn("@/data/agents/AGENTS.md", text)
        self.assertIn("@/data/agents/AGENTS.user.md", text)

    # ------------------------------------------------------------------ npm extras

    def test_extra_npm_rejects_flag_like_entries(self):
        self.options({"extra_npm_packages": ["--registry=http://evil", "ok-pkg"]})
        r = self.run_bash("run_npm() { shift; echo NPM-CALLED \"$@\"; }; mkdir -p \"$RUN_DIR\" \"$NPM_EXTRA\"; "
                          "install_extra_npm || echo REJECTED")
        self.assertIn("REJECTED", r.stdout)
        self.assertNotIn("NPM-CALLED", r.stdout)

    def test_extra_npm_installs_once_per_list(self):
        self.options({"extra_npm_packages": ["pkg-a@1.0.0"]})
        body = ("run_npm() { shift; echo NPM-CALLED \"$@\"; }; mkdir -p \"$RUN_DIR\" \"$NPM_EXTRA\"; "
                "install_extra_npm; cat \"$RUN_DIR/extra-npm.log\"; install_extra_npm")
        r = self.run_bash(body)
        self.assertEqual(r.stdout.count("NPM-CALLED"), 1, r.stdout)
        self.assertIn("-- pkg-a@1.0.0", r.stdout)
        self.assertIn("up to date", r.stdout)

    # ------------------------------------------------------------------ whole startup

    def stubbed_main(self, extra=""):
        return self.run_bash(
            "cli_version() { echo \"${CLI_VERSION:-}\"; }; prune_stale_cli() { :; }; "
            "background_jobs() { echo BACKGROUND \"$1\"; }; start_ingress_front() { echo FRONT; }; "
            "start_stdin_runner() { :; }; start_login_link_watcher() { :; }; start_terminal_input() { :; }; start_remote_control_server() { echo RCSERVER; }; "
            "start_terminal() { echo \"TERMINAL wd=$1 cmd=$2\"; exit 0; }; "
            f"{extra}\nmain", check=False)

    def test_terminal_starts_even_with_broken_json_and_dead_cli(self):
        claude = self.data / "claude"
        claude.mkdir()
        (claude / "settings.json").write_text("{broken")
        (claude / ".claude.json").write_text("not json")
        self.options({"enable_playwright_mcp": True, "auto_launch_claude": "continue",
                      "enable_remote_control": True, "remote_control_server": True})
        r = self.stubbed_main()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("TERMINAL", r.stdout)
        self.assertIn("BACKGROUND false", r.stdout)
        # Claude not installed yet: auto-launch still opens (its tab waits for the download);
        # the Remote Control server is deferred to the background install
        self.assertIn("-n claude", r.stdout)
        self.assertIn("agent-launch", r.stdout)
        self.assertNotIn("RCSERVER", r.stdout)
        self.assertIn("starts once Claude Code is installed", r.stdout)

    def test_terminal_starts_when_a_step_fails(self):
        r = self.stubbed_main("configure_mcp() { return 1; }; setup_persistence() { return 7; }")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("TERMINAL", r.stdout)
        self.assertIn("step 'mcp servers' failed", r.stderr)

    def test_auto_launch_and_working_directory(self):
        wd = self.tmp / "work"
        wd.mkdir()
        self.options({"auto_launch_claude": "new", "working_directory": str(wd)})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn(f"TERMINAL wd={wd} cmd=tmux new-session -A -s claude -n claude -c {wd} /usr/local/bin/agent-launch", r.stdout)
        self.assertIn("BACKGROUND true", r.stdout)

    def test_shell_command_variants(self):
        r = self.run_bash('for a in "true off false" "true off true" "false new false" "false off true" "false off false"; do '
                          'set -- $a; echo "[$(shell_command $1 $2 /w $3)]"; done')
        self.assertEqual(r.stdout.split(), [
            "[tmux", "new-session", "-A", "-s", "claude", "-n", "shell", "-c", "/w]",
            "[tmux", "new-session", "-A", "-s", "claude", "-n", "shell", "-c", "/w", "/usr/local/bin/agent-launch]",
            "[/usr/local/bin/agent-launch]",
            "[/usr/local/bin/agent-launch]",
            "[bash", "--login]"])

    def test_menu_is_default_and_auto_launch_wins(self):
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("cmd=tmux new-session -A -s claude -n menu -c /homeassistant /usr/local/bin/agent-menu", r.stdout)
        self.options({"start_menu": False})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("cmd=tmux new-session -A -s claude -n shell -c /homeassistant\n", r.stdout + "\n")
        self.options({"auto_launch_claude": "new"})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("/usr/local/bin/agent-launch", r.stdout)
        self.assertNotIn("agent-menu", r.stdout)

    def test_gemini_auto_launch_exported(self):
        self.options({"auto_launch_gemini": True, "gemini_enabled": True})
        r = self.stubbed_main('export CLI_VERSION=2.5.0; start_terminal() { echo "G=$AUTO_LAUNCH_GEMINI C=$AUTO_LAUNCH_CLAUDE cmd=$2"; exit 0; }')
        self.assertIn("G=true C=off cmd=tmux new-session -A -s claude -n menu -c /homeassistant /usr/local/bin/agent-launch", r.stdout)

    def test_missing_working_directory_falls_back(self):
        self.options({"working_directory": "/does/not/exist"})
        r = self.stubbed_main("export CLI_VERSION=2.5.0")
        self.assertIn("TERMINAL wd=/homeassistant", r.stdout)

    def test_no_token_written_to_disk(self):
        r = self.stubbed_main("export SUPERVISOR_TOKEN=tok-123-secret CLI_VERSION=2.5.0")
        self.assertIn("TERMINAL", r.stdout)
        for p in self.data.rglob("*"):
            if p.is_file():
                self.assertNotIn("tok-123-secret", p.read_text(errors="ignore"), str(p))


if __name__ == "__main__":
    unittest.main()
