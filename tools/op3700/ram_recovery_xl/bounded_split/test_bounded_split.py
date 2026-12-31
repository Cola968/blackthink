import os,pathlib,tempfile,time,copy
import chess
import bounded_split_policy as p
import teacherxl_checkpoint_contract as c

def reject(f):
 try:f()
 except (RuntimeError, ValueError,KeyError):return
 raise AssertionError('unexpected acceptance')
def authority():
 # Synthetic selection ONLY, NEVER valid actual approval.
 sel=dict(policy=p.POLICY,node_cap_semantics=p.CAP_SEMANTICS,decision='APPROVED',authority='OPUS',source_ref='FAKE-SYNTHETIC',source_body_sha='a'*64)
 sha=c.digest(sel)
 plan=dict(variation_policy=p.POLICY,variation_policy_version=1,policy_selection_sha=sha,node_cap_semantics=p.CAP_SEMANTICS)
 grant=dict(status='ROOT_AUTHORIZED_EVAL_ONLY',policy=p.POLICY,policy_selection_sha=sha,plan_sha=c.digest(plan),node_cap_semantics=p.CAP_SEMANTICS)
 return dict(plan=plan,grant=grant,selection=sel,verified_selection_sha=sha)
def q(allowed,budget,score=0,*,nodes=None,kind='cp'):
 m=allowed[0];return dict(budget=budget,allowed=allowed.copy(),bound='exact',cold_reset=True,nodes=budget+1 if nodes is None else nodes,bestmove=m,completed_move=m,depth=4,native_score=score,cp=score if kind=='cp' else None,mate=p.format_native_mate(score) if kind=='mate' else None)
def qs(b,scores):
 legal=sorted(m.uci() for m in b.legal_moves);n,k=p.requested_budget(len(legal));out=[]
 for s in scores:
  out.append(q(legal,k,s,kind='mate' if abs(s)>=p.MATE_BOUND else 'cp'));legal=legal[1:]
 assert len(out)==n
 return out
def main():
 a=authority();assert p.check_selected(**a)
 for field,val in [('variation_policy','NATIVE'),('node_cap_semantics','PHYSICAL_HARD_STOP')]:
  bad=copy.deepcopy(a);bad['plan'][field]=val;reject(lambda:p.check_selected(**bad))
 bad=copy.deepcopy(a);bad['selection']['decision']='NOT_APPROVED';reject(lambda:p.check_selected(**bad))
 assert p.requested_budget(3)==(3,1665) and p.requested_budget(2)==(2,2499) and p.requested_budget(1)==(1,4999)
 b=chess.Board();rs=qs(b,[10,50,-100]);r=p.choose(b,rs,123,0)
 assert r['native_total']==4998 and set(r['eligible'])=={rs[0]['bestmove'],rs[1]['bestmove']}
 assert p.choose(b,rs,123,0)==r
 m=qs(b,[31995,31997,50]);z=p.choose(b,m,123,1);assert z['selection_mode']=='POSITIVE_MATE_DETERMINISTIC' and z['uci']==m[1]['bestmove']
 m=qs(b,[-31990,-31994,-31998]);z=p.choose(b,m,123,1);assert z['selection_mode']=='NEGATIVE_MATE_DETERMINISTIC' and z['uci']==m[0]['bestmove']
 m=qs(b,[-31990,15,-250]);z=p.choose(b,m,123,1);assert z['eligible']==[m[1]['bestmove']]
 for key,value in [('nodes',1667),('nodes',1),('bound','upper'),('completed_move','illegal'),('native_score',5),('depth',0)]:
  bad=copy.deepcopy(rs);bad[0][key]=value;reject(lambda:p.choose(b,bad,123,0))
 bad=copy.deepcopy(rs);bad[1]['allowed']=bad[0]['allowed'];reject(lambda:p.choose(b,bad,123,0))
 assert p.format_native_mate(31997)==2 and p.format_native_mate(-31996)==-2
 with tempfile.TemporaryDirectory() as t:
  d=pathlib.Path(t);exe=pathlib.Path(__file__).with_name('fake_split_uci.py').resolve();net=d/'fake.bnn';net.write_bytes(b'synthetic')
  e=p.SplitEngine(exe,net,d/'valid',64,time.monotonic()+60,1024*1024,False)
  assert not e.multipv
  out=p.split_ply(e,b,'position fen '+b.fen(),123,0,**a);assert out['native_total']==4995 and len(out['eligible'])==3
  e.close();assert c.jread(d/'valid'/'EXIT.json')['group_empty']
  for ix,var in enumerate(['FAKE_OVER','FAKE_BOUND','FAKE_OUTSIDE']):
   os.environ[var]='2' if var=='FAKE_OVER' else '1'
   e=p.SplitEngine(exe,net,d/f'bad{ix}',64,time.monotonic()+60,1024*1024,False)
   try:
    # Fake outside is allowed in first search; explicitly restrict to disallow lexical last.
    if var=='FAKE_OUTSIDE':
     allowed=sorted(m.uci() for m in b.legal_moves)[:-1]
     reject(lambda:e.query_restricted(b,'position fen '+b.fen(),1665,allowed))
    else:reject(lambda:p.split_ply(e,b,'position fen '+b.fen(),123,0,**a))
   finally:e.abort();del os.environ[var]
   assert c.jread(d/f'bad{ix}'/'ABORT-HOLD.json')['group_empty']
 print('BOUNDED_SPLIT_FAKE_ONLY_PASS: 3 equal restricted queries 4995 native nodes; cap math +1, CP/mate deterministic, explicit selection, overbudget/bound/outside move fail closed, process/raw/PV proof')
if __name__=='__main__':main()

def full_receipt():
 from test_teacherxl_checkpoint import fixture
 _,r,labels,base=fixture();a=authority();games=[]
 for i,g in enumerate(base):
  b,keys=c.replay_prefix(r['prefix']);moves=[]
  for j,m in enumerate(g['moves']):
   u=m['uci']
   if j<2:
    legal=sorted(x.uci() for x in b.legal_moves);n,k=p.requested_budget(len(legal));rs=[]
    for z in range(n):
     item=q(legal,k,100 if z==0 else -100)
     if z==0:item['bestmove']=item['completed_move']=u
     rs.append(item);legal.remove(item['bestmove'])
    rec=p.choose(b,rs,g['seed'],j);assert rec['uci']==u;moves.append(rec)
   else:moves.append(dict(policy='BESTMOVE_SINGLE_NATIVE_5K',nodes=5000,uci=u,bestmove=u))
   b.push_uci(u)
  alt=dict(g,variation_policy=p.POLICY,moves=moves);games.append(alt)
 z=p.validate_complete(r,labels,games,**a);assert z['game_count']==16 and z['variation_policy']==p.POLICY
 bad=copy.deepcopy(games);bad[0]['moves'][0]['native_total']+=1;reject(lambda:p.validate_complete(r,labels,bad,**a))
 bad=copy.deepcopy(games);bad[0]['moves'].pop();reject(lambda:p.validate_complete(r,labels,bad,**a))
 print('ALTERNATE_ROOT_RECEIPT_SYNTHETIC_PASS: all 16 legal continuations, exact split metadata replay, altered native total/incomplete rejection')
if __name__=='__main__':full_receipt()
