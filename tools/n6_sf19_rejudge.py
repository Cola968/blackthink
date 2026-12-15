#!/usr/bin/env python3
"""Fresh common-reference SF19 judge for the N6 budget screen.

Input: CSV rejudge-rows.csv (idx + named *_move columns), JSONL suite with
idx/fen, native SF19 binary, expected SHA256. Run with tools/ on PYTHONPATH.
One job per position/move, reset engine for every search; no archive labels.
Mate scores use signed (10000 - distance). Bound flags are retained in info.
"""
import argparse, csv, json, concurrent.futures, threading, re, pathlib
from n6_candidate_screen import read,UCI,sha

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--engine',type=pathlib.Path,required=True)
 p.add_argument('--engine-sha256',required=True)
 p.add_argument('--suite',type=pathlib.Path,required=True)
 p.add_argument('--moves',type=pathlib.Path,required=True)
 p.add_argument('--out',type=pathlib.Path,required=True)
 p.add_argument('--workers',type=int,default=5)
 p.add_argument('--nodes',type=int,default=500000)
 p.add_argument('--ids',type=pathlib.Path,help='optional JSON array of position indices')
 args=p.parse_args()
 assert sha(args.engine)==args.engine_sha256,'judge SHA mismatch'
 suite={r['idx']:r for r in read(args.suite)}
 with args.moves.open(newline='') as f: rows={int(r['idx']):r for r in csv.DictReader(f)}
 ids=sorted(rows) if args.ids is None else json.loads(args.ids.read_text())
 assert len(ids)==len(set(ids)) and set(ids)<=set(rows)<=set(suite)
 moves={i:sorted({v for k,v in rows[i].items() if k.endswith('_move') and v}) for i in ids}
 existing={(r['idx'],r['forced']):r for r in read(args.out)} if args.out.exists() else {}
 tasks=[(i,m) for i in ids for m in [None]+moves[i] if (i,m) not in existing]
 lock=threading.Lock();count=0
 with args.out.open('a') as f, concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
  def work(batch):
   nonlocal count
   e=UCI(args.engine,{'Threads':1,'Hash':128,'Move Overhead':0})
   try:
    for i,m in batch:
     r=e.run(suite[i],args.nodes,m)
     if m is not None and r['move']!=m:raise RuntimeError('wrong forced move')
     match=re.search(r'score (cp|mate) (-?\d+)',r['info']);v=int(match[2]);score=v if match[1]=='cp' else (10000-abs(v))*(1 if v>0 else -1)
     row=dict(idx=i,forced=m,move=r['move'],score=score,raw_score=[match[1],v],depth=r['depth'],nodes=r['nodes'],info=r['info'])
     with lock:
      f.write(json.dumps(row,separators=(',',':'))+'\n');f.flush();count+=1
      if count%25==0:print(count,len(tasks),flush=True)
   finally:e.close()
  list(pool.map(work,[tasks[i::args.workers] for i in range(args.workers)]))
 print('COMPLETE',count,flush=True)
if __name__=='__main__':main()
