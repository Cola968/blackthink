import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import supervise_bot as s


class SupervisorTests(unittest.TestCase):
    def test_official_timedelta_cooldowns(self):
        self.assertEqual(s.retry_seconds("Endpoint /api/stream/event is rate limited. Waiting 0:01:00 seconds until next request."), 60)
        self.assertEqual(s.retry_seconds("HTTP 429; Waiting 0:05:30.5 seconds"), 330.5)
        self.assertEqual(s.retry_seconds("HTTP 429; Retry in 150 seconds"), 150)
        self.assertIsNone(s.retry_seconds("Waiting 0:99:00 seconds"))
        self.assertIsNone(s.retry_seconds("Waiting for challenges"))

    def test_rate_limit_patterns(self):
        for line in ["429 Client Error: Too Many Requests", "HTTP 429",
                     "Please don't poll this endpoint", "Endpoint /api/stream/event is rate limited",
                     "/api/stream/event is rate-limited. Will retry in 65 seconds."]:
            self.assertIsNotNone(s.RATE_LIMIT.search(line))
        self.assertIsNone(s.RATE_LIMIT.search("Game clock 429 milliseconds"))
        self.assertIsNone(s.RATE_LIMIT.search("rate limiting delay configured"))

    def test_backoff_at_least_minute_and_increases(self):
        state = {"failures": 0, "not_before": 0}
        for attempt, delay in enumerate([65, 130, 260, 520, 900], 1):
            state = s.next_state(state, "rate_limit", 10, 1000 * attempt)
            self.assertEqual(state["failures"], attempt)
            self.assertEqual(state["not_before"], 1000 * attempt + delay)
        self.assertEqual(state["failures"], s.MAX_FAILURES)

    def test_suggested_wait_and_persistence(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "state.json"
            state = s.next_state(s.load_state(path), "rate_limit", 1, 100, 1200)
            s.save_state(path, state)
            self.assertEqual(s.load_state(path)["not_before"], 1300)
            self.assertEqual(s.next_state(state, "exit", 1, 101)["not_before"], 1300)

    def test_healthy_run_resets_failure_streak(self):
        state = s.next_state({"failures": 4, "not_before": 0}, "exit", 601, 100)
        self.assertEqual(state, {"failures": 1, "not_before": 115})

    def test_single_instance_lock(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "lock"
            with s.exclusive_lock(path):
                cmd = [sys.executable, "-c",
                       "import sys; from pathlib import Path; from supervise_bot import exclusive_lock; "
                       "with_lock=exclusive_lock(Path(sys.argv[1])); with_lock.__enter__()", str(path)]
                result = subprocess.run(cmd, cwd=Path(__file__).parent, capture_output=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
            with s.exclusive_lock(path):
                pass

    def test_stop_interrupts_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            stop = Path(root) / "stop"
            stop.touch()
            self.assertFalse(s.wait_until(time.time() + 600, stop))

    def test_rate_limit_does_not_interrupt_running_client(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            marker = root / "game_stream_survived"
            script = root / "fake_client.py"
            script.write_text(
                "import pathlib,time\n"
                "print('Endpoint /api/stream/event is rate limited. Waiting 150 seconds',flush=True)\n"
                "time.sleep(.25)\n"
                f"pathlib.Path({str(marker)!r}).touch()\n"
            )
            logs = []
            reason, duration, delay = s.run_child([sys.executable, "-u", str(script)], root, root/"stop", logs.append)
            self.assertEqual((reason, delay), ("rate_limit", 150))
            self.assertGreaterEqual(duration, .2)
            self.assertTrue(marker.exists(), "supervisor killed client after a rate-limit log")

    def test_rate_limit_persists_before_client_exit_and_survives_stop(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            script = root / "lichess-bot.py"
            script.write_text(
                "import time\n"
                "print('Endpoint /api/stream/event is rate limited. Waiting 0:02:30 seconds until next request.', flush=True)\n"
                "time.sleep(60)\n"
            )
            logs = root / "logs"; logs.mkdir()
            state_path = logs / "supervisor-state.json"
            s.save_state(state_path, {"failures": 0, "not_before": 0})
            command = [sys.executable, str(Path(s.__file__).resolve()),
                       "--bot-root", str(root), "--log-dir", str(logs)]
            proc = subprocess.Popen(command, env={**os.environ, "LICHESS_BOT_TOKEN": "dummy-secret"})
            started = time.time()
            try:
                deadline = time.time() + 3
                while s.load_state(state_path)["not_before"] < started + 145 and time.time() < deadline:
                    time.sleep(.05)
                self.assertIsNone(proc.poll(), "supervisor must not interrupt the client")
                self.assertGreaterEqual(s.load_state(state_path)["not_before"], started + 145)
            finally:
                (logs/"supervisor.stop").touch()
                proc.wait(timeout=10)
            self.assertGreaterEqual(s.load_state(state_path)["not_before"], started + 145)
            # A fresh supervisor must not launch another client before this deadline.
            (logs/"supervisor.stop").unlink(missing_ok=True)
            script.write_text("from pathlib import Path\nPath('relaunched').touch()\n")
            proc = subprocess.Popen(command, env={**os.environ, "LICHESS_BOT_TOKEN": "dummy-secret"})
            try:
                time.sleep(.5)
                self.assertFalse((root/"relaunched").exists())
                self.assertIsNone(proc.poll())
            finally:
                (logs/"supervisor.stop").touch()
                proc.wait(timeout=10)

    def test_worker_auth_error_does_not_kill_live_client(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            script = root / "client.py"
            script.write_text("import time,pathlib\nprint('403 Client Error: Forbidden', flush=True)\n"
                              "time.sleep(.25)\npathlib.Path('game-finished').touch()\n")
            messages = []
            reason, _, _ = s.run_child([sys.executable, "-u", str(script)], root,
                                       root/"stop", messages.append)
            self.assertTrue((root/"game-finished").exists())
            self.assertEqual(reason, "exit")
            self.assertTrue(any("Client exited with code 0" in line for line in messages))

    def test_output_eof_is_not_client_exit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            script = root / "client.py"
            script.write_text("import os,time,pathlib\nos.close(1); os.close(2)\n"
                              "time.sleep(.35)\npathlib.Path('game-finished').touch()\n")
            messages = []
            s.run_child([sys.executable, "-u", str(script)], root, root/"stop", messages.append)
            self.assertTrue((root/"game-finished").exists())
            self.assertTrue(any("output closed" in line for line in messages))

    def test_same_bot_root_rejects_second_supervisor_with_other_logs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/"lichess-bot.py").write_text("raise AssertionError('must not start')\n")
            with s.exclusive_lock(root/".blackthink-supervisor.lock"):
                result = subprocess.run([sys.executable, str(Path(s.__file__).resolve()),
                                         "--bot-root", str(root), "--log-dir", str(root/"otherlogs")],
                                        env={**os.environ, "LICHESS_BOT_TOKEN":"dummy"},
                                        capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertFalse((root/"otherlogs"/"supervisor-state.json").exists())

    def test_child_pipe_error_exits(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            script = root/"fake_client.py"
            script.write_text("raise BrokenPipeError('simulated Windows client failure')\n")
            logs = []
            reason, duration, _ = s.run_child([sys.executable, "-u", str(script)], root, root/"stop", logs.append)
            self.assertEqual(reason, "exit")
            self.assertTrue(any("BrokenPipeError" in line for line in logs))

    def test_no_api_requests_during_persisted_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            script = root / "lichess-bot.py"
            script.write_text("from pathlib import Path\nPath('launched').touch()\n")
            logs = root / "logs"; logs.mkdir()
            s.save_state(logs/"supervisor-state.json", {"failures": 1, "not_before": time.time()+65})
            command = [sys.executable, str(Path(s.__file__).resolve()), "--bot-root", str(root), "--log-dir", str(logs)]
            proc = subprocess.Popen(command, env={**os.environ, "LICHESS_BOT_TOKEN": "dummy-secret"})
            try:
                deadline = time.time()+5
                while not (logs/"supervisor.log").exists() and time.time()<deadline:
                    time.sleep(.05)
                self.assertTrue((logs/"supervisor.log").exists())
                self.assertFalse((root/"launched").exists())
                (logs/"supervisor.stop").touch()
                self.assertEqual(proc.wait(timeout=5), 0)
                self.assertNotIn("dummy-secret", (logs/"supervisor.log").read_text())
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    unittest.main()
