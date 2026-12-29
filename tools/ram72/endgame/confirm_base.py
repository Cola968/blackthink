"""Independent fresh confirmation baseline at 10k/20k, fixed 20k defender."""
import argparse,collections,json,time,os
from pathlib import Path
import chess.engine
from diagnose import oracle_open,play,configure,NEW_OWNER
from targeted import gate_read
from verify_night_selfplay import sha,require

def run(root,manifest,tbdir,out,seconds):
 exe,net,_=gate_read(root/'quarantine-gate.json');m=json.loads(manifest.read_text());require(m['owner']==NEW_OWNER and m['oracle_sha']==sha(tbdir/'receipt.json'),'wrong manifest');tb=oracle_open(tbdir);out.mkdir(exist_ok=False);t=time.monotonic();deadline=t+seconds;summary=collections.defaultdict(collections.Counter);finished=0;rows=[s for s in m['starts'] if s['name'] in ('KBN-K','KBB-K')]
 try:
  with (out/'games.jsonl').open('x') as stream,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as attack,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as defend:
   configure(attack,net);configure(defend,net)
   for i,s in enumerate(rows):
    for b in ([10000,20000] if i%2==0 else [20000,10000]):
     if time.monotonic()>deadline:break
     g=play(attack,defend,s,b,'BASE',tb,deadline);stream.write(json.dumps(g,separators=(',',':'))+'\n');stream.flush();os.fsync(stream.fileno());finished+=1;z=summary[f'BASE:{b}:{s["name"]}:2'];z['won']+=g['attacker_win'];z['games']+=1;z['nodes']+=g['nodes'];z['search_ms']+=round(g['search_seconds']*1000);z['unresolved']+=g['result'] is None
 finally:tb.close()
 report={'status':'EVAL_ONLY_COMPLETE_MATRIX' if finished==len(rows)*2 else 'EVAL_ONLY_PARTIAL_MATRIX','mode':'confirm_base','owner':NEW_OWNER,'manifest_sha':sha(manifest),'oracle_receipt_sha':sha(tbdir/'receipt.json'),'attack_engine_sha':sha(exe),'defender_engine_sha':sha(exe),'network_sha':sha(net),'source_sha':sha(__file__),'games':finished,'expected':len(rows)*2,'wall_seconds':time.monotonic()-t,'stats':{k:dict(v) for k,v in summary.items()},'ledger_sha':sha(out/'games.jsonl')};(out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--manifest',required=True);p.add_argument('--oracle',required=True);p.add_argument('--out',required=True);p.add_argument('--seconds',type=int,default=800);a=p.parse_args();run(Path(a.root).resolve(),Path(a.manifest),Path(a.oracle),Path(a.out),a.seconds)
