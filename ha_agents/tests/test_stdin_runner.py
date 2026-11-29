"""stdin-runner.sh: headless runs from `hassio.addon_stdin`, driven through a pipe.

A fake `claude` (handed to the runner by absolute path via STDIN_RUNNER_CLAUDE) records its
arguments and the prompt it reads on stdin, and behaves per the prompt text; a fake `curl`
on PATH records its argv before handing over to the real one; a local HTTP server stands in
for the Supervisor and records the events the runner fires. The STDIN_RUNNER_* overrides
point the runner's paths at a scratch directory.

The tests must never reach the real Claude CLI. Inside the add-on container AppArmor forbids
exec from /tmp, so the fakes cannot run there: tests that run a task are then skipped (set
HA_AGENTS_TEST_EXEC_DIR to an exec-allowed directory to run them). Tests that never start
claude run everywhere, with STDIN_RUNNER_CLAUDE pointing at a path that does not exist.
"""
import json
import os
import shutil
import signal
import time
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from testlib import ADDON, SUPERVISOR_TOKEN as TOKEN, exec_tmpdir, wait_for

RUNNER = ADDON / "stdin-runner.sh"   # the Dockerfile copies it to /usr/local/bin

FAKE_CLAUDE = """#!/bin/bash
# Records its argv and the prompt it reads on stdin, then acts on the prompt text.
printf '%s\\n' "$(printf '%q ' "$@")" >> "$FAKE_CLAUDE_ARGS"
prompt=$(cat)
printf '%s' "$prompt" > "$FAKE_CLAUDE_ARGS.prompt"
case "$prompt" in
  *IGNORETERM*) trap '' TERM; sleep 60 ;;
  *SLEEP*) sleep 60 ;;
  *FAIL*)  echo "boom" >&2; exit 3 ;;
  *)       echo "hello from fake claude" ;;
esac
"""

FAKE_CURL = """#!/bin/bash
# Records its argv, then hands over to the real curl (stdin included).
printf '%s\\n' "$*" >> "$FAKE_CURL_ARGS"
exec {real} "$@"
"""

NO_CLAUDE = "/nonexistent/claude-must-never-run"


def path_without_claude(path):
    """PATH minus every dir holding a `claude`: a fallback can never find the real CLI."""
    return os.pathsep.join(d for d in path.split(os.pathsep)
                           if d and not os.path.exists(os.path.join(d, "claude")))


class Events:
    """Records every POST the runner makes to the fake Supervisor."""

    def __init__(self):
        self.items = []
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.items.append({"path": self.path, "auth": self.headers.get("Authorization"),
                                    "json": json.loads(body or b"{}")})
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def of(self, name):
        return [e["json"] for e in self.items if e["path"] == f"/core/api/events/{name}"]

    def wait(self, name, n=1, timeout=15):
        if not wait_for(lambda: len(self.of(name)) >= n, timeout):
            raise AssertionError(f"event {name} (x{n}) not seen within {timeout}s; got {self.items}")
        return self.of(name)


class RunnerTestBase(unittest.TestCase):
    needs_fakes = False

    def setUp(self):
        self.tmp, can_exec = exec_tmpdir("stdin-runner-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.tmp = os.path.realpath(self.tmp)
        self.events = Events()
        self.addCleanup(self.events.close)
        self.args_log = os.path.join(self.tmp, "claude-args")
        self.curl_log = os.path.join(self.tmp, "curl-args")
        self.log_dir = os.path.join(self.tmp, "task-logs")
        self.run_dir = os.path.join(self.tmp, "run")
        self.prompt_root = os.path.join(self.tmp, "allowed")
        os.mkdir(self.prompt_root)
        self.options = os.path.join(self.tmp, "options.json")
        self.write_options({"default_task_model": "sonnet", "default_task_allowed_tools": ["mcp__homeassistant__*"],
                            "task_max_runtime_minutes": 1})
        base_path = path_without_claude(os.environ.get("PATH", os.defpath))
        claude = NO_CLAUDE
        if self.needs_fakes:
            fakebin = os.path.join(self.tmp, "bin")
            os.mkdir(fakebin)
            claude = os.path.join(self.tmp, "fake-claude")   # not on PATH, and not named claude
            self.write_exec(claude, FAKE_CLAUDE)
            real_curl = shutil.which("curl", path=base_path)
            self.assertIsNotNone(real_curl, "curl is needed for these tests")
            self.write_exec(os.path.join(fakebin, "curl"), FAKE_CURL.format(real=real_curl))
            if not can_exec or not self.fake_claude_works(claude):
                self.skipTest(f"cannot execute fakes from {self.tmp} (AppArmor in the add-on container?); "
                              "set HA_AGENTS_TEST_EXEC_DIR to an exec-allowed dir to run these tests")
            base_path = fakebin + os.pathsep + base_path
        self.env = dict(os.environ)
        self.env.update({
            "PATH": base_path,
            "SUPERVISOR_TOKEN": TOKEN,
            "FAKE_CLAUDE_ARGS": self.args_log,
            "FAKE_CURL_ARGS": self.curl_log,
            "STDIN_RUNNER_CLAUDE": claude,
            "STDIN_RUNNER_OPTIONS": self.options,
            "STDIN_RUNNER_LOG_DIR": self.log_dir,
            "STDIN_RUNNER_RUN_DIR": self.run_dir,
            "STDIN_RUNNER_SUPERVISOR_URL": self.events.url,
            "STDIN_RUNNER_PROMPT_ROOTS": self.prompt_root,
        })
        self.proc = None

    @staticmethod
    def write_exec(path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def fake_claude_works(self, claude):
        env = dict(os.environ, FAKE_CLAUDE_ARGS=os.path.join(self.tmp, "probe-args"))
        try:
            out = subprocess.run([claude, "-p"], input="probe", env=env, capture_output=True, text=True,
                                 timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return False
        return "hello from fake claude" in out

    def write_options(self, opts):
        with open(self.options, "w", encoding="utf-8") as f:
            json.dump(opts, f)

    def start(self):
        # Through bash: the Dockerfile sets the exec bit at build time, git does not keep it.
        self.proc = subprocess.Popen(["bash", str(RUNNER)], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.addCleanup(self.stop)
        self.events.wait("claudecode_runner_ready")
        return self.proc

    def stop(self):
        if self.proc is None:
            return
        # The runner and its watcher subshell share the session start() gave them; a run's
        # `claude` sits in its own setsid group, named by the pgid file. That file outlives
        # the run, so only use it while a run is still active (started but not finished).
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
        if len(self.of_started()) > len(self.events.of("claudecode_run_finished")):
            try:
                with open(os.path.join(self.run_dir, "pgid"), encoding="utf-8") as f:
                    os.killpg(int(f.read().strip()), signal.SIGKILL)   # a fake claude left sleeping
            except (OSError, ValueError):
                pass
        self.proc.wait(timeout=10)
        for pipe in (self.proc.stdin, self.proc.stdout):
            if pipe and not pipe.closed:
                pipe.close()
        self.proc = None

    def of_started(self):
        return self.events.of("claudecode_run_started")

    def send(self, obj):
        line = obj if isinstance(obj, str) else json.dumps(obj)
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def claude_calls(self):
        try:
            with open(self.args_log, encoding="utf-8") as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def last_prompt(self):
        with open(self.args_log + ".prompt", encoding="utf-8") as f:
            return f.read()

    def write_file(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


class TestStdinRunnerWithoutClaude(RunnerTestBase):
    """Paths that never start claude; these run everywhere, fakes or not."""

    def test_ready_event_carries_the_default_model_and_the_token(self):
        self.start()
        ready = self.events.items[0]
        self.assertEqual(ready["path"], "/core/api/events/claudecode_runner_ready")
        self.assertEqual(ready["auth"], f"Bearer {TOKEN}")
        self.assertEqual(ready["json"], {"model": "sonnet"})

    def test_old_task_logs_are_pruned_and_new_dir_is_private(self):
        os.makedirs(self.log_dir, exist_ok=True)
        for i in range(4):
            path = os.path.join(self.log_dir, f"r{i}-2026.log")
            with open(path, "w", encoding="utf-8") as f:
                f.write("x")
            os.utime(path, (1000 + i, 1000 + i))   # r3 newest; all older than 30 days
        keep = os.path.join(self.log_dir, "fresh.log")
        with open(keep, "w", encoding="utf-8") as f:
            f.write("x")
        self.env["STDIN_RUNNER_LOG_KEEP_COUNT"] = "3"
        self.start()
        self.assertEqual(sorted(os.listdir(self.log_dir)), ["fresh.log"])
        self.assertEqual(oct(os.stat(self.log_dir).st_mode & 0o777), "0o700")

    def test_task_logs_capped_by_count(self):
        os.makedirs(self.log_dir, exist_ok=True)
        now = time.time()
        for i in range(5):
            path = os.path.join(self.log_dir, f"r{i}.log")
            with open(path, "w", encoding="utf-8") as f:
                f.write("x")
            os.utime(path, (now - 100 + i, now - 100 + i))
        self.env["STDIN_RUNNER_LOG_KEEP_COUNT"] = "2"
        self.start()
        self.assertEqual(sorted(os.listdir(self.log_dir)), ["r3.log", "r4.log"])

    def test_missing_prompt_is_reported_not_run(self):
        self.start()
        self.send({"run_id": "np"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual(fin, {"run_id": "np", "success": False, "error": "no prompt provided"})
        self.assertEqual(self.events.of("claudecode_run_started"), [])

    def assert_prompt_file_refused(self, prompt_file, error):
        self.start()
        self.send({"prompt_file": prompt_file, "run_id": "pf"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual(fin, {"run_id": "pf", "success": False, "error": error})
        self.assertEqual(self.events.of("claudecode_run_started"), [])

    def test_missing_prompt_file_has_its_own_error(self):
        self.assert_prompt_file_refused(os.path.join(self.prompt_root, "nope.md"), "prompt_file not found")

    def test_prompt_file_directory_counts_as_not_found(self):
        self.assert_prompt_file_refused(self.prompt_root, "prompt_file not found")

    NOT_ALLOWED = "prompt_file not allowed (must be under /share or /homeassistant)"

    def test_prompt_file_outside_the_roots_is_refused(self):
        outside = self.write_file(os.path.join(self.tmp, "outside.md"), "secret")
        self.assert_prompt_file_refused(outside, self.NOT_ALLOWED)

    def test_prompt_file_dotdot_escape_is_refused(self):
        self.write_file(os.path.join(self.tmp, "outside.md"), "secret")
        self.assert_prompt_file_refused(os.path.join(self.prompt_root, "..", "outside.md"), self.NOT_ALLOWED)

    def test_prompt_file_symlink_out_of_the_roots_is_refused(self):
        outside = self.write_file(os.path.join(self.tmp, "outside.md"), "secret")
        link = os.path.join(self.prompt_root, "link.md")
        os.symlink(outside, link)
        self.assert_prompt_file_refused(link, self.NOT_ALLOWED)

    def test_prompt_file_in_a_sibling_with_the_root_as_prefix_is_refused(self):
        evil = self.write_file(self.prompt_root + "-evil/task.md", "secret")
        self.assert_prompt_file_refused(evil, self.NOT_ALLOWED)

    def test_run_id_is_sanitized_in_error_events(self):
        self.start()
        self.send({"run_id": "a/b c"})
        self.assertEqual(self.events.wait("claudecode_run_finished")[0]["run_id"], "a_b_c")

    def test_abort_with_nothing_running_is_harmless(self):
        self.start()
        self.send({"abort": True})
        self.send({"run_id": "later"})
        self.assertEqual(self.events.wait("claudecode_run_finished")[0]["run_id"], "later")

    def test_runner_exits_when_stdin_closes(self):
        self.start()
        self.proc.stdin.close()
        self.assertEqual(self.proc.wait(timeout=15), 0)
        out = self.proc.stdout.read()
        self.assertIn("stdin closed", out)
        self.assertIn("task runner ready", out)


class TestStdinRunner(RunnerTestBase):
    """Runs tasks through the fake claude; skipped where the fakes cannot be executed."""
    needs_fakes = True

    def test_task_runs_claude_with_defaults_and_reports_both_events(self):
        self.start()
        self.send({"prompt": "say hi", "run_id": "t1"})
        started = self.events.wait("claudecode_run_started")
        self.assertEqual(started[0]["run_id"], "t1")
        self.assertTrue(started[0]["log_path"].startswith(self.log_dir + "/t1-"))
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual((fin["run_id"], fin["success"], fin["exit_code"], fin["aborted"], fin["timed_out"]),
                         ("t1", True, 0, False, False))
        self.assertIn("hello from fake claude", fin["output_tail"])
        self.assertIn("duration_seconds", fin)
        with open(fin["log_path"], encoding="utf-8") as f:
            self.assertIn("hello from fake claude", f.read())
        # The prompt arrives on stdin, not in argv.
        self.assertEqual(self.claude_calls(), [r"-p --model sonnet --allowedTools mcp__homeassistant__\* "])
        self.assertEqual(self.last_prompt(), "say hi")

    def test_task_fields_override_the_option_defaults(self):
        self.start()
        self.send({"prompt": "x", "model": "opus", "allowed_tools": ["Bash", "Read"]})
        self.events.wait("claudecode_run_finished")
        self.assertEqual(self.claude_calls(), ["-p --model opus --allowedTools Bash --allowedTools Read "])

    def test_prompt_larger_than_an_argv_string_reaches_claude(self):
        big = "x" * (300 * 1024)   # one argv string is capped at 128 KiB on Linux
        self.start()
        self.send({"prompt": big, "run_id": "big"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertTrue(fin["success"], fin)
        self.assertEqual(self.last_prompt(), big)

    def test_prompt_file(self):
        path = self.write_file(os.path.join(self.prompt_root, "sub", "task.md"), "from a file")
        self.start()
        self.send({"prompt_file": path, "run_id": "pf"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertTrue(fin["success"])
        self.assertEqual(self.last_prompt(), "from a file")

    def test_hostile_run_id_cannot_leave_the_log_dir(self):
        self.start()
        self.send({"prompt": "x", "run_id": "../../homeassistant/www/x"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual(fin["run_id"], "_.._homeassistant_www_x")
        self.assertEqual(os.path.dirname(fin["log_path"]), self.log_dir)
        self.assertTrue(os.path.basename(fin["log_path"]).startswith("_.._homeassistant_www_x-"))
        self.assertTrue(os.path.isfile(fin["log_path"]))
        self.assertEqual(self.of_started()[0]["run_id"], "_.._homeassistant_www_x")

    def test_run_id_is_cut_to_64_chars_and_dots_only_falls_back_to_task(self):
        self.start()
        self.send({"prompt": "x", "run_id": "a" * 100})
        self.assertEqual(self.events.wait("claudecode_run_finished")[0]["run_id"], "a" * 64)
        self.send({"prompt": "x", "run_id": "..."})
        self.assertEqual(self.events.wait("claudecode_run_finished", n=2)[1]["run_id"], "task")

    def test_supervisor_token_never_appears_on_a_curl_command_line(self):
        self.start()
        self.send({"prompt": "x", "run_id": "tok"})
        self.events.wait("claudecode_run_finished")
        with open(self.curl_log, encoding="utf-8") as f:
            calls = f.read().splitlines()
        self.assertGreaterEqual(len(calls), 3, calls)   # ready, started, finished
        for call in calls:
            self.assertNotIn(TOKEN, call)
        self.assertEqual({e["auth"] for e in self.events.items}, {f"Bearer {TOKEN}"})

    def test_failing_claude_reports_exit_code_and_stderr_tail(self):
        self.start()
        self.send({"prompt": "please FAIL", "run_id": "f"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual((fin["success"], fin["exit_code"], fin["timed_out"]), (False, 3, False))
        self.assertIn("boom", fin["output_tail"])

    def test_run_over_the_time_limit_reports_timed_out(self):
        self.env.update({"STDIN_RUNNER_TIMEOUT_SECONDS": "1", "STDIN_RUNNER_KILL_AFTER": "1"})
        self.start()
        self.send({"prompt": "SLEEP", "run_id": "slow"})
        fin = self.events.wait("claudecode_run_finished", timeout=20)[0]
        self.assertEqual((fin["success"], fin["exit_code"], fin["aborted"], fin["timed_out"]),
                         (False, 124, False, True))

    def test_run_ignoring_term_is_killed_after_the_grace_period(self):
        self.env.update({"STDIN_RUNNER_TIMEOUT_SECONDS": "1", "STDIN_RUNNER_KILL_AFTER": "1"})
        self.start()
        self.send({"prompt": "IGNORETERM", "run_id": "stubborn"})
        fin = self.events.wait("claudecode_run_finished", timeout=20)[0]
        self.assertEqual((fin["success"], fin["exit_code"], fin["timed_out"]), (False, 137, True))
        self.assertLess(fin["duration_seconds"], 15)

    def test_second_task_while_busy_is_rejected_and_abort_kills_the_run(self):
        self.start()
        self.send({"prompt": "SLEEP", "run_id": "long"})
        self.events.wait("claudecode_run_started")
        self.send({"prompt": "x", "run_id": "second"})
        rej = self.events.wait("claudecode_run_rejected")[0]
        self.assertEqual(rej, {"run_id": "second", "reason": "another run is active"})
        self.assertEqual(self.events.of("claudecode_run_finished"), [])
        self.send({"abort": True})
        fin = self.events.wait("claudecode_run_finished", timeout=30)[0]
        self.assertEqual((fin["run_id"], fin["success"], fin["aborted"], fin["timed_out"]),
                         ("long", False, True, False))
        self.assertEqual(len(self.claude_calls()), 1)   # "second" never ran

    def test_abort_right_after_the_task_still_kills_it(self):
        self.start()
        self.send({"prompt": "SLEEP", "run_id": "quick"})
        self.send({"abort": True})   # may arrive before the run has written its pgid
        fin = self.events.wait("claudecode_run_finished", timeout=20)[0]
        self.assertEqual((fin["run_id"], fin["aborted"]), ("quick", True))
        self.assertLess(fin["duration_seconds"], 15)

    def test_non_json_line_is_ignored_and_the_runner_carries_on(self):
        self.start()
        self.send("this is not json")
        self.send({"prompt": "after", "run_id": "ok"})
        fin = self.events.wait("claudecode_run_finished")[0]
        self.assertEqual(fin["run_id"], "ok")


if __name__ == "__main__":
    unittest.main()
