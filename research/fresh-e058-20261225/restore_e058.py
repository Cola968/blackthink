"""Restore actual E058 research BNNs exactly. Usage: python restore_e051.py GEN13.bnn DEST"""
import json,hashlib,gzip,struct,sys
from pathlib import Path
P=Path(__file__).resolve().parent;sha=lambda b:hashlib.sha256(b).hexdigest()
m=json.load((P/'E058-MODEL-DELTAS.json').open());base=Path(sys.argv[1]).read_bytes();assert sha(base)==m['base_bnn_sha256'];dest=Path(sys.argv[2]);dest.mkdir(exist_ok=False)
for model in m['models']:
 assert model['research_only'] and len(base)==model['size_bytes'];raw=(P/model['delta_file']).read_bytes();assert sha(raw)==model['delta_sha256']
 delta=gzip.decompress(raw);assert len(delta)==5*model['changed_bytes'];b=bytearray(base);last=-1
 for i,v in struct.iter_unpack('<IB',delta):assert last<i<len(b);b[i]=v;last=i
 assert sha(b)==model['bnn_sha256'];f=dest/model['name'];f.write_bytes(b);assert sha(f.read_bytes())==model['bnn_sha256'];print(f.name,model['bnn_sha256'])
