"""One predeclared geometry correction for KBN/K and KBB/K, separate class lanes."""
import argparse,collections,json,time,os
from pathlib import Path
import chess.engine
from diagnose import oracle_open,play,configure,NEW_OWNER
from targeted import gate_read
from verify_night_selfplay import sha,require
from verify_diagnostic_v3 import verify,boot

def run(root,manifest,tbdir,guide,out,seconds):
 exe,net,_=gate_read(root/'quarantine-gate.json');m=json.loads(manifest.read_text());require(m['owner']==NEW_OWNER and m['oracle_sha']==sha(tbdir/'receipt.json'),'wrong manifest');tb=oracle_open(tbdir);out.mkdir(exist_ok=False);t=time.monotonic();deadline=t+seconds;summary=collections.defaultdict(collections.Counter);finished=0;rows=[s for s in m['starts'] if s['name'] in ('KBN-K','KBB-K')]
 try:
  with (out/'games.jsonl').open('x') as stream,chess.engine.SimpleEngine.popen_uci([str(guide)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
   configure(attack,net);configure(defend,net)
   for i,s in enumerate(rows):
    v='DiagKbnGuide' if s['name']=='KBN-K' else 'DiagKbbGuide';attack.configure({'DiagKbnGuide':int(v=='DiagKbnGuide'),'DiagKbbGuide':int(v=='DiagKbbGuide')})
    for b in ([10000,20000] if i%2==0 else [20000,10000]):
     if time.monotonic()>deadline:break
     g=play(attack,defend,s,b,v,tb,deadline);stream.write(json.dumps(g,separators=(',',':'))+'\n');stream.flush();os.fsync(stream.fileno());finished+=1;z=summary[f'{v}:{b}:{s["name"]}:2'];z['won']+=g['attacker_win'];z['games']+=1;z['nodes']+=g['nodes'];z['search_ms']+=round(g['search_seconds']*1000);z['unresolved']+=g['result'] is None
 finally:tb.close()
 report={'status':'EVAL_ONLY_COMPLETE_MATRIX' if finished==len(rows)*2 else 'EVAL_ONLY_PARTIAL_MATRIX','mode':'guide','owner':NEW_OWNER,'manifest_sha':sha(manifest),'oracle_receipt_sha':sha(tbdir/'receipt.json'),'attack_engine_sha':sha(guide),'defender_engine_sha':sha(exe),'network_sha':sha(net),'source_sha':sha(__file__),'games':finished,'expected':len(rows)*2,'wall_seconds':time.monotonic()-t,'stats':{k:dict(v) for k,v in summary.items()},'ledger_sha':sha(out/'games.jsonl')};(out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report),flush=True)

def audit(manifest,tbdir,baseline,candidate,out):
 tb=oracle_open(tbdir);base,b0=verify(manifest,baseline,tb);alt,b1=verify(manifest,candidate,tb);tb.close();m=json.loads(manifest.read_text());z={}
 for name,v in [('KBN-K','DiagKbnGuide'),('KBB-K','DiagKbbGuide')]:
  for n in (10000,20000):
   x=[];y=[]
   for s in m['starts']:
    if s['name']!=name:continue
    a=base.get((s['id'],n,'BASE'));b=alt.get((s['id'],n,v));
    if a and b:x.append(a);y.append(b)
   diff=[int(b['attacker_win'])-int(a['attacker_win']) for a,b in zip(x,y)];ci=boot(diff);z[f'{name}:{n}']={'pairs':len(diff),'base_wins':sum(a['attacker_win'] for a in x),'guide_wins':sum(a['attacker_win'] for a in y),'paired_delta_pp':100*sum(diff)/len(diff) if diff else None,'bootstrap95_pp':[100*q for q in ci] if ci else None,'baseline_total_nodes':sum(a['nodes'] for a in x),'guide_total_nodes':sum(a['nodes'] for a in y),'baseline_search_s':sum(a['search_seconds'] for a in x),'guide_search_s':sum(a['search_seconds'] for a in y),'base_unresolved':sum(a['result'] is None for a in x),'guide_unresolved':sum(a['result'] is None for a in y)}
 report={'status':'EVAL_ONLY','base':b0,'guide':b1,'paired':z,'scope':'Same hard starts, one class-specific correction. No Elo or adoption claim.'};out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(z,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['run','audit']);p.add_argument('--root',required=True);p.add_argument('--manifest',required=True);p.add_argument('--oracle',required=True);p.add_argument('--guide');p.add_argument('--candidate');p.add_argument('--baseline');p.add_argument('--out',required=True);p.add_argument('--seconds',type=int,default=600);a=p.parse_args();mf=Path(a.manifest);tb=Path(a.oracle)
 if a.mode=='run':run(Path(a.root).resolve(),mf,tb,Path(a.guide),Path(a.out),a.seconds)
 else:audit(mf,tb,Path(a.baseline),Path(a.candidate),Path(a.out))
