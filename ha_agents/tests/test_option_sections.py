"""0.15.0: options in sections, flattened for the scripts; one-time migration of the flat
options of earlier versions (read from the Supervisor, saved back in sections)."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from testlib import ADDON, BIN_DIR

START = BIN_DIR / "addon-start"

SECTIONED = {
    "terminal": {"start_menu": True, "font_size": 14, "theme": "dark", "working_directory": "/homeassistant",
                 "session_persistence": True},
    "claude": {"enabled": True, "auto_launch": "off", "update_channel": "stable", "auto_update": True,
               "remote_control": False, "remote_control_server": False, "remote_control_permission_mode": "default",
               "remote_control_session_prefix": "HomeAssistant"},
    "antigravity": {"enabled": True, "auto_launch": False, "remote_control": "off", "instance_name": "HomeAssistant"},
    "gemini": {"enabled": False, "auth": "google", "api_key": "", "model": "", "approval_mode": "default",
               "auto_update": True, "auto_launch": False},
    "sign_in": {"notify_in_ha": True, "push_to": "", "terminal_input": True},
    "advanced": {"enable_mcp": True, "enable_playwright_mcp": False, "playwright_cdp_host": "", "extra_npm_packages": [],
                 "task_runner_enabled": False, "default_task_model": "", "default_task_allowed_tools": [],
                 "task_max_runtime_minutes": 30},
}


class FakeSupervisor:
    def __init__(self, stored):
        self.stored, self.saved = stored, []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                body = json.dumps({"data": {"options": outer.stored}}).encode()
                self.send_response(200); self.end_headers(); self.wfile.write(body)

            def do_POST(self):
                outer.saved.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200); self.end_headers(); self.wfile.write(b'{"result":"ok"}')
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()


@unittest.skipUnless(shutil.which("jq") and shutil.which("curl"), "jq and curl are required")
class TestOptionSections(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.opts = self.tmp / "options.json"
        self.opts.write_text(json.dumps(SECTIONED))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bash(self, body, **env_extra):
        env = dict(os.environ, ADDON_START_NO_MAIN="1", OPTIONS_FILE=str(self.opts), RUN_DIR=str(self.tmp / "run"),
                   SUPERVISOR_URL="http://127.0.0.1:9", SUPERVISOR_TOKEN="tok")
        env.update(env_extra)
        return subprocess.run(["bash", "-c", f"source '{START}'\n{body}"], env=env,
                              capture_output=True, text=True, timeout=30, check=False)

    def test_sectioned_options_are_flattened_to_the_old_names(self):
        r = self.run_bash('flatten_options "$OPTIONS_FILE"')
        flat = json.loads(r.stdout)
        self.assertEqual(flat["terminal_font_size"], 14)
        self.assertEqual(flat["auto_launch_claude"], "off")
        self.assertEqual(flat["antigravity_remote_control"], "off")
        self.assertEqual(flat["login_notify_service"], "")
        self.assertEqual(flat["default_task_allowed_tools"], [])
        self.assertNotIn("claude", flat)

    def test_flat_options_stay_as_they_are(self):
        self.opts.write_text(json.dumps({"auto_launch_claude": "new"}))
        r = self.run_bash('flatten_options "$OPTIONS_FILE"')
        self.assertEqual(json.loads(r.stdout), {"auto_launch_claude": "new"})

    def test_migration_moves_old_values_into_sections_and_saves(self):
        old = dict(SECTIONED, auto_launch_claude="continue", gemini_enabled=True, enable_remote_control=True,
                   login_notify_service="notify.mobile_app_x", terminal_font_size=18)
        sup = FakeSupervisor(old)
        try:
            r = self.run_bash('prepare_options && jq -c . "$OPTIONS_FILE"', OPTIONS_MIGRATE="1", SUPERVISOR_URL=sup.url)
        finally:
            sup.close()
        self.assertEqual(len(sup.saved), 1, r.stderr)
        saved = sup.saved[0]["options"]
        self.assertEqual(saved["claude"]["auto_launch"], "continue")
        self.assertTrue(saved["claude"]["remote_control"])
        self.assertTrue(saved["gemini"]["enabled"])
        self.assertEqual(saved["sign_in"]["push_to"], "notify.mobile_app_x")
        self.assertEqual(saved["terminal"]["font_size"], 18)
        self.assertNotIn("auto_launch_claude", saved, "no flat keys in what is saved")
        flat = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(flat["auto_launch_claude"], "continue", "this boot already uses the migrated values")

    def test_no_migration_when_already_sectioned(self):
        sup = FakeSupervisor(SECTIONED)
        try:
            self.run_bash("prepare_options", OPTIONS_MIGRATE="1", SUPERVISOR_URL=sup.url)
        finally:
            sup.close()
        self.assertEqual(sup.saved, [])

    def test_migration_never_runs_for_another_options_file(self):
        sup = FakeSupervisor(dict(SECTIONED, auto_launch_claude="continue"))
        try:
            self.run_bash("prepare_options", SUPERVISOR_URL=sup.url)
        finally:
            sup.close()
        self.assertEqual(sup.saved, [])

    def test_config_yaml_sections_match_the_mapping(self):
        cfg = (ADDON / "config.yaml").read_text()
        for section in SECTIONED:
            self.assertIn(f"\n  {section}:\n", cfg)


if __name__ == "__main__":
    unittest.main()
