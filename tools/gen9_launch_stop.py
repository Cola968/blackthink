"""Owner order 2026-12-17: start Gen9 (10k-node teacher, auto/GEN_VARIANT_9) right after the running search screens, hard stop of all heavy processes by 22:00,
resume automatically 2026-12-18 09:00 (scheduler lifts OWNER_QUIET itself). Only touches processes found via state.json child pid / my own sprt chains."""
import json,time,subprocess,os,sys
from pathlib import Path
R=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run');A=R/'auto'
def now():return time.strftime('%H%M')
def L(m):open(R/'gen9_launch_stop.log','a').write(time.strftime('%F %T ')+m+'\n')
cap=R/'tm'/'capthist.log'
while now()<'2100':
    if cap.exists() and 'verdict' in cap.read_text():break
    time.sleep(20)
if now()<'2150':
    (A/'config.json').write_text(json.dumps({'workers':14,'conc':14,'games':0,'note':'owner full-load window until 22:00 (Gen9 variant 4)'}))
    sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from n6_ctl_guard import hold_active
    for f in('PAUSE','NIGHT','OWNER_QUIET'):
        if f=='PAUSE' and hold_active(A):L('PAUSE is a HOLD: not removed');continue
        if (A/f).exists():(A/f).unlink()
    L('released PAUSE/NIGHT/OWNER_QUIET; scheduler starts orchestrator+watchdog')
while now()<'2156':time.sleep(15)
# ---- hard stop
(A/'OWNER_QUIET').write_text('owner hold until 2026-12-18 09:00 (hard stop 21:56: heavy work paused, resume 09:00 from saved state)')
(A/'PAUSE').write_text('quiet phase; set by scheduler (owner hold until 2026-12-18 09:00)');(A/'NIGHT').write_text('quiet phase; set by scheduler')
def kill(pid):subprocess.run(['taskkill','/T','/F','/PID',str(pid)],capture_output=True)
try:
    st=json.loads((R/'auto'/'state.json').read_text());ch=st.get('child')
    if ch and ch.get('pid'):kill(ch['pid']);L(f'killed child {ch}')
except Exception as e:L(f'state read: {e}')
time.sleep(5)
ps=subprocess.run(['powershell','-NoProfile','-Command',"Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'gen2-run.(tm_chain|sp-auto|tm.)|n6_gen2_auto|n6_gen2_watchdog|bt_selfplay|bt-s1' } | % { $_.ProcessId.ToString()+' '+$_.Name+' '+$_.CommandLine.Substring(0,[Math]::Min(120,$_.CommandLine.Length)) }"],capture_output=True,text=True).stdout
L('remaining matching procs:\n'+ps)
for l in ps.splitlines():
    if 'gen9_launch_stop' in l:continue
    try:kill(int(l.split()[0]))
    except Exception:pass
L('hard stop done')
