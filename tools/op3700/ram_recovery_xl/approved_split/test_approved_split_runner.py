import os,pathlib,tempfile,json,copy
import chess
import approved_split_runner as x
import bounded_split_policy as p
import teacherxl_checkpoint_contract as c
from test_teacherxl_checkpoint import fixture,reject
def main():
 row,r,_,gs=fixture();r.update(source_gid=0xF1000000,game_gids=list(range(0xF1000001,0xF1000011)))
 b,_=c.replay_prefix(r['prefix']);path={}
 for m in gs[0]['moves']:path[b.fen()]=m['uci'];b.push_uci(m['uci'])
 assert b.outcome(claim_draw=False)
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);exe=pathlib.Path(__file__).with_name('fake_approved_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'synthetic')
  sel=dict(policy=p.POLICY,node_cap_semantics=p.CAP_SEMANTICS,decision='APPROVED',authority='OPUS',source_ref='FAKE-SYNTHETIC',source_body_sha='a'*64)
  selection=d/'selection.json';c.immutable(selection,sel);ss=c.sha(selection)
  fields=['known_union_sha','prior_inventory_sha','prior_digest_sha','source_inventory_sha','whole_gid_inventory_sha','lease_sha']
  plan=dict(status=c.STATUS,root_target=1,roots=[r],engine_sha=c.sha(exe),net_sha=c.sha(net),variation_policy=p.POLICY,variation_policy_version=1,policy_selection_sha=ss,node_cap_semantics=p.CAP_SEMANTICS,**{k:'a'*64 for k in fields})
  g=dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=p.POLICY,node_cap_semantics=p.CAP_SEMANTICS,policy_selection_sha=ss,plan_sha=c.digest(plan),engine_sha=c.sha(exe),net_sha=c.sha(net),root_index=0,hash_mb=64,max_seconds=60,max_root_bytes=24*1024**2)
  grant=d/'grant.json';c.immutable(grant,g)
  kwargs=dict(exe=exe,net=net,grant_path=grant,grant_sha=c.sha(grant),forbidden_gids=set(),known=lambda _:False,prior=lambda _:False,seconds=60,selection_path=selection,selection_sha=ss)
  os.environ['FAKE_LINE']=json.dumps(path)
  try:
   rec=x.run_root(d,plan,r,**kwargs)
   assert rec['game_count']==16 and x.verify_root(d,plan,0,sel,ss,g)==rec
   reject(lambda:x.run_root(d,plan,r,**kwargs))
   lane=d/'root-00000'/'lane-00';ns=lane/'PID-NAMESPACE.json';orig=ns.read_bytes();bad=c.jread(ns);bad['namespace']='pid:[0]';ns.write_bytes(c.canon(bad));reject(lambda:x.verify_root(d,plan,0,sel,ss,g));ns.write_bytes(orig)
   raw=lane/'uci.jsonl';lines=[json.loads(i) for i in raw.read_bytes().splitlines()]
   for l in lines:
    if l['direction']=='out' and l['line'].startswith('info string ram72'):
     l['line']=l['line'].replace('nodes 1665','nodes 1666');break
   raw.write_bytes(b''.join(c.canon(l) for l in lines));ex=c.jread(lane/'EXIT.json');ex['uci_sha']=c.sha(raw);(lane/'EXIT.json').write_bytes(c.canon(ex))
   reject(lambda:x.verify_root(d,plan,0,sel,ss,g))
  finally:del os.environ['FAKE_LINE']
 print('APPROVED_SPLIT_FULL_INTEGRATION_FAKE_PASS: 3 cold labels,16 natural legal continuations,19 process exits, full raw query and PV hold replay, duplicate-root, PID namespace and rehashed native tamper rejected')
if __name__=='__main__':main()
