"""Synthetic only; in-memory SQLite, no engines, no production files or locks."""
import sqlite3
import mid_v5_common as m
from controller_mid_v5 import dbinit
def run():
 rows=[dict(gid=i,feature_orbit=i.to_bytes(25,'little').hex())for i in range(13)]
 u={10000:set(),20000:set()};a=m.reserve(rows,u,'a'*64,[0,1,6],100000,10000000,(4,3))
 p={'assignments':a};m.assignment_check(p,rows);assert [x['budget']for x in a]==[10000,10000,20000] and not({z['gid']for z in a[0]['sources']}&{z['gid']for z in a[1]['sources']})
 assert a==m.reserve(rows,u,'a'*64,[0,1,6],100000,10000000,(4,3))
 s=a[0];starts=[];finish=[]
 for i in range(2):
  z=m.source(s,i,rows);x=dict(index=i,gid=s['game_id_base']+i,seed=s['seed_base']+i,source=m.identity(z),source_index=s['sources'][i]['index'],budget=10000,plan_sha='p');starts.append(x);finish.append(dict(x,nodes=0,reason=('HELD_AMBIGUOUS'if i==0 else'UNRESOLVED_REJECT')))
 u[10000].update(m.journals(s,starts,finish,'p',rows));assert len(u[10000])==2
 for badstart,badfinish in [(starts[::-1],finish),(starts,finish[:1]),(starts,[dict(finish[0],source=[99,'x']),finish[1]])]:
  try:m.journals(s,badstart,badfinish,'p',rows)
  except Exception:pass
  else:raise AssertionError('forgery accepted')
 bad={'assignments':[a[0],dict(a[1],sources=a[0]['sources'])]}
 try:m.assignment_check(bad,rows)
 except Exception:pass
 else:raise AssertionError('duplicate reservation accepted')
 # The verified but unstarted tail returns; begun holds/unresolved don't.
 r=m.reserve(rows,u,'a'*64,[0,1,6],200000,20000000,(4,3))
 assert all(tuple([z['gid'],z['orbit']])not in u[10000]for x in r if x['budget']==10000 for z in x['sources'])
 u[10000]={tuple(m.identity(x))for x in rows}
 r=m.reserve(rows,u,'a'*64,[0,1,6],200000,20000000,(4,3));assert len(r)==3 and all(x['budget']==20000 for x in r) and len({z['gid']for x in r for z in x['sources']})==9
 u[20000]={tuple(m.identity(x))for x in rows};assert not m.reserve(rows,u,'a'*64,[0,1,6],300000,30000000,(4,3))
 assert m.crash_state(False,True,False,True).startswith('UNCOMMITTED')
 assert m.crash_state(True,True,False,True).startswith('COMMITTED_STAGE')
 assert m.crash_state(True,False,True,True).startswith('COMMITTED_PUBLISHED')
 assert m.crash_state(True,True,True,True).startswith('AMBIGUOUS')
 assert m.crash_state(False,False,False,False).startswith('FAILED_RAW')
 # Per-lane intent+receipt inventory in pure fake filesystem (no real process or IO).
 class F:
  def __init__(self,n=''):self.name=n
  def __truediv__(self,n):return F(n)
  def glob(self,pattern):
   import fnmatch
   return [F(n)for n in fake if fnmatch.fnmatch(n,pattern)]
 fake={'source-plan.json':p};ps='SHA-source-plan.json';spawn=[];ended=[]
 for ass in p['assignments']:
  lane=ass['lane'];ip=f'spawn-intent-{lane}.json';rp=f'spawn-receipt-{lane}.json';ident={'pid':100+lane,'pgid':100+lane,'start_ticks':200+lane};cmd=['mock',str(lane)]
  fake[ip]={'lane':lane,'plan_sha':ps,'cmd':cmd,'start_new_session':True}
  fake[rp]={'lane':lane,'plan_sha':ps,'intent_sha':'SHA-'+ip,'identity':ident}
  spawn.append(dict(lane=lane,identity=ident,cmd=cmd,intent_sha='SHA-'+ip,spawn_receipt_sha='SHA-'+rp));ended.append(dict(lane=lane,identity=ident,exit=0,group_survivors=[]))
 oldsha,oldload=m.sha,m.load;m.sha=lambda f:'SHA-'+f.name;m.load=lambda f:fake[f.name]
 try:
  sx={'workers':spawn};ex={'results':ended,'all_worker_groups_empty':True,'launch_failed':False};assert len(m.spawn_inventory(p,F(),sx,ex))==3
  bad=[dict(x)for x in spawn];bad[0]['identity']=dict(bad[0]['identity'],start_ticks=999)
  for sx2,ex2 in [({'workers':bad},ex),(sx,dict(ex,results=ended[:-1])),(sx,dict(ex,launch_failed=True))]:
   try:m.spawn_inventory(p,F(),sx2,ex2)
   except Exception:pass
   else:raise AssertionError('forged/partial spawn inventory accepted')
  missing=fake.pop('spawn-receipt-0.json')
  try:m.spawn_inventory(p,F(),sx,ex)
  except Exception:pass
  else:raise AssertionError('Popen receipt gap accepted')
  fake['spawn-receipt-0.json']=missing
 finally:m.sha,m.load=oldsha,oldload
 # Same real schema/transaction pattern as controller: marker, consumption, seen/games rollback together.
 db=sqlite3.connect(':memory:');db.execute('CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID');db.execute('CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)');dbinit(db)
 def txn(fail=False):
  with db:
   db.execute('INSERT INTO seen VALUES (?)',(b'x',));db.execute('INSERT INTO games VALUES (?,?)',(1,'s'));db.execute('INSERT INTO mid_v5_consumed VALUES (?,?,?,?)',(10000,1,'o','p'));db.execute('INSERT INTO mid_v5_commits VALUES (?,?,?,?)',(1,'p','r','s'))
   if fail:raise RuntimeError('injected precommit process failure')
 try:txn(True)
 except RuntimeError:pass
 else:raise AssertionError('fault not injected')
 for table in ('seen','games','mid_v5_consumed','mid_v5_commits'):assert db.execute('SELECT count(*) FROM '+table).fetchone()==(0,)
 txn()
 for table in ('seen','games','mid_v5_consumed','mid_v5_commits'):assert db.execute('SELECT count(*) FROM '+table).fetchone()==(1,)
 try:
  with db:db.execute('INSERT INTO mid_v5_consumed VALUES (?,?,?,?)',(10000,2,'o','p2'))
 except sqlite3.IntegrityError:pass
 else:raise AssertionError('same-budget source orbit repeated')
 assert db.execute('SELECT count(*) FROM mid_v5_consumed').fetchone()==(1,)
 with db:db.execute('INSERT INTO mid_v5_consumed VALUES (?,?,?,?)',(20000,1,'o','p3'))
 assert db.execute('SELECT count(*) FROM mid_v5_consumed').fetchone()==(2,)
 db.close()
 print('PASS deterministic/disjoint allocation; verified suffix; held/unresolved; 20k reallocation; no wrap; duplicate/order/forged/partial journals; crash classification; SQLite precommit rollback and commit-marker atomicity; source uniqueness; durable spawn intent/receipt identity and Popen gap rejection')
if __name__=='__main__':run()
