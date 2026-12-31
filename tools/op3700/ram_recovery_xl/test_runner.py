import os,pathlib,tempfile,time
import chess
import teacherxl_runner as r
import teacherxl_checkpoint_contract as c

def reject(f):
 try:f()
 except (RuntimeError, ValueError):return
 raise AssertionError('unexpected acceptance')
def main():
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);exe=pathlib.Path(__file__).with_name('fake_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'synthetic')
  b=chess.Board()
  e=r.Engine(exe,net,d/'valid',64,time.monotonic()+30,1024*1024,True)
  z=e.query(b,'position fen '+b.fen(),5000,3)
  assert len(z['candidates'])==3 and z['nodes']==5000 and z['cp']==100
  e.close();assert c.jread(d/'valid'/'EXIT.json')['group_empty']
  assert len((d/'valid'/'observed-paths.jsonl').read_text().splitlines())==4
  os.environ['FAKE_NO_MPV']='1'
  reject(lambda:r.Engine(exe,net,d/'unsupported',64,time.monotonic()+30,1024*1024,True));del os.environ['FAKE_NO_MPV']
  assert c.jread(d/'unsupported'/'ABORT-HOLD.json')['group_empty']
  os.environ['FAKE_OVER']='2'
  e=r.Engine(exe,net,d/'overbudget',64,time.monotonic()+30,1024*1024,True)
  reject(lambda:e.query(b,'position fen '+b.fen(),5000,3));e.abort();del os.environ['FAKE_OVER']
  assert c.jread(d/'overbudget'/'ABORT-HOLD.json')['group_empty']
  assert not (d/'overbudget'/'EXIT.json').exists()
  assert r.parse_info('info depth 4 seldepth 6 multipv 2 score cp -32 upperbound nodes 2999 pv e2e4')['bound']=='upper'
  assert r.parse_info('info depth 5 score cp 1 nodes 5000 pv e2e4')['completed'] is False
 print('FAKE_UCI_ONLY_PASS: multi candidates, native proof, unsupported MultiPV fail-closed, overbudget held, process-group exit, raw and PV ledger, bound/partial parser')
if __name__=='__main__':main()

def full_root():
 import json
 from test_teacherxl_checkpoint import fixture
 row,root,ls,gs=fixture()
 b=chess.Board()
 for m in root['prefix']:b.push_uci(m)
 path={}
 for m in gs[0]['moves']:
  path[b.fen()]=m['uci'];b.push_uci(m['uci'])
 assert b.outcome(claim_draw=False)
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);exe=pathlib.Path(__file__).with_name('fake_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'synthetic')
  fields=['known_union_sha','prior_inventory_sha','prior_digest_sha','source_inventory_sha','whole_gid_inventory_sha','lease_sha']
  plan=dict(status=c.STATUS,root_target=1,roots=[root],engine_sha=c.sha(exe),net_sha=c.sha(net),**{k:'a'*64 for k in fields})
  grant=d/'grant.json';c.immutable(grant,dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=r.POLICY,plan_sha=c.digest(plan),engine_sha=c.sha(exe),net_sha=c.sha(net),root_index=0,hash_mb=64,max_seconds=60,max_root_bytes=24*1024**2))
  os.environ['FAKE_LINE']=json.dumps(path)
  try:
   result=r.run_root(d,plan,root,exe=exe,net=net,grant_path=grant,grant_sha=c.sha(grant),forbidden_gids=set(),known=lambda _:False,prior=lambda _:False,seconds=60)
   assert result['game_count']==16 and c.classify(d,plan)==[(0,'COMPLETE_REPLAY_VERIFIED')]
   reject(lambda:r.run_root(d,plan,root,exe=exe,net=net,grant_path=grant,grant_sha=c.sha(grant),forbidden_gids=set(),known=lambda _:False,prior=lambda _:False,seconds=60))
   assert (d/'root-00000'/'ALL-OBSERVED-ORBIT-HOLDS.json').exists()
  finally:del os.environ['FAKE_LINE']
 print('FULL_SYNTHETIC_ROOT_PASS: 3 fixed-node label queries, 16 legally complete fake-UCI continuations, 19 process exits, full immutable replay, duplicate-root rejection')
if __name__=='__main__':full_root()
