import os,tempfile,pathlib,json
import source_controller_pidns as ns
import source_controller as a
import source_gate as s
import teacherxl_checkpoint_contract as c
from test_source_controller import fixture

def reject(fn):
    try:fn()
    except (RuntimeError,ValueError,KeyError,FileNotFoundError):return
    raise AssertionError('unexpected acceptance')

def main():
    ns.install()
    with tempfile.TemporaryDirectory() as t:
        d=pathlib.Path(t);exe=pathlib.Path(a.__file__).with_name('fake_source_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'fake only')
        os.environ['FAKE_SOURCE_LINE']=json.dumps(fixture());gid=0xf1000000
        p=dict(index=0,gid=gid,seed=s.seed_for('test-pidns',0),phase='mid',target_ply=32,reserved_gids=list(range(gid,gid+17)))
        bad=dict(p,gid=0xd0000000,reserved_gids=list(range(0xd0000000,0xd0000011)));reject(lambda:ns.run_attempt(d,'a'*64,bad,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64));assert not (d/'source-000').exists()
        try:
            x=ns.run_attempt(d,'a'*64,p,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64);assert x['status']=='INDEPENDENT_FRESH_SOURCE_COMPLETE_EVAL_ONLY'
            src=d/'source-000';e=src/'engine';assert c.jread(e/'NAMESPACE-EXIT.json')['pid_ns']==ns.namespace();r,k=ns.verify_attempt(src,p,lambda _:False,set());assert r==x['source_result']
            reject(lambda:ns.run_attempt(d,'a'*64,p,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64))
            q=e/'SPAWN-IDENTITY.json';raw=q.read_bytes();j=c.jread(q);j['pid_ns']='pid:[1]';q.chmod(0o644);q.write_bytes(c.canon(j));reject(lambda:ns.verify_attempt(src,p,lambda _:False,set()));q.write_bytes(raw)
            j=c.jread(q);del j['pid_ns'];q.write_bytes(c.canon(j));reject(lambda:ns.verify_attempt(src,p,lambda _:False,set()));q.write_bytes(raw)
            j=c.jread(q);j['start_ticks']=0;q.write_bytes(c.canon(j));reject(lambda:ns.verify_attempt(src,p,lambda _:False,set()));q.write_bytes(raw)
            proof=src/'NAMESPACE-COMPLETE.json';saved=proof.read_bytes();proof.unlink();reject(lambda:ns.verify_attempt(src,p,lambda _:False,set()));proof.write_bytes(saved)
            reject(lambda:ns.group_proof(999999999,'pid:[1]',ns.boot()))
            r,k=ns.verify_attempt(src,p,lambda _:False,set());assert r==x['source_result']
            print('FAKE PIDNS source PASS',len(r['full_moves']),'plies',len(k),'holds; wrong namespace/missing/start-ticks/complete/forbidden GID/duplicate rejected')
        finally:os.environ.pop('FAKE_SOURCE_LINE',None)
if __name__=='__main__':main()
