"""Shared helpers for the add-on's test-suite.

Import this first in every test module:

    from testlib import ADDON, BIN_DIR, run_cli, wait_for

Importing it puts the tests dir on sys.path, so sibling helpers import under
`python3 -m unittest discover -s tests` (run from `ha_agents/`, as `make test` does).
Nothing here touches the network, Home Assistant or real tokens: a test that needs a
server starts one on 127.0.0.1 itself.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ---- source-tree constants ----------------------------------------------------------------
REPO = Path(__file__).resolve().parents[2]
ADDON = REPO / "ha_agents"
BIN_DIR = ADDON / "rootfs/usr/local/bin"
TESTS_DIR = Path(__file__).resolve().parent

if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

SUPERVISOR_TOKEN = "test-supervisor-token"   # what tests hand to code that talks to the Supervisor


def run_cli(argv, env, timeout=60, cwd=None, input=None):
    """Run a command (list; Paths allowed) and return (returncode, stdout, stderr) as text.
    stdin is /dev/null unless `input` is given."""
    argv = [str(a) for a in argv]
    kw = {"stdin": subprocess.DEVNULL} if input is None else {"input": input}
    cp = subprocess.run(argv, env=env, cwd=str(cwd) if cwd else None, capture_output=True,
                        text=True, timeout=timeout, **kw)
    return cp.returncode, cp.stdout, cp.stderr


def wait_for(predicate, timeout=10, interval=0.05) -> bool:
    """Poll `predicate()` until it is truthy or `timeout` seconds pass."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return bool(predicate())


# ---- scratch dirs that may hold fake executables -----------------------------------------
def can_exec_in(directory) -> bool:
    """True if a script written to `directory` can be executed (AppArmor may say no)."""
    probe = os.path.join(directory, ".exec-probe")
    try:
        with open(probe, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho ok\n")
        os.chmod(probe, 0o755)
        return subprocess.run([probe], capture_output=True, text=True, timeout=10).stdout == "ok\n"
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        try:
            os.unlink(probe)
        except OSError:
            pass


def exec_tmpdir(prefix):
    """A fresh temp dir, preferably one fake executables can run from; returns (path, can_exec).

    Inside the add-on container AppArmor forbids exec from /tmp, so an exec-allowed parent
    can be named in $HA_AGENTS_TEST_EXEC_DIR; it is tried first. The caller removes the dir.
    """
    parent = os.environ.get("HA_AGENTS_TEST_EXEC_DIR")
    if parent and os.path.isdir(parent):
        path = tempfile.mkdtemp(prefix=prefix, dir=parent)
        if can_exec_in(path):
            return path, True
        shutil.rmtree(path, ignore_errors=True)
    path = tempfile.mkdtemp(prefix=prefix)
    return path, can_exec_in(path)
