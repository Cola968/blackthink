"""Run a local maintenance command while the supervised Lichess bot cannot start."""
import argparse
import os
import pathlib
import subprocess
from supervise_bot import exclusive_lock

def verify_no_legacy_bot():
    if os.name!="nt":
        return # no live Windows deployment here
    # Fail closed if process inspection is denied; never terminate anything.
    script=r"""$ErrorActionPreference='Stop'
$clients=@(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
Where-Object { $_.CommandLine -and $_.CommandLine -match '(?i)lichess-bot\.py' })
if ($clients.Count -ne 0) { exit 3 }
"""
    result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
                          capture_output=True,timeout=30)
    if result.returncode:
        raise RuntimeError("Legacy bot detected or process inspection unavailable; refusing maintenance")

def run(bot_root,command):
    root=pathlib.Path(bot_root).resolve(strict=True)
    if not (root/"lichess-bot.py").is_file():raise ValueError("not a lichess-bot checkout")
    # Same OS lock as supervise_bot.py: excludes a racing supervisor launch.
    with exclusive_lock(root/".blackthink-supervisor.lock"):
        verify_no_legacy_bot()
        return subprocess.run(command,check=False).returncode

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bot-root",required=True)
    p.add_argument("command",nargs=argparse.REMAINDER)
    a=p.parse_args()
    command=a.command[1:] if a.command[:1]==["--"] else a.command
    if not command:p.error("provide a maintenance command after --")
    try:raise SystemExit(run(a.bot_root,command))
    except (OSError,ValueError,RuntimeError) as error:p.exit(2,f"Maintenance refused: {error}\n")
