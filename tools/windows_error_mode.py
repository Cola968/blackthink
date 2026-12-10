"""Noninteractive engine subprocesses on Windows. Do not mask failures."""
import os

def suppress_modal_error_dialogs():
    if os.name!="nt":
        return
    import ctypes
    k=ctypes.windll.kernel32
    # Inherited by child processes unless they explicitly set their own mode.
    # Preserve preexisting process flags; suppress critical errors, GP faults
    # and open-file modal dialogs. Exit codes and timeouts remain unchanged.
    k.SetErrorMode(k.GetErrorMode() | 0x0001 | 0x0002 | 0x8000)
