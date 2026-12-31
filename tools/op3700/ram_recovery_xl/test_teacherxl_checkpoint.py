"""Synthetic legal chess only, no engine or real production inputs."""
import tempfile,pathlib,random,copy
import chess
import teacherxl_checkpoint_contract as c

def reject(fn):
 try:fn()
 except (RuntimeError,ValueError,KeyError):return
 raise AssertionError('unexpected acceptance')

def fixture():
 rng=random.Random(632);b=chess.Board();hist=[]
 for _ in range(600):
  if b.outcome(claim_draw=False):break
  m=rng.choice(list(b.legal_moves));hist.append(m.uci());b.push(m)
 assert b.outcome(claim_draw=False)
 for i in range(len(hist)-1,32,-1):
  x,k=c.replay_prefix(hist[:i]);
  if not x.is_check() and x.outcome(claim_draw=False) is None and c.phase(x) in ('mid','end') and len(hist)-i>=2:break
 else:raise AssertionError('fixture no suitable root')
 row=dict(gid=101,prefix=hist[:i],fen=x.fen(),feature_orbit=k[-1],own_root_cp=14)
 r=c.root_check(row,lambda _:False,lambda _:False,set(),set(),set());r.update(index=0,game_gids=list(range(1000,1016)),random_seeds=list(range(5000,5016)))
 labels=[dict(budget=n,feature_orbit=r['feature_orbit'],cold=True,history=False,threads=1,bound='exact',engine_exit_verified=True,cp=15, mate=None,nodes=n) for n in c.BUDGETS]
 gs=[]
 for j in range(16):
  ms=[dict(nodes=5000,variant_random=k<2,uci=u,bestmove=u,candidates=[dict(uci=u,score=0)] if k<2 else []) for k,u in enumerate(hist[i:])]
  o=b.outcome(claim_draw=False);gs.append(dict(gid=1000+j,seed=5000+j,budget=5000,engine_exit_verified=True,prefix=r['prefix'],variation_method='SEEDED_OWN_ENGINE_FIRST_TWO_PLIES_ONLY',optional_claims='not_claimed',moves=ms,result=o.result(),termination=o.termination.name))
 return row,r,labels,gs

def main():
 row,r,ls,gs=fixture();fields=['known_union_sha','prior_inventory_sha','prior_digest_sha','source_inventory_sha','whole_gid_inventory_sha','engine_sha','net_sha','lease_sha'];p=dict(status=c.STATUS,root_target=500,roots=[r],**{k:'a'*64 for k in fields});none=lambda _:False
 reserved=c.check_plan(p,set(),none,none);assert len(reserved['reserved_gids'])==17
 reject(lambda:c.root_check(row,lambda _:True,none,set(),set(),set()));reject(lambda:c.root_check(row,none,lambda _:True,set(),set(),set()));reject(lambda:c.root_check(row,none,none,{101},set(),set()));reject(lambda:c.check_plan(p,{1000},none,none));reject(lambda:c.check_plan(dict(p,roots=[dict(r,game_gids=[0xC0000001]+r['game_gids'][1:])]),set(),none,none))
 receipt=c.validate_complete(r,ls,gs);assert receipt['game_count']==16;reject(lambda:c.validate_complete(r,ls,gs[:-1]));reject(lambda:c.validate_complete(r,[dict(ls[0],cp=601)]+ls[1:],gs));bad=copy.deepcopy(gs);bad[0]['moves'].pop();reject(lambda:c.validate_complete(r,ls,bad));bad=copy.deepcopy(gs);bad[0]['result']='garbage';reject(lambda:c.validate_complete(r,ls,bad));bad=copy.deepcopy(gs);bad[0]['moves'][0]['variant_random']=False;reject(lambda:c.validate_complete(r,ls,bad));bad=copy.deepcopy(gs);bad[0]['moves'][0]['nodes']=200;reject(lambda:c.validate_complete(r,ls,bad));bad=copy.deepcopy(gs);bad[0]['moves'][0]['bestmove']='a1a1';reject(lambda:c.validate_complete(r,ls,bad))
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);a=d/'root-00000';assert c.classify(d,p)==[(0,'NOT_STARTED')];a.mkdir();assert c.classify(d,p)==[(0,'AMBIGUOUS_HOLD_ENTIRE_RESERVATION')]
  start=dict(status=c.STATUS,plan_sha=c.digest(p),root_sha=c.digest(r));c.immutable(a/'START.json',start);reject(lambda:c.immutable(a/'START.json',start));assert c.classify(d,p)==[(0,'PARTIAL_HOLD_ENTIRE_RESERVATION')]
  c.immutable(a/'labels.json',ls)
  for i,g in enumerate(gs):c.immutable(a/f'game-{i:02d}.json',g)
  c.immutable(a/'COMPLETE.json',receipt);assert c.classify(d,p)==[(0,'COMPLETE_REPLAY_VERIFIED')]
  (a/'game-00.json').write_text('{}');assert c.classify(d,p)==[(0,'INVALID_HOLD_ENTIRE_RESERVATION')]
 assert c.storage_gate(c.HARD_RESERVE+64*1024**2+200,2,100);assert not c.storage_gate(c.HARD_RESERVE+64*1024**2+199,2,100)
 print('TEACHERXL_EVAL_ONLY_SYNTHETIC_PASS; complete legal replay, reservation, 13 adversarial rejects, atomic root checkpoint and recovery classification; engine queries=0; no real data')
if __name__=='__main__':main()
