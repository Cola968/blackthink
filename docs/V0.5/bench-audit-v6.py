import os,sys,time,tempfile,random,json,hashlib
from pathlib import Path
sys.path.insert(0,"tools")
import chess,nnue_data as new,legacy_data as old
def main():
 rng=random.Random(9217);want=50000;shards=8;rows=0;seen=set();ph={};games=[];files=[]
 with tempfile.TemporaryDirectory() as d:
  root=Path(d);stream={f"{s}-{i:03d}.jsonl":(root/f"{s}-{i:03d}.jsonl").open("wb") for s in ("train","validation") for i in range(shards)}
  counts={k:0 for k in stream};config={"schema":1,"seed":5,"random_plies":0,"max_plies":160,"sample_every":1}
  opts=dict(seed=0,validation_percent=10,shards=shards,max_cp=1000,include_unfinished=False,opening_exclusion_positions=[])
  gi=0
  while rows<want:
   b=chess.Board();split="validation" if int(new.digest(f"0:split:{gi}".encode())[:16],16)%100<10 else "train"
   for _ in range(160):
    moves=list(b.legal_moves)
    if not moves or b.is_game_over():break
    mv=rng.choice(moves)
    if not b.is_check() and not b.is_capture(mv) and not mv.promotion:
     fen=b.fen();lid=new.leakage_id(b)
     if lid not in seen:
      seen.add(lid);pid=new.position_id(b);phase=new.phase(b);name=f"{split}-{int(pid[:16],16)%shards:03d}.jsonl"
      row=dict(fen=fen,bestmove=mv.uci(),game_index=gi,position_id=pid,phase=phase,mate=None,score_cp=0,result_stm=.5)
      stream[name].write(new.canonical(row).encode());counts[name]+=1;key=f"{split}:{phase}";ph[key]=ph.get(key,0)+1;rows+=1
      if rows>=want:break
    b.push(mv)
   games.append(dict(index=gi,sha256="test"));gi+=1
  for name,f in stream.items():
   f.close();files.append(dict(file=name,rows=counts[name],sha256=new.file_digest(root/name)))
  m=dict(schema=new.SCHEMA,source_config=config,source_config_sha256=new.digest(new.canonical(config).encode()),export=opts,games=games,files=files,phase_counts=ph)
  (root/"manifest.json").write_text(new.canonical(m))
  def measure(fn):
   t=time.perf_counter();v=fn();return time.perf_counter()-t,v
  a,x=measure(lambda:old.verify_dataset(root));b,y=measure(lambda:new.verify_dataset(root,workers=1));c,z=measure(lambda:new.verify_dataset(root,workers=4));assert x==y==z
  print(json.dumps(dict(rows=rows,legacy_seconds=a,v6_serial_seconds=b,v6_four_workers_seconds=c,serial_speedup=a/b,parallel_speedup=a/c,cpu_count=os.cpu_count()),indent=2))
if __name__=="__main__":main()
