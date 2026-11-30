"""Antigravity CLI (agy): runtime installer, configuration at startup, menu entries.

agy-install is sourced with AGY_INSTALL_NO_MAIN=1 and `curl`/`uname`/`ldd` replaced by shell
functions, so no network and no Google binary are needed. The real download and
`agy --version` on Alpine (musl) run in CI (.github/workflows/tests.yml, job agy-smoke).
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from testlib import BIN_DIR

INSTALL = BIN_DIR / "agy-install"
START = BIN_DIR / "addon-start"
MENU = BIN_DIR / "agent-menu"


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAgyInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bash(self, body):
        env = dict(os.environ, AGY_INSTALL_NO_MAIN="1", AGY_DIR=str(self.tmp / "agy"))
        return subprocess.run(["bash", "-c", f"source '{INSTALL}'\n{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_platform_detection(self):
        r = self.run_bash('uname() { [ "$1" = -s ] && echo Linux || echo aarch64; }; '
                          'ldd() { echo "musl libc (aarch64)"; }; platform')
        self.assertEqual(r.stdout.strip(), "linux_arm64_musl")
        r = self.run_bash('uname() { [ "$1" = -s ] && echo Linux || echo x86_64; }; '
                          'ldd() { echo "linux-vdso.so.1"; }; platform')
        self.assertIn(r.stdout.strip(), ("linux_amd64", "linux_amd64_musl"))  # musl if the test host is Alpine
        r = self.run_bash('uname() { [ "$1" = -s ] && echo Linux || echo mips; }; platform')
        self.assertNotEqual(r.returncode, 0)

    def manifest_curl(self, manifest, payload=b"binary"):
        (self.tmp / "payload").write_bytes(payload)
        (self.tmp / "manifest.json").write_text(json.dumps(manifest))
        return ('curl() { local out=""; while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done; '
                f'if [ -n "$out" ]; then cp "{self.tmp}/payload" "$out"; else cat "{self.tmp}/manifest.json"; fi; }}; ')

    def test_refuses_download_from_unexpected_host(self):
        body = self.manifest_curl({"url": "https://evil.example/agy.tar.gz", "sha512": "a" * 128})
        r = self.run_bash(body + "install_agy; echo rc=$?")
        self.assertIn("unexpected download URL", r.stderr)
        self.assertFalse((self.tmp / "agy" / "bin" / "agy").exists())

    def test_refuses_missing_checksum(self):
        body = self.manifest_curl({"url": "https://storage.googleapis.com/x/agy.tar.gz", "sha512": ""})
        r = self.run_bash(body + "install_agy; echo rc=$?")
        self.assertIn("no valid SHA-512", r.stderr)

    def test_checksum_mismatch_installs_nothing(self):
        body = self.manifest_curl({"url": "https://storage.googleapis.com/x/agy", "sha512": "0" * 128}, b"tampered")
        r = self.run_bash(body + "install_agy; echo rc=$?")
        self.assertIn("checksum mismatch", r.stderr)
        self.assertFalse((self.tmp / "agy" / "bin" / "agy").exists())
        self.assertEqual(list((self.tmp / "agy").glob(".download.*")), [], "temp dir cleaned up")

    def test_matching_checksum_is_accepted(self):
        payload = b"#!/bin/sh\necho 'agy 9.9.9'\n"
        sha = hashlib.sha512(payload).hexdigest()
        body = self.manifest_curl({"url": "https://storage.googleapis.com/x/agy", "sha512": sha}, payload)
        r = self.run_bash(body + "install_agy; echo rc=$?")
        self.assertNotIn("checksum mismatch", r.stderr)
        # Whether it then runs depends on exec rights for the temp dir (AppArmor forbids it in the
        # add-on container); either it is installed, or it is reported as not runnable.
        installed = (self.tmp / "agy" / "bin" / "agy").exists()
        self.assertTrue(installed or "does not run" in r.stderr, r.stdout + r.stderr)


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAgyConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        (self.data / "gemini").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def configure(self, opts):
        (self.data / "options.json").write_text(json.dumps(opts))
        env = dict(os.environ, ADDON_START_NO_MAIN="1", OPTIONS_FILE=str(self.data / "options.json"),
                   DATA_DIR=str(self.data), HOME_DIR=str(self.tmp / "root"), RUN_DIR=str(self.tmp / "run"))
        r = subprocess.run(["bash", "-c", f"source '{START}'\nconfigure_antigravity"], env=env,
                           capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mcp_and_default_permission(self):
        g = self.data / "gemini"
        (g / "config").mkdir()
        (g / "config" / "mcp_config.json").write_text(json.dumps({"mcpServers": {"mine": {"command": "x"}}}))
        self.configure({"enable_mcp": True})
        servers = json.loads((g / "config" / "mcp_config.json").read_text())["mcpServers"]
        self.assertEqual(servers["mine"], {"command": "x"})
        self.assertEqual(servers["homeassistant"]["command"], "hass-mcp")
        self.assertNotIn("TOKEN", json.dumps(servers).upper().replace("HA_TOKEN", ""))
        settings = json.loads((g / "antigravity-cli" / "settings.json").read_text())
        self.assertEqual(settings["toolPermission"], "request-review")

    def test_owner_permission_choice_is_kept(self):
        g = self.data / "gemini" / "antigravity-cli"
        g.mkdir()
        (g / "settings.json").write_text(json.dumps({"toolPermission": "proceed-in-sandbox"}))
        self.configure({"enable_mcp": False})
        self.assertEqual(json.loads((g / "settings.json").read_text())["toolPermission"], "proceed-in-sandbox")
        servers = json.loads((self.data / "gemini" / "config" / "mcp_config.json").read_text())["mcpServers"]
        self.assertNotIn("homeassistant", servers)


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAgyRemoteControl(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "data").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_start(self, opts, body):
        (self.tmp / "data" / "options.json").write_text(json.dumps(opts))
        env = dict(os.environ, ADDON_START_NO_MAIN="1", OPTIONS_FILE=str(self.tmp / "data" / "options.json"),
                   DATA_DIR=str(self.tmp / "data"), HOME_DIR=str(self.tmp / "root"), RUN_DIR=str(self.tmp / "run"))
        for k in ("AUTO_LAUNCH_AGY", "AGY_FLAGS", "AGY_LAUNCH_ARGS", "TMUX"):
            env.pop(k, None)
        return subprocess.run(["bash", "-c", f"source '{START}'\n{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    MAIN_STUBS = ('cli_version() { echo 2.5.0; }; background_jobs() { :; }; start_ingress_front() { :; }; '
                  'start_login_link_watcher() { :; }; start_terminal_input() { :; }; '
                  'start_terminal() { echo "CMD=$2 AGY=$AUTO_LAUNCH_AGY ARGS=$AGY_LAUNCH_ARGS FLAGS=$AGY_FLAGS"; exit 0; }; main')

    def test_session_mode_opens_and_resumes_with_remote_control(self):
        r = self.run_start({"antigravity_remote_control": "session"}, self.MAIN_STUBS)
        self.assertIn("AGY=true ARGS=--continue --remote-control FLAGS=--remote-control", r.stdout)
        self.assertIn("agent-launch", r.stdout)

    def test_server_mode_also_resumes_the_tab_with_remote_control(self):
        r = self.run_start({"antigravity_remote_control": "server"}, self.MAIN_STUBS)
        self.assertIn("AGY=true ARGS=--continue --remote-control FLAGS=--remote-control", r.stdout)

    def test_off_by_default(self):
        r = self.run_start({}, self.MAIN_STUBS)
        self.assertIn("AGY=false ARGS= FLAGS=", r.stdout)

    def test_server_watchdog_starts_daemon_when_inactive(self):
        body = ('agy_cmd() { shift; echo "AGY $*" >> "$LOG"; [ "$2" = status ] && echo "Daemon status: inactive"; return 0; }; '
                'sleep() { exit 0; }; agy_rc_server')
        log = self.tmp / "agy.log"
        r = self.run_start({"antigravity_instance_name": "Green"}, f'LOG="{log}"; ' + body)
        self.assertIn("AGY remote-control start --name Green", log.read_text())
        self.assertIn("running as \"Green\"", r.stdout)

    def test_server_watchdog_leaves_a_running_daemon_alone(self):
        log = self.tmp / "agy.log"
        body = ('agy_cmd() { shift; echo "AGY $*" >> "$LOG"; echo "Daemon status: active (background process, PID 1)"; }; '
                'sleep() { exit 0; }; agy_rc_server')
        self.run_start({}, f'LOG="{log}"; ' + body)
        self.assertNotIn("start", log.read_text())

    def test_invalid_instance_name_falls_back(self):
        log = self.tmp / "agy.log"
        body = ('agy_cmd() { shift; echo "AGY $*" >> "$LOG"; echo inactive; }; sleep() { exit 0; }; agy_rc_server')
        r = self.run_start({"antigravity_instance_name": "x; rm -rf /"}, f'LOG="{log}"; ' + body)
        self.assertIn("--name HomeAssistant", log.read_text())
        self.assertIn("invalid characters", r.stderr)


class TestAgyMenu(unittest.TestCase):
    def run_menu(self, body, agy="true"):
        env = dict(os.environ, AGENT_MENU_NO_MAIN="1", AGY_ENABLED=agy, GEMINI_ENABLED="true")
        for k in ("TMUX", "AGY_FLAGS"):   # the add-on's own environment sets these
            env.pop(k, None)
        return subprocess.run(["bash", "-c", f"source '{MENU}'\nclear() {{ :; }}; sleep() {{ :; }}; {body}"],
                              env=env, capture_output=True, text=True, timeout=30, check=False)

    def test_menu_lists_antigravity_and_hides_it_when_disabled(self):
        self.assertIn("Antigravity", self.run_menu("draw_menu").stdout)
        self.assertNotIn("Antigravity", self.run_menu("draw_menu", agy="false").stdout)
        r = self.run_menu("run_choice 7; echo rc=$?", agy="false")
        self.assertIn("rc=1", r.stdout)

    def test_choices_open_agy_tab(self):
        r = self.run_menu('agy() { :; }; export TMUX=/s,1,0; open_window() { echo OPEN "$@"; }; '
                          'run_choice 7; run_choice 8')
        self.assertIn("OPEN agy agy\n", r.stdout)
        self.assertIn("OPEN agy agy --continue", r.stdout)

    def test_not_yet_downloaded(self):
        r = self.run_menu("PATH=/nonexistent; run_choice 7")
        self.assertIn("still downloading", r.stdout)


if __name__ == "__main__":
    unittest.main()
