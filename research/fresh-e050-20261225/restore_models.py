"""Restore actual E050 research-only BNNs byte-for-byte. Usage: python restore_models.py GEN13.bnn DEST."""
import json,hashlib,base64,sys
from pathlib import Path
P=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
m=json.load((P/'MODEL-DELTAS.json').open());base=Path(sys.argv[1]).read_bytes();assert sha(base)==m['base_bnn_sha256']
dest=Path(sys.argv[2]);dest.mkdir(exist_ok=False)
for model in m['models']:
 assert model['research_only'] and len(base)==model['size_bytes']
 b=bytearray(base)
 for r in model['delta_spans']:
  off=r['offset'];data=base64.b64decode(r['bytes_base64'],validate=True);assert 0<=off<=len(b)-len(data);b[off:off+len(data)]=data
 assert sha(b)==model['bnn_sha256'];f=dest/model['name'];f.write_bytes(b);assert sha(f.read_bytes())==model['bnn_sha256'];print(f.name,model['bnn_sha256'])
