import copy,hashlib,io,json,pathlib,struct,subprocess,sys,tempfile
import chess,numpy as np
from verify_night_selfplay import packed,orbit
import opus_frozen_crossjoin as x
sha=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b,g: packed(b)[:24]+struct.pack('<hBBI',42,1,packed(b)[24],g)
b=chess.Board(); b.push_uci('e2e4'); c=b.transform(chess.flip_horizontal); d=b.copy(); d.push_uci('e7e5')
rows=[row(b,7),row(c,8),row(d,9),row(d,7)]
ds=np.array([int.from_bytes(hashlib.sha256(orbit(b)).digest()[:8],'little')],dtype='<u8')
gs=np.array([7],dtype='<u4')
assert x.canon(np.frombuffer(b''.join(rows),dtype=np.uint8).reshape(-1,32)).tobytes()==b''.join(orbit(y) for y in [b,c,d,d])
r=x.scan_stream(io.BytesIO(b''.join(rows)),ds,gs,1); assert tuple(r[k] for k in ('digest_hit_rows','gid_hit_rows','both_hit_rows','unique_overlap_rows'))==(2,2,1,3)
for bad in [bytes(32),rows[0][:-1],rows[0][:27]+bytes([3])+rows[0][28:]]:
    try:x.scan_stream(io.BytesIO(bad),ds,gs,1)
    except ValueError:pass
    else:raise AssertionError('malformed row accepted')
with tempfile.TemporaryDirectory() as z:
    p=pathlib.Path(z);pack=p/'pack';pack.mkdir(); paths=['train.btd','val.btd']; ents=[]
    for i,(name,role) in enumerate(zip(paths,['train','validation'])):
        data=b''.join(rows[2*i:2*i+2]);(pack/name).write_bytes(data);ents.append(dict(path=name,sha256=sha(data),rows=2,role=role))
    (p/'d.u64').write_bytes(ds.tobytes());(p/'g.txt').write_text('7\n')
    m=dict(schema=x.SCHEMA,candidate_digests=dict(path='d.u64',sha256=sha(ds.tobytes()),count=1),candidate_gids=dict(path='g.txt',sha256=sha(b'7\n'),count=1),pack_root='pack',pack_files=ents,pack_rows=4,pack_file_count=2)
    def run(m):
        raw=json.dumps(m).encode();(p/'manifest.json').write_bytes(raw)
        return subprocess.run([sys.executable,'-B',str(pathlib.Path(x.__file__).resolve()),str(p/'manifest.json'),sha(raw),'--chunk-rows','1'],capture_output=True,text=True)
    rr=run(m);assert rr.returncode==1 and json.loads(rr.stdout)['totals']['unique_overlap_rows']==3
    for mutate in [lambda a:a.update(pack_rows=3),lambda a:a['pack_files'][0].update(sha256='0'*64),lambda a:a['pack_files'][1].update(role='train'),lambda a:a['candidate_gids'].update(count=0),lambda a:a['candidate_digests'].update(count=0),lambda a:a.update(pack_files=[])]:
        n=copy.deepcopy(m);mutate(n);rr=run(n);assert rr.returncode==2,rr
    (pack/'extra.btd').write_bytes(rows[0]);assert run(m).returncode==2;(pack/'extra.btd').unlink()
    novel=np.array([0],dtype='<u8').tobytes();(p/'d.u64').write_bytes(novel);(p/'g.txt').write_text('99\n')
    m['candidate_digests']['sha256']=sha(novel);m['candidate_gids']['sha256']=sha(b'99\n')
    rr=run(m);assert rr.returncode==0 and json.loads(rr.stdout)['totals']['unique_overlap_rows']==0
print('PASS: canonical orbit parity, 4 rows (digest2/GID2/both1/union3), overlap/clear, 7 invalid manifest/inventory, 3 malformed row rejections')
