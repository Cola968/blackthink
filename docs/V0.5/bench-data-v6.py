import sys,json,time,tempfile,hashlib,random
from pathlib import Path
import numpy as np,chess
sys.path.insert(0,"tools")
import nnue_pack as new,legacy_pack as old,nnue_dataqc as qc
rng=random.Random(92123);fens=[]
for g in range(120):
    b=chess.Board()
    for i in range(120):
        if b.is_game_over():break
        fens.append(b.fen());b.push(rng.choice(list(b.legal_moves)))
def timed(fn):
    t=time.perf_counter();v=fn();return time.perf_counter()-t,v
t1,a=timed(lambda:[old.pack_board(chess.Board(f),123,2,i) for i,f in enumerate(fens)])
t2,b=timed(lambda:[new.pack_fen(f,123,2,i) for i,f in enumerate(fens)])
assert a==b
# Synthetic unique BTDATA rows, not legal chess positions or training data.
n=500000;rng=np.random.default_rng(42);data=np.zeros((n,32),dtype=np.uint8)
data[:,:8]=np.frombuffer((0xffffffffff).to_bytes(8,"little"),dtype=np.uint8) # replace with 32 occupied bits
data[:,:8]=np.frombuffer((0xffffffff).to_bytes(8,"little"),dtype=np.uint8)
data[:,8:24]=rng.integers(0,12,(n,16),dtype=np.uint8)|(rng.integers(0,12,(n,16),dtype=np.uint8)<<4)
data[:,24:26]=rng.integers(-1000,1001,n,dtype=np.int16).view(np.uint8).reshape(-1,2)
data[:,26]=rng.integers(0,3,n,dtype=np.uint8);data[:,27]=rng.integers(0,2,n,dtype=np.uint8)
data[:,28:32]=np.arange(n,dtype="<u4").view(np.uint8).reshape(n,4)
with tempfile.TemporaryDirectory() as d:
    p=Path(d);files=[];rows={}
    for split,r in (("train",data[:450000]),("validation",data[450000:])):
        name=split+"-000.btd";b=r.tobytes();(p/name).write_bytes(b)
        files.append(dict(file=name,split=split,rows=len(r),sha256=hashlib.sha256(b).hexdigest()));rows[split]=len(r)
    (p/"manifest.json").write_text(json.dumps(dict(schema=1,format="BTDATA1",record_bytes=32,files=files,rows=rows,label_source="own",dedup="network")))
    t3,x=timed(lambda:old.verify_pack(p));t4,y=timed(lambda:new.verify_pack(p));assert x==y
    t5,_=timed(lambda:qc.split_stats(data))
print(json.dumps(dict(fens=len(fens),fen_old_seconds=t1,fen_new_seconds=t2,fen_speedup=t1/t2,synthetic_records=n,verify_old_seconds=t3,verify_new_seconds=t4,verify_speedup=t3/t4,qc_new_stats_seconds=t5),indent=2))
