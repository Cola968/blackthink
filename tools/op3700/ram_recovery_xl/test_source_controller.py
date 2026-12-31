import os,tempfile,pathlib,random,json,copy,time
import chess
import source_controller as a
import source_gate as s
import teacherxl_checkpoint_contract as c
def reject(fn):
 try:fn()
 except (RuntimeError,ValueError,KeyError):return
 raise AssertionError('unexpected acceptance')
def fixture():
 b=chess.Board();rng=random.Random(31);pinned={}
 while not b.outcome(claim_draw=False):
  m=rng.choice(list(b.legal_moves));pinned[b.fen()]=m.uci();b.push(m)
 return pinned
def main():
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);exe=pathlib.Path(__file__).with_name('fake_source_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'fake only')
  os.environ['FAKE_SOURCE_LINE']=json.dumps(fixture())
  p=dict(index=0,gid=0xd0000000,seed=s.seed_for('test',0),phase='mid',target_ply=32,reserved_gids=list(range(0xd0000000,0xd0000011)))
  try:
   x=a.run_attempt(d,'a'*64,p,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64)
   assert x['status']=='INDEPENDENT_FRESH_SOURCE_COMPLETE_EVAL_ONLY' and x['source_result']['root'] is not None
   print('actual fake UCI source complete',len(x['source_result']['full_moves']),'plies',x['observed_keys'],'orbit keys',x['source_bytes'],'bytes')
   p0=d/'source-000';r,k=a.verify_attempt(p0,p,lambda _:False,set());assert r==x['source_result']
   h=c.jread(p0/'HOLD.json');assert set(h['orbits'])=={z.hex() for z in k}
   reject(lambda:a.run_attempt(d,'a'*64,p,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64))
   # Protected path: no root, clean exit, complete reject receipt, all held.
   q=dict(p,index=1,gid=p['gid']+17,reserved_gids=list(range(p['gid']+17,p['gid']+34)))
   y=a.run_attempt(d,'a'*64,q,exe,net,lambda _:True,set(),60,16*1024**2,'b'*64)
   assert y['status']=='INDEPENDENT_FRESH_SOURCE_REJECT_EVAL_ONLY' and y['source_result']['reason']=='PROTECTED_PREFIX'
   q=dict(p,index=2,gid=p['gid']+34,reserved_gids=list(range(p['gid']+34,p['gid']+51)));os.environ['FAKE_SOURCE_OVER']='2'
   reject(lambda:a.run_attempt(d,'a'*64,q,exe,net,lambda _:False,set(),60,16*1024**2,'b'*64))
   h=c.jread(d/'source-002'/'ABORT-HOLD.json');assert len(h['gids'])==17 and len(h['observed_orbits'])>=1 and not (d/'source-002'/'COMPLETE.json').exists()
   del os.environ['FAKE_SOURCE_OVER']
   # Integrity tamper: in-place change only synthetic fixture sandbox; independent replay rejects.
   with (p0/'engine'/'uci.jsonl').open('ab') as f:f.write(b'{}\n')
   reject(lambda:a.verify_attempt(p0,p,lambda _:False,set()))
  finally:os.environ.pop('FAKE_SOURCE_LINE',None);os.environ.pop('FAKE_SOURCE_OVER',None)
 print('FAKE SOURCE E2E PASS: independent raw replay, natural terminal candidate, protected reject, overbudget ABORT_HOLD, duplicate refusal and checksum alteration refusal.')
if __name__=='__main__':main()
