"""Static consistency checks: options are used, AppArmor allows what the scripts need."""
import re
import unittest

from testlib import ADDON

CONFIG = (ADDON / "config.yaml").read_text(encoding="utf-8")
APPARMOR = (ADDON / "apparmor.txt").read_text(encoding="utf-8")
SOURCES = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in [
    ADDON / "Dockerfile", ADDON / "stdin-runner.sh", *(ADDON / "rootfs").rglob("*")] if p.is_file())


def option_keys():
    block = CONFIG.split("\noptions:\n", 1)[1].split("\nschema:", 1)[0]
    return re.findall(r"^  ([a-z_]+):", block, re.M)


class TestStatic(unittest.TestCase):
    def test_every_option_is_used(self):
        unused = [k for k in option_keys() if k not in SOURCES]
        self.assertEqual(unused, [], "options declared in config.yaml but never read")

    def test_schema_matches_options(self):
        schema = CONFIG.split("\nschema:\n", 1)[1].split("\nenvironment:", 1)[0]
        self.assertEqual(sorted(option_keys()), sorted(re.findall(r"^  ([a-z_]+):", schema, re.M)))

    def test_apparmor_allows_exec_from_runtime_prefixes(self):
        for path in ("/data/npm-cli/**", "/data/npm-extra/**", "/usr/local/**"):
            m = re.search(re.escape(path) + r"\s+([a-z]+),", APPARMOR)
            self.assertIsNotNone(m, path)
            self.assertIn("ix", m.group(1), path)

    def test_apparmor_keeps_image_tools_read_only(self):
        self.assertNotRegex(APPARMOR, r"/usr/local/[^\s]*\s+[a-z]*w[a-z]*,")

    def test_no_dropped_privileges(self):
        for key in ("docker_api", "full_access", "auth_api"):
            self.assertNotRegex(CONFIG, rf"^{key}:\s*true", key)

    def test_terminal_not_on_tcp(self):
        start = (ADDON / "rootfs/usr/local/bin/addon-start").read_text()
        self.assertIn('--interface "$TTYD_SOCKET"', start)
        self.assertNotIn("--port", start)
        self.assertIn("range=$INGRESS_IP/32", start)


if __name__ == "__main__":
    unittest.main()
