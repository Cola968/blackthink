"""Waits for the Codex CPU window to end (cpu_window.json owner != codex), then runs the single-core scans one after another until 21:50 (quiet from 22:00)."""
import json,time,subprocess,sys
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');H=W/'gen2-run'/'analysis';py=str(W/'pytorch-v05-cu132/Scripts/python.exe')
def late(): t=time.localtime();return t.tm_hour>=22 or t.tm_hour<9 or (t.tm_hour==21 and t.tm_min>=50)
def L(m): (H/'chain.log').open('a').write(time.strftime('%H:%M:%S ')+m+'\n')
while True:
    try: ow=json.loads((W/'gen2-run/auto/cpu_window.json').read_text(encoding='utf-8-sig')).get('owner')
    except Exception: ow='?'
    if ow!='codex' and (W/'gen2-run/auto/CODEX_WINDOW').exists()==False: break
    time.sleep(30)
L('Codex window over -> scans start')
for tag in ('a8f','a6f'):
    for opp in ('sonnet-5.5','opus-5.5','fable-5.2','stash-37','stash-33','stash-30'):
        d=H/f'scan-{tag}-{opp}.done'
        if d.exists(): continue
        if late(): L('quiet time reached, stopping');sys.exit(0)
        r=subprocess.run([py,'-u',str(H/'a8f_scan.py'),tag,opp],capture_output=True,text=True,stdin=subprocess.DEVNULL,creationflags=0x4000)  # BELOW_NORMAL
        if r.returncode==0: d.write_text('done');L(f'{tag} {opp} done')
        else: L(f'{tag} {opp} FAILED {r.stderr[-200:]}')
L('all scans finished')
