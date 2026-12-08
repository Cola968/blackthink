#!/usr/bin/env python3
"""Fixed-node NNUE search throughput benchmark for Blackthink UCI networks."""
import argparse, hashlib, json, os, platform, statistics, time
from pathlib import Path
import chess
import chess.engine

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1<<20),b''): h.update(block)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--engine',required=True,type=Path)
    ap.add_argument('--network',action='append',required=True,help='name=network-file')
    ap.add_argument('--fens',required=True,type=Path)
    ap.add_argument('--nodes',type=int,default=100000)
    ap.add_argument('--hash',type=int,default=16)
    ap.add_argument('--out',required=True,type=Path)
    a=ap.parse_args()
    fens=[x.strip() for x in a.fens.read_text(encoding='utf-8').splitlines() if x.strip() and not x.startswith('#')]
    networks=[(x.split('=',1)[0],Path(x.split('=',1)[1]).resolve()) for x in a.network]
    records=[]
    for name,net in networks:
        eng=chess.engine.SimpleEngine.popen_uci(str(a.engine.resolve()),timeout=30)
        try:
            opts={'Hash':a.hash,'EvalFile':str(net)}
            eng.configure({k:v for k,v in opts.items() if k in eng.options})
            for i,fen in enumerate(fens):
                board=chess.Board(fen)
                eng.configure({'Clear Hash':None})
                t=time.perf_counter()
                info=eng.analyse(board,chess.engine.Limit(nodes=a.nodes),info=chess.engine.INFO_ALL)
                elapsed=time.perf_counter()-t
                records.append({'network':name,'network_sha256':sha(net),'position':i,'fen':fen,
                    'target_nodes':a.nodes,'nodes':info.get('nodes'),'nps':info.get('nps'),
                    'elapsed_s':info.get('time',elapsed),'wall_s':elapsed,'depth':info.get('depth'),
                    'seldepth':info.get('seldepth')})
        finally:
            eng.quit()
    summary=[]
    for name,net in networks:
        rows=[r for r in records if r['network']==name]
        summary.append({'network':name,'network_sha256':sha(net),'positions':len(rows),
            'mean_depth':statistics.mean(r['depth'] for r in rows),
            'mean_nodes':statistics.mean(r['nodes'] for r in rows),
            'mean_nps':statistics.mean(r['nps'] for r in rows),
            'mean_engine_time_s':statistics.mean(r['elapsed_s'] for r in rows),
            'mean_wall_s':statistics.mean(r['wall_s'] for r in rows),
            'median_nps':statistics.median(r['nps'] for r in rows)})
    result={'schema':1,'engine':str(a.engine.resolve()),'engine_sha256':sha(a.engine),
      'engine_id':eng.id if False else 'Blackthink UCI','nodes_per_position':a.nodes,'hash_mb':a.hash,
      'position_set_sha256':sha(a.fens),'position_count':len(fens),'python':platform.python_version(),
      'python_chess':chess.__version__,'platform':platform.platform(),'records':records,'summary':summary}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['summary'],indent=2))
if __name__=='__main__': main()
