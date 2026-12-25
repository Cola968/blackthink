"""Lossless trained BNN XOR delta vs exact width-matched neutral own A3 start. No raw data."""
from pathlib import Path
import numpy as np,hashlib,gzip,json,sys
P=Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
r=json.load((P/'RESULT.json').open());start=json.load((P/'START-NEUTRAL-RECEIPT.json').open());out=P/'MODEL-DELTAS';out.mkdir(exist_ok=True)
rs=[]
for x in r['results']:
 H=x['width'];seed=x['seed'];base=P/f'NEUTRAL-A3-H{H}.bnn';model=P/'RESEARCH-ONLY-E062-runs'/x['bnn'];assert sha(base)==start['neutral'][str(H)]['sha256'] and sha(model)==x['bnn_sha256']
 a=np.frombuffer(base.read_bytes(),'u1');b=np.frombuffer(model.read_bytes(),'u1');assert a.shape==b.shape
 d=np.bitwise_xor(a,b).tobytes();f=out/f'H{H}-seed{seed}-epoch{x["epoch"]}.xor.gz';f.write_bytes(gzip.compress(d,compresslevel=9,mtime=0))
 restored=np.bitwise_xor(a,np.frombuffer(gzip.decompress(f.read_bytes()),'u1')).tobytes();assert hashlib.sha256(restored).hexdigest()==sha(model)
 rs.append(dict(width=H,seed=seed,base_sha256=sha(base),bnn_sha256=sha(model),delta=f.name,delta_sha256=sha(f),delta_bytes=f.stat().st_size,exact_restore=True))
 print(rs[-1],flush=True)
(P/'WIDTH-MODEL-DELTAS.json').write_text(json.dumps(dict(scope='Research only; reproduce neutral bases from exact own A3 original; no raw data',original_A3_sha256=start['source'],results=rs),indent=2)+'\n')
