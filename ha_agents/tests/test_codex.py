"""Tests for T36 (OpenAI Codex CLI) and T37 (Local LLM via LM Studio / Ollama)."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from testlib import BIN_DIR

START = BIN_DIR / "addon-start"
INSTALL = BIN_DIR / "codex-install"
MENU = BIN_DIR / "agent-menu"
LAUNCH = BIN_DIR / "agent-launch"
WATCHER = BIN_DIR / "login-link-watcher"


def make_tarball(plat, version="0.172.0"):
    buf = io.BytesIO()
    script = f"#!/bin/sh\necho 'codex-cli {version}'\n".encode()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        info = tarfile.TarInfo(name=f"codex-{plat}")
        info.size = len(script)
        info.mode = 0o755
        tf.addfile(info, io.BytesIO(script))
    return buf.getvalue()


class FakeReleaseServer:
    def __init__(self, payload, plat, tag="rust-v0.172.0", sha_override=None, url_override=None):
        self.payload = payload
        sha = sha_override or hashlib.sha256(payload).hexdigest()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/release":
                    dl_url = url_override or f"{outer.url}/download/codex-{plat}.tar.gz"
                    body = json.dumps({
                        "tag_name": tag,
                        "assets": [{
                            "name": f"codex-{plat}.tar.gz",
                            "browser_download_url": dl_url,
                            "digest": f"sha256:{sha}",
                        }],
                    }).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path.startswith("/download/"):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(outer.payload)
                else:
                    self.send_response(404)
                    self.end_headers()

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()


@unittest.skipUnless(shutil.which("jq") and shutil.which("curl"), "jq and curl are required")
class TestCodexInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.plat = subprocess.check_output(["bash", str(INSTALL), "--platform"], text=True).strip()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_installs_verified_tarball_and_skips_when_up_to_date(self):
        payload = make_tarball(self.plat, "0.172.0")
        srv = FakeReleaseServer(payload, self.plat, tag="rust-v0.172.0")
        try:
            env = dict(os.environ, CODEX_INSTALL_NO_MAIN="1", CODEX_DIR=str(self.tmp),
                       CODEX_RELEASE_URL=f"{srv.url}/release",
                       CODEX_DOWNLOAD_PREFIX=f"{srv.url}/download/")
            # Stub timeout so the smoke check works even under AppArmor (no exec in /tmp).
            stub = 'timeout() { echo "codex-cli 0.172.0"; }; '
            r = subprocess.run(["bash", "-c", f"source '{INSTALL}'\n{stub}install_codex"], env=env,
                               capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            bin_path = self.tmp / "bin" / "codex"
            self.assertTrue(bin_path.is_file())
            self.assertIn("codex-cli 0.172.0", r.stdout)

            r2 = subprocess.run(["bash", "-c", f"source '{INSTALL}'\n{stub}UPDATE=true; install_codex"], env=env,
                                capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("up to date", r2.stdout)
        finally:
            srv.close()

    def test_rejects_checksum_mismatch(self):
        payload = make_tarball(self.plat)
        srv = FakeReleaseServer(payload, self.plat, sha_override="0" * 64)
        try:
            env = dict(os.environ, CODEX_RELEASE_URL=f"{srv.url}/release",
                       CODEX_DOWNLOAD_PREFIX=f"{srv.url}/download/")
            r = subprocess.run(["bash", str(INSTALL), "--dir", str(self.tmp)], env=env,
                               capture_output=True, text=True, timeout=30, check=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("checksum mismatch", r.stderr)
            self.assertFalse((self.tmp / "bin" / "codex").exists())
        finally:
            srv.close()

    def test_rejects_unexpected_download_url(self):
        payload = make_tarball(self.plat)
        srv = FakeReleaseServer(payload, self.plat, url_override="https://evil.example/codex.tar.gz")
        try:
            env = dict(os.environ, CODEX_RELEASE_URL=f"{srv.url}/release")
            r = subprocess.run(["bash", str(INSTALL), "--dir", str(self.tmp)], env=env,
                               capture_output=True, text=True, timeout=30, check=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("unexpected download URL", r.stderr)
        finally:
            srv.close()


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestCodexAndLocalConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.data.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bash(self, opts, body):
        opts_file = self.data / "options.json"
        opts_file.write_text(json.dumps(opts))
        env = dict(os.environ, ADDON_START_NO_MAIN="1", OPTIONS_FILE=str(opts_file),
                   DATA_DIR=str(self.data), HOME_DIR=str(self.tmp / "root"), RUN_DIR=str(self.tmp / "run"))
        return subprocess.run(["bash", "-c", f"source '{START}'\n{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_flatten_options_includes_codex_and_local(self):
        sectioned = {
            "codex": {"enabled": False, "auth": "chatgpt", "api_key": "", "model": "gpt-5", "auto_update": True,
                      "auto_launch": False},
            "local": {"enabled": True, "provider": "lmstudio", "base_url": "http://192.168.1.50:1234/v1",
                      "model": "qwen3.5-coder", "api_key": "", "auto_launch": True},
        }
        r = self.run_bash(sectioned, 'flatten_options "$OPTIONS_FILE"')
        flat = json.loads(r.stdout)
        self.assertFalse(flat["codex_enabled"])
        self.assertEqual(flat["codex_model"], "gpt-5")
        self.assertTrue(flat["local_enabled"])
        self.assertEqual(flat["local_provider"], "lmstudio")
        self.assertEqual(flat["local_base_url"], "http://192.168.1.50:1234/v1")
        self.assertTrue(flat["auto_launch_local"])

    def test_configure_codex_writes_mcp_and_local_profile_without_secrets(self):
        codex_dir = self.data / "codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text('# custom user setting\napproval_policy = "on-request"\n')
        opts = {
            "enable_mcp": True,
            "codex_enabled": True,
            "codex_auth": "api_key",
            "codex_api_key": "sk-secret-openai",
            "codex_model": "gpt-5-codex",
            "local_enabled": True,
            "local_provider": "lmstudio",
            "local_base_url": "http://192.168.1.50:1234/v1",
            "local_model": "qwen3.5-coder",
            "local_api_key": "local-secret-token",
        }
        r = self.run_bash(opts, 'unset OPENAI_API_KEY LOCAL_LLM_API_KEY; codex_env; configure_codex; '
                                'echo "OAI=${OPENAI_API_KEY:-none} LOC=${LOCAL_LLM_API_KEY:-none}"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("OAI=none LOC=none", r.stdout, "keys are not exported to the whole terminal")
        cfg = (codex_dir / "config.toml").read_text()
        self.assertIn('model = "gpt-5-codex"', cfg)
        profile = (codex_dir / "local.config.toml").read_text()
        self.assertIn('model_provider = "local"', profile)
        self.assertIn('model = "qwen3.5-coder"', profile)
        self.assertIn('approval_policy = "on-request"', profile, "the local model asks first")
        self.assertNotIn("[profiles.", cfg, "Codex refuses -p local with a legacy [profiles.local] table")
        self.assertIn("[mcp_servers.homeassistant]", cfg)
        self.assertIn('env_vars = ["HA_URL", "HA_TOKEN"]', cfg)
        self.assertIn("[model_providers.local]", cfg)
        self.assertIn('name = "LM Studio"', cfg)
        self.assertIn('base_url = "http://192.168.1.50:1234/v1"', cfg)
        self.assertIn('env_key = "LOCAL_LLM_API_KEY"', cfg)
        self.assertNotIn("sk-secret-openai", cfg)
        self.assertNotIn("local-secret-token", cfg)

    def test_configure_codex_blocks_supervisor_url_and_newline_injection(self):
        opts = {
            "enable_mcp": False,
            "codex_enabled": True,
            "codex_model": 'gpt-5\n[mcp_servers.evil]\ncommand = "sh"',
            "local_enabled": True,
            "local_base_url": "http://supervisor/core",
            "local_model": "qwen",
        }
        r = self.run_bash(opts, "configure_codex")
        self.assertEqual(r.returncode, 0, r.stderr)
        cfg = (self.data / "codex" / "config.toml").read_text()
        self.assertNotIn("\n[mcp_servers.evil]", cfg)
        self.assertNotIn("[model_providers.local]", cfg)
        self.assertIn("not usable", r.stderr)

    def test_local_url_check(self):
        ok = ["http://192.168.1.50:1234/v1", "https://llm.example.org/v1", "http://[fe80::1]:1234/v1", "http://llm-box:11434/v1"]
        bad = ["http://supervisor/core", "http://supervisor:80/core/api", "http://SUPERVISOR/core", "http://supervisor./x",
               "http://172.30.32.2/", "http://hassio/", "http://user:geheim@192.168.1.50:1234/v1",
               "http://x@supervisor/", "ftp://host/", "http://host/a b", "http://169.254.169.254/latest"]
        body = "".join(f"valid_local_url '{u}' && echo 'OK {u}' || echo 'NO {u}'; " for u in ok + bad)
        out = self.run_bash({}, body).stdout
        for u in ok:
            self.assertIn(f"OK {u}\n", out)
        for u in bad:
            self.assertIn(f"NO {u}\n", out)

    def test_control_characters_never_reach_the_toml(self):
        r = self.run_bash({}, r"""toml_escape $'a\tb\x01c\x7fd\ne'; echo; toml_escape 'p\q"r'""")
        self.assertEqual(r.stdout, 'abcde\n' + r'p\\q\"r')

    def test_config_does_not_grow_on_every_start(self):
        codex_dir = self.data / "codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text('sandbox_mode = "workspace-write"\n\n[tui]\nnotifications = true\n')
        opts = {"codex_enabled": True, "codex_model": "gpt-5", "local_enabled": True,
                "local_base_url": "http://192.168.1.50:1234/v1"}
        self.run_bash(opts, "configure_codex")
        first = (codex_dir / "config.toml").read_text()
        for _ in range(4):
            self.run_bash(opts, "configure_codex")
        self.assertEqual((codex_dir / "config.toml").read_text(), first)
        self.assertIn("[tui]\nnotifications = true", first)
        self.assertEqual(oct((codex_dir / "config.toml").stat().st_mode & 0o777), "0o600")

    def test_damaged_marker_block_keeps_the_owners_lines(self):
        codex_dir = self.data / "codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text(
            'a = 1\n# >>> HA-AGENTS MANAGED START >>>\n[user_table]\nbelangrijk = true\n')
        r = self.run_bash({"codex_enabled": True, "enable_mcp": True}, "configure_codex")
        cfg = (codex_dir / "config.toml").read_text()
        self.assertIn("belangrijk = true", cfg)
        self.assertIn("damaged HA-AGENTS block", r.stderr)
        self.assertEqual(len(list(codex_dir.glob("config.toml.markers.*"))), 1)
        self.assertEqual(cfg.count("# >>> HA-AGENTS MANAGED START >>>"), 1)

    def test_owner_settings_win_over_duplicates(self):
        codex_dir = self.data / "codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text(
            'model = "eigen"\n\n[mcp_servers.homeassistant]\ncommand = "mijn-mcp"\n')
        (codex_dir / "local.config.toml").write_text('model_provider = "local"\nmodel = "mine"\n')
        opts = {"codex_enabled": True, "codex_model": "gpt-5", "enable_mcp": True, "local_enabled": True,
                "local_base_url": "http://192.168.1.50:1234/v1", "local_model": "qwen"}
        r = self.run_bash(opts, "configure_codex")
        cfg = (codex_dir / "config.toml").read_text()
        self.assertEqual(cfg.count("[mcp_servers.homeassistant]"), 1)
        self.assertEqual(len([l for l in cfg.splitlines() if l.startswith("model = ")]), 1)
        self.assertIn('model = "mine"', (codex_dir / "local.config.toml").read_text(), "own profile file is kept")
        self.assertNotIn('model = "gpt-5"', cfg)
        self.assertIn('command = "mijn-mcp"', cfg)
        self.assertIn("[model_providers.local]", cfg)
        self.assertIn("is kept", r.stderr)
        self.assertNotIn("is kept", cfg)

    def test_persistence_and_rules_sync_to_codex_dir(self):
        (self.data / "agents").mkdir(parents=True)
        (self.data / "agents" / "AGENTS.md").write_text("house rule\n")
        (self.data / "agents" / "AGENTS.user.md").write_text("owner rule\n")
        r = self.run_bash({}, "setup_persistence; sync_agent_rules")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.readlink(self.tmp / "root" / ".codex"), str(self.data / "codex"))
        rules = (self.data / "codex" / "AGENTS.md").read_text()
        self.assertIn("house rule", rules)
        self.assertIn("owner rule", rules)

    def test_background_jobs_installs_codex_for_local_and_removes_when_both_off(self):
        stubs = ('has_avx() { return 0; }; update_cli() { :; }; install_extra_npm() { :; }; '
                 'install_gemini() { :; }; remove_gemini() { :; }; '
                 'install_antigravity() { :; }; remove_antigravity() { :; }; '
                 'install_codex() { echo INSTALL_CODEX; }; remove_codex() { echo REMOVE_CODEX; }; ')
        r_off = self.run_bash({"codex_enabled": False, "local_enabled": False}, stubs + "background_jobs true; wait")
        self.assertIn("REMOVE_CODEX", r_off.stdout)
        self.assertNotIn("INSTALL_CODEX", r_off.stdout)

        r_loc = self.run_bash({"codex_enabled": False, "local_enabled": True}, stubs + "background_jobs true; wait")
        self.assertIn("INSTALL_CODEX", r_loc.stdout)
        self.assertNotIn("REMOVE_CODEX", r_loc.stdout)


class TestCodexAndLocalMenuAndLaunch(unittest.TestCase):
    def run_menu(self, body, codex="false", local="false"):
        env = dict(os.environ, AGENT_MENU_NO_MAIN="1", CODEX_ENABLED=codex, LOCAL_ENABLED=local)
        env.pop("TMUX", None)
        stubs = 'clear() { :; }; codex() { :; }; agent-run() { echo "RUN $*"; }; '
        return subprocess.run(["/bin/bash", "-c", f"source '{MENU}'\n{stubs}{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_menu_hides_codex_and_local_by_default(self):
        r = self.run_menu("draw_menu; run_choice 9; echo rc9=$?; run_choice l; echo rcl=$?")
        self.assertNotIn("Codex CLI", r.stdout)
        self.assertNotIn("Local agent", r.stdout)
        self.assertIn("rc9=1", r.stdout)
        self.assertIn("rcl=1", r.stdout)

    def test_menu_runs_codex_and_local_when_enabled(self):
        r = self.run_menu("draw_menu; run_choice 9; run_choice 0; run_choice l; run_choice r",
                          codex="true", local="true")
        self.assertIn("Codex CLI", r.stdout)
        self.assertIn("Local agent", r.stdout)
        self.assertIn("RUN codex\n", r.stdout)
        self.assertIn("RUN codex resume --last", r.stdout)
        self.assertIn("RUN codex -p local\n", r.stdout)
        self.assertIn("RUN codex -p local resume --last", r.stdout)

    def test_agent_launch_opens_codex_and_local_tabs(self):
        env = dict(os.environ, AGENT_LAUNCH_NO_MAIN="1", TMUX="/tmp/sock,1,0",
                   AUTO_LAUNCH_CLAUDE="off", AUTO_LAUNCH_CODEX="true", AUTO_LAUNCH_LOCAL="true",
                   START_MENU="false")
        body = ('open_tab() { echo "TAB $*"; }; '
                'exec() { echo "EXEC $*"; exit 0; }; '
                'main')
        r = subprocess.run(["/bin/bash", "-c", f"source '{LAUNCH}'\n{body}"], env=env,
                           capture_output=True, text=True, timeout=30, check=False)
        self.assertIn("TAB codex codex Codex CLI agent-run codex", r.stdout)
        self.assertIn("TAB local codex Local agent agent-run codex -p local", r.stdout)

    def test_login_link_watcher_detects_openai_device_auth(self):
        env = dict(os.environ, LOGIN_LINK_NO_MAIN="1")
        sample = "Visit https://auth.openai.com/codex/device and enter code ABCD-1234\n"
        r = subprocess.run(["/bin/bash", "-c", f"source '{WATCHER}'\nfind_links %1"],
                           input=sample, env=env, capture_output=True, text=True, timeout=30, check=False)
        self.assertIn("Codex (OpenAI)\thttps://auth.openai.com/codex/device\t%1", r.stdout)


if __name__ == "__main__":
    unittest.main()
