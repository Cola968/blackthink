"""Supervise the official lichess-bot client without polling the Lichess API."""
import argparse
import contextlib
import ctypes
import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import sys
import threading
import time

RATE_LIMIT = re.compile(
    r"\b429\s+(?:Client Error|Too Many Requests)|"
    r"\bHTTP\s*(?:Error\s*)?429\b|"
    r"please don.t poll this endpoint|"
    r"Endpoint /\S+ is rate limited|/api/\S+ is rate-limited",
    re.I,
)
WAIT_SECONDS = re.compile(
    r"(?:waiting|retry in|retry.after[:=]?)\s+"
    r"(?:(\d+):(\d{2}):(\d{2}(?:\.\d+)?)|(\d+(?:\.\d+)?))"
    r"(?![\d:.])\s*(?:seconds|s\b)?", re.I)
AUTH_ERROR = re.compile(r"\b(?:401|403)\s+(?:Client Error|Unauthorized|Forbidden)", re.I)
HEALTHY_SECONDS = 600
MAX_FAILURES = 5


def retry_seconds(line):
    """Official client logs timedelta strings as well as numeric seconds."""
    match = WAIT_SECONDS.search(line)
    if not match:
        return None
    hours, minutes, seconds, numeric = match.groups()
    if numeric is not None:
        return float(numeric)
    if int(minutes) >= 60 or float(seconds) >= 60:
        return None
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


@contextlib.contextmanager
def exclusive_lock(path):
    """Lock one stable file; the OS releases the lock even after a crash."""
    with path.open("a+b") as file:
        if file.tell() == 0:
            file.write(b"0")
            file.flush()
        file.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == "nt":
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(file, fcntl.LOCK_UN)


class ChildTree:
    """Contain our own client subprocess tree, not unrelated Python processes."""
    def __init__(self, command, cwd):
        self.job = None
        kwargs = {"start_new_session": True} if os.name != "nt" else {}
        if os.name == "nt":
            from ctypes import wintypes as w
            class Basic(ctypes.Structure):
                _fields_ = [("per_process", ctypes.c_int64), ("per_job", ctypes.c_int64),
                            ("flags", w.DWORD), ("min_ws", ctypes.c_size_t), ("max_ws", ctypes.c_size_t),
                            ("active", w.DWORD), ("affinity", ctypes.c_size_t),
                            ("priority", w.DWORD), ("scheduling", w.DWORD)]
            class IO(ctypes.Structure):
                _fields_ = [(name, ctypes.c_uint64) for name in
                            ("read", "write", "other", "read_bytes", "write_bytes", "other_bytes")]
            class Extended(ctypes.Structure):
                _fields_ = [("basic", Basic), ("io", IO)] + [
                    (name, ctypes.c_size_t) for name in ("process_mem", "job_mem", "peak_process", "peak_job")]
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
            k.CreateJobObjectW.restype = w.HANDLE
            k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
            k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
            k.CloseHandle.argtypes = [w.HANDLE]
            self.k = k
            self.job = k.CreateJobObjectW(None, None)
            if not self.job:
                raise ctypes.WinError(ctypes.get_last_error())
            info = Extended()
            info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k.SetInformationJobObject(self.job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                k.CloseHandle(self.job)
                raise ctypes.WinError(ctypes.get_last_error())
        try:
            # A startup pipe keeps the client from launching any descendants
            # before it has been assigned to its Windows job.
            if os.name == "nt":
                command = [sys.executable, "-u", "-c",
                           "import os,sys,runpy; assert sys.stdin.buffer.read(1)==b'1'; "
                           "sys.argv=sys.argv[1:]; sys.path.insert(0,os.getcwd()); runpy.run_path(sys.argv[0],run_name='__main__')",
                           *command[2:]]
            self.proc = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", **kwargs)
            if self.job and not self.k.AssignProcessToJobObject(self.job, int(self.proc._handle)):
                self.proc.kill()
                self.proc.wait()
                raise ctypes.WinError(ctypes.get_last_error())
            if self.job:
                self.proc.stdin.write("1")
                self.proc.stdin.flush()
            self.proc.stdin.close()
        except BaseException:
            if self.job:
                self.k.CloseHandle(self.job)
            raise

    def close(self):
        if self.job:
            self.k.CloseHandle(self.job)
            self.job = None
        elif os.name != "nt":
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=10)


def load_state(path):
    if not path.exists():
        return {"failures": 0, "not_before": 0}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data["failures"], int) or data["failures"] < 0:
        raise ValueError("Invalid supervisor state")
    if not isinstance(data["not_before"], (int, float)) or not 0 <= data["not_before"] < 1e12:
        raise ValueError("Invalid supervisor cooldown")
    return data


def save_state(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def next_state(old, reason, uptime, now, suggested_wait=0):
    failures = (0 if uptime >= HEALTHY_SECONDS else old["failures"]) + 1
    delay = min(900, 65 * 2 ** min(failures - 1, 4)) if reason == "rate_limit" else min(300, 15 * 2 ** min(failures - 1, 4))
    # Never shorten a previously recorded cooldown or a reported wait.
    return {"failures": failures, "not_before": max(old["not_before"], now + max(delay, suggested_wait))}


def wait_until(deadline, stop):
    while not stop.exists():
        remaining = deadline - time.time()
        if remaining <= 0:
            return True
        time.sleep(min(.25, remaining))
    return False


def run_child(command, cwd, stop, log, on_rate_limit=None):
    lines = queue.Queue()
    child = ChildTree(command, cwd)
    started = time.monotonic()

    def read():
        try:
            for line in child.proc.stdout:
                lines.put(line.rstrip())
        finally:
            lines.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reason, suggested_wait = "exit", 0
    output_closed = False
    exited_at = None
    auth_seen = False
    rate_deadline = 0
    try:
        while True:
            if stop.exists():
                reason = "stop"
                break
            # A closed output pipe is not evidence that the client has exited.
            # A Windows game worker may also keep the pipe open after parent exit.
            if child.proc.poll() is not None:
                if exited_at is None:
                    exited_at = time.monotonic()
                if output_closed or time.monotonic() - exited_at >= 1:
                    break
            if output_closed:
                time.sleep(.1)
                continue
            try:
                line = lines.get(timeout=.2)
            except queue.Empty:
                continue
            if line is None:
                output_closed = True
                log("Client output closed; checking process status without terminating it.")
                continue
            log(line)
            if RATE_LIMIT.search(line):
                # Record the server cooldown for a later unexpected client exit,
                # but never kill the client here: a game stream may still be live.
                reason = "rate_limit"
                delay = retry_seconds(line)
                if delay is not None:
                    suggested_wait = max(suggested_wait, delay)
                rate_deadline = max(rate_deadline, time.monotonic() + max(65, suggested_wait))
                if on_rate_limit is not None:
                    on_rate_limit(suggested_wait)
                continue
            if AUTH_ERROR.search(line):
                # A worker/chat/other endpoint may report 403 while a live game
                # is still running. Never terminate the process for a log line.
                if re.search(r"\b401\s", line) or "/api/account" in line:
                    auth_seen = True
                log("Authorization error observed; leaving running client untouched.")
        if reason != "stop":
            log(f"Client exited with code {child.proc.returncode}.")
            if reason == "rate_limit":
                remaining = rate_deadline - time.monotonic()
                if remaining <= 0:
                    reason, suggested_wait = "exit", 0
            # A generic worker 403 is not proof of an invalid account token.
            if auth_seen and reason != "rate_limit" and time.monotonic() - started < 10:
                reason = "auth"
    finally:
        child.close()
        reader.join(timeout=5)
        child.proc.stdout.close()
    return reason, time.monotonic() - started, suggested_wait


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot-root", type=Path, required=True)
    parser.add_argument("--log-dir", type=Path, required=True)
    parser.add_argument("--reset-failures", action="store_true",
                        help="Reset failure budget after manual diagnosis; preserves cooldown.")
    parser.add_argument("--ensure-all-clocks", "--ensure-rapid-clock", action="store_true",
                        help="Widen local incoming challenge filters for all supported real-time clocks.")
    parser.add_argument("--engine-preflight", action="store_true",
                        help="Check the configured UCI engine offline before the client starts.")
    args = parser.parse_args()
    if os.name == "nt":
        # Inherited by children: missing DLL/crash dialogs must not block a
        # headless bot process waiting for someone to click OK.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    args.log_dir.mkdir(parents=True, exist_ok=True)
    stop = args.log_dir / "supervisor.stop"
    state_path = args.log_dir / "supervisor-state.json"
    token = os.environ.get("LICHESS_BOT_TOKEN")
    if not token:
        parser.error("LICHESS_BOT_TOKEN is missing")
    entry = args.bot_root / "lichess-bot.py"
    if not entry.is_file():
        parser.error("Official lichess-bot.py not found")
    try:
        with exclusive_lock(args.bot_root / ".blackthink-supervisor.lock"), \
             exclusive_lock(args.log_dir / "supervisor.lock"):
            stop.unlink(missing_ok=True)
            state = load_state(state_path)
            # The first supervised launch may follow a legacy client 429.
            if not state_path.exists():
                state["not_before"] = time.time() + 65
                save_state(state_path, state)
            if args.reset_failures:
                state["failures"] = 0
                save_state(state_path, state)
            with (args.log_dir / "supervisor.log").open("a", encoding="utf-8", buffering=1) as logfile:
                def log(line):
                    logfile.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line.replace(token, "[REDACTED]") + "\n")
                log("Supervisor started. No separate API probes.")
                if args.ensure_all_clocks:
                    try:
                        from challenge_clock import update_config
                        changes = update_config(args.bot_root / "config.yml")
                    except Exception as error:
                        # Never echo YAML errors: they may contain private config values.
                        log(f"Challenge clock configuration failed: {type(error).__name__}")
                        return 4
                    log("All real-time challenge clocks configured; updated keys: " +
                        (", ".join(changes) if changes else "none"))
                if args.engine_preflight:
                    try:
                        from engine_preflight import check_engine
                        check_engine(args.bot_root)
                    except Exception as error:
                        log(f"Offline UCI preflight failed: {type(error).__name__}; no online client started.")
                        return 5
                    log("Offline UCI preflight passed (white and black legal moves).")
                while not stop.exists():
                    if state["failures"] >= MAX_FAILURES:
                        log("Failure budget exhausted. Diagnose before manual reset.")
                        return 2
                    if state["not_before"] > time.time():
                        log(f"Waiting for recorded cooldown until {time.ctime(state['not_before'])}.")
                    if not wait_until(state["not_before"], stop):
                        break
                    log("Starting official client.")
                    def persist_rate_limit(suggested_wait):
                        # Record immediately, even if a live game keeps the client
                        # running or the supervisor is stopped before client exit.
                        deadline = time.time() + max(65, suggested_wait)
                        if deadline > state["not_before"]:
                            state["not_before"] = deadline
                            save_state(state_path, state)

                    reason, uptime, suggested = run_child(
                        [sys.executable, "-u", str(entry.resolve())], args.bot_root, stop, log, persist_rate_limit)
                    if reason == "stop":
                        break
                    if reason == "auth":
                        log("Authentication error: no automatic reconnect.")
                        return 3
                    state = next_state(state, reason, uptime, time.time(), suggested)
                    save_state(state_path, state)
                    log(f"Client {reason}; failures={state['failures']}; "
                        f"next attempt no earlier than {time.ctime(state['not_before'])}.")
                log("Supervisor stopped.")
                return 0
    except OSError as error:
        # Do not write arbitrary process/environment contents on startup failure.
        print(f"Supervisor refused or failed to start: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
