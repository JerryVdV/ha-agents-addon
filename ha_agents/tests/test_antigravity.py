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


class TestAgyMenu(unittest.TestCase):
    def run_menu(self, body, agy="true"):
        env = dict(os.environ, AGENT_MENU_NO_MAIN="1", AGY_ENABLED=agy, GEMINI_ENABLED="true")
        env.pop("TMUX", None)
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
        self.assertIn("nog gedownload", r.stdout)


if __name__ == "__main__":
    unittest.main()
