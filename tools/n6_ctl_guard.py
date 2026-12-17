"""Shared safety helpers for the Gen-2 control files (auto/PAUSE, auto/NIGHT, auto/OWNER_QUIET, ctl9/RUNNING). Pure stdlib, never raises.
- hold_active(A): True if auto/PAUSE starts with 'HOLD' (owner/review hold). Such a PAUSE must never be removed by a script.
- safe_unlink_pause(A, own_prefixes=()): removes PAUSE only if it is not a HOLD and (when own_prefixes given) starts with one of them. Returns True if removed.
- ctl_running(R): pid (int) of a live control chain that owns the machine (file <root>/ctl9/RUNNING holding a pid), else None. Missing/stale/garbled file -> None.
- acquire_ctl(R)/release_ctl(R): used by n6_gen9_control.py. Missing files mean 'free' (safe default for the orchestrator)."""
import os
from pathlib import Path


def pid_alive(pid):
    try:
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        code = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
        return code.value == 259
    except Exception:
        try: os.kill(int(pid), 0); return True
        except Exception: return False


def hold_active(A):
    try: return (Path(A) / 'PAUSE').read_text(encoding='utf-8', errors='ignore').lstrip('\ufeff \t\r\n').upper().startswith('HOLD')
    except OSError: return False


def safe_unlink_pause(A, own_prefixes=()):
    p = Path(A) / 'PAUSE'
    if not p.exists() or hold_active(A): return False
    if own_prefixes:
        try:
            if not p.read_text(encoding='utf-8', errors='ignore').startswith(tuple(own_prefixes)): return False
        except OSError: return False
    try: p.unlink(); return True
    except OSError: return False


def ctl_running(R):
    try:
        pid = int((Path(R) / 'ctl9' / 'RUNNING').read_text().split()[0])
        return pid if pid_alive(pid) else None
    except Exception: return None


def acquire_ctl(R):
    try: (Path(R) / 'ctl9').mkdir(exist_ok=True); (Path(R) / 'ctl9' / 'RUNNING').write_text(str(os.getpid()))
    except OSError: pass


def release_ctl(R):
    f = Path(R) / 'ctl9' / 'RUNNING'
    try:
        if int(f.read_text().split()[0]) == os.getpid(): f.unlink()
    except Exception: pass
