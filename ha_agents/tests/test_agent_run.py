"""agent-run: an agent gets its own API key in its environment, and only its own."""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from testlib import BIN_DIR

RUN = BIN_DIR / "agent-run"
OPTS = {"gemini_auth": "api_key", "gemini_api_key": "AIza-gem", "codex_enabled": True, "codex_auth": "api_key",
        "codex_api_key": "sk-openai", "local_enabled": True, "local_api_key": "lm-local"}
FAKE = '#!/bin/sh\necho "G=${GEMINI_API_KEY:-none} O=${OPENAI_API_KEY:-none} L=${LOCAL_LLM_API_KEY:-none} ARGS=$*"\n'


@unittest.skipUnless(shutil.which("jq"), "jq is required")
class TestAgentRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.opts = self.tmp / "options.flat.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_agent(self, opts, *args):
        self.opts.write_text(json.dumps(opts))
        # The agent itself is a shell function exported to the child bash, so no executable
        # file is needed (the add-on container forbids exec from temp dirs).
        fn = '{ echo "G=${GEMINI_API_KEY:-none} O=${OPENAI_API_KEY:-none} L=${LOCAL_LLM_API_KEY:-none} ARGS=$*"; }'
        script = (f'gemini() {fn}; codex() {fn}; exec() {{ "$@"; exit; }}; '
                  f'set -- {" ".join(args)}; source "{RUN}"')
        env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LOCAL_LLM_API_KEY")}
        env["HA_AGENTS_OPTIONS"] = str(self.opts)
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30, check=False)

    def test_gemini_gets_only_the_gemini_key(self):
        r = self.run_agent(OPTS, "gemini", "--resume", "latest")
        self.assertIn("G=AIza-gem O=none L=none ARGS=--resume latest", r.stdout, r.stderr)

    def test_codex_gets_openai_and_local_keys_but_not_gemini(self):
        r = self.run_agent(OPTS, "codex", "-p", "local")
        self.assertIn("G=none O=sk-openai L=lm-local ARGS=-p local", r.stdout, r.stderr)

    def test_no_keys_when_signing_in_with_an_account(self):
        opts = dict(OPTS, gemini_auth="google", codex_auth="chatgpt", local_enabled=False)
        self.assertIn("G=none O=none L=none", self.run_agent(opts, "gemini").stdout)
        self.assertIn("G=none O=none L=none", self.run_agent(opts, "codex").stdout)

    def test_codex_key_not_used_when_codex_is_off(self):
        r = self.run_agent(dict(OPTS, codex_enabled=False), "codex", "-p", "local")
        self.assertIn("O=none L=lm-local", r.stdout)

    def test_unknown_agent_is_refused(self):
        r = self.run_agent(OPTS, "claude")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown agent", r.stderr)


if __name__ == "__main__":
    unittest.main()
