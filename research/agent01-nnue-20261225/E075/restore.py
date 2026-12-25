from pathlib import Path
import hashlib,gzip,json,argparse
def sha(x):return hashlib.sha256(x).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--gen13',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
r=Path(__file__).resolve().parent;m=json.loads((r/'PORTABLE-MANIFEST.json').read_text());base=a.gen13.read_bytes();assert sha(base)==m['original_sha256'];a.out.mkdir(exist_ok=True,parents=True)
for q in m['recipes']:
 parts=[]
 for x in q['chunks']:
  z=(r/x['name']).read_bytes();assert len(z)==x['bytes'] and sha(z)==x['sha256'];parts.append(z)
 z=b''.join(parts);assert sha(z)==q['delta_sha256'];delta=gzip.decompress(z);assert len(delta)==len(base);raw=bytes(i^j for i,j in zip(base,delta));assert sha(raw)==q['bnn_sha256'];f=a.out/f'RESEARCH-ONLY-E075-seed{q["seed"]}-{q["arm"]}.bnn';f.write_bytes(raw);print(f.name,sha(raw))
