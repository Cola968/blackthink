"""night data production and Turbo 60 stage 2 in one: the variants of turbo-night.json take turns of equal length (same threads, so same CPU time), each with its own folder DATA/<name>. night_turbo.py [--test]
turbo-night.json: {"net":..., "data":..., "minutes":30, "threads":5, "exe":..., "variants":[{"name":..,"nodes":..,"env":{..}}]}
A variant with its own "data" folder is kept apart from the regular production (Turbo 60: locked until confirmed by matches, owner 31.12.).
The order rotates from round to round. Resumable: turns.jsonl counts finished turns; an interrupted turn is logged as cut and its files are kept (cut files are handled by the merge)."""
import json,os,subprocess,sys,time
from pathlib import Path
C=Path(__file__).resolve().parent; test='--test' in sys.argv; P=json.load(open(C/'turbo-night.json')); D=Path(P['data'])/('test' if test else ''); D.mkdir(parents=True,exist_ok=True); L=D/'turns.jsonl'; V=P['variants']; T=len(L.read_text().splitlines()) if L.exists() else 0; (D/'TEACHER.txt').write_text(P['net'])
while True:
    r,k=divmod(T,len(V)); v=V[(k+r)%len(V)]; d=Path(v['data'])/('test' if test else '')/v['name'] if 'data' in v else D/v['name']; d.mkdir(parents=True,exist_ok=True); m=.2 if test else P['minutes']
    e={**{a:b for a,b in os.environ.items() if not a.startswith('GEN_')},**P['common'],**v['env'],'GEN_MINUTES':str(m)}
    x=dict(turn=T,name=v['name'],start=time.strftime('%F %T'),state='started'); open(L,'a').write(json.dumps(x)+'\n'); t=time.time()
    q=subprocess.run([P['exe'],P['net'],P['exclude'],str(d),str(v['nodes']),str(P['threads']),'500'],capture_output=True,text=True,env=e); o=q.stdout.strip().splitlines()
    print(json.dumps(dict(x,state='done',rc=q.returncode,sec=round(time.time()-t),last=o[-3:] if o else q.stderr[-300:])),flush=True)
    if q.returncode: sys.exit(q.returncode)
    T+=1
    if test and T>=len(V): break
