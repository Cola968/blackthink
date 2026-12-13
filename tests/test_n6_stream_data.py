import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_stream_data import MMapSplit, ChunkShuffle

with tempfile.TemporaryDirectory() as td:
    p=Path(td); files=[]
    for i,(start,end) in enumerate([(0,23),(23,23),(23,79),(79,103)]):
        b=np.arange(start,end,dtype=np.uint8).reshape(-1,1)*np.ones((1,32),dtype=np.uint8)
        name=f'train-{i}.btd'; (p/name).write_bytes(b.tobytes())
        files.append(dict(file=name,split='train',rows=end-start,sha256=hashlib.sha256(b.tobytes()).hexdigest()))
    (p/'manifest.json').write_text(json.dumps(dict(format='BTDATA1',record_bytes=32,files=files)))
    d=MMapSplit(p,'train'); assert d.read(19,81)[:,0].tolist()==list(range(19,81))
    a=ChunkShuffle(d,4,16,7)
    ids=ChunkShuffle(d,4,16,7)
    full=d.read(0,d.shape[0])
    for epoch in range(5):
        batches=[a.batch_at(epoch,k) for k in range(25)]
        assert np.array_equal(full[np.concatenate([ids.indices_at(epoch,k) for k in range(25)])],np.concatenate(batches))
        rows=np.concatenate(batches)[:,0]; assert len(set(rows))==100 and len(rows)==100
        for k in (0,1,7,24,3):
            assert np.array_equal(full[ids.indices_at(epoch,k)],batches[k])
            assert np.array_equal(full[ChunkShuffle(d,4,16,7).indices_at(epoch,k)],batches[k])
            assert np.array_equal(ids.batch_at(epoch,k),batches[k])
            assert np.array_equal(ChunkShuffle(d,4,16,7).batch_at(epoch,k),batches[k])
    p0=p/files[0]['file']; p0.write_bytes(b'\0'*p0.stat().st_size)
    try: MMapSplit(p,'train')
    except ValueError: pass
    else: raise AssertionError('hash mismatch accepted')
print('stream: shard crossing, empty shards, coverage, deterministic resume, checksum PASS')
