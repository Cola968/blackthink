"""Pure deterministic nonrepeating M source scheduler. No filesystem/process/DB IO.
Controller integration and crash-consistent persistence are separate requirements.
"""
import hashlib,json
def req(x,m):
 if not x:raise ValueError(m)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def h(x):return hashlib.sha256(canon(x)).hexdigest()
def freeze(pool,receipt_sha):
 req(len(receipt_sha)==64 and all(c in '0123456789abcdef' for c in receipt_sha),'pool receipt hash')
 ids=[int(x['gid']) for x in pool];orbits=[x['feature_orbit']for x in pool]
 req(len(ids)==len(set(ids))==len(set(orbits)) and len(pool)>0,'duplicate source')
 req(all(len(bytes.fromhex(x))==25 for x in orbits),'orbit width')
 seq={}
 for budget in (10000,20000):
  ordered=sorted(zip(ids,orbits),key=lambda x:(h(['M-NOREUSE-V1',receipt_sha,budget,*x]),*x))
  if budget==10000:seq['10k-0']=ordered[::2];seq['10k-1']=ordered[1::2]
  else:seq['20k-2']=ordered
 return {'receipt_sha':receipt_sha,'lanes':{k:[list(v)for v in z]for k,z in seq.items()}}
def empty_state(schedule):
 return {'schedule_sha':h(schedule),'cursor':{k:0 for k in schedule['lanes']},'prior_plan_sha':None,'last_wave':None}
def reserve(schedule,state,wave,limits):
 req(state['schedule_sha']==h(schedule),'schedule changed')
 req(state['last_wave'] is None or wave>state['last_wave'],'nonmonotonic wave')
 req(set(limits)==set(schedule['lanes'])==set(state['cursor']),'lane mismatch')
 req(all(isinstance(x,int)and 0<=x<=10000 for x in limits.values()),'limits')
 plan={'schedule_sha':h(schedule),'prior_plan_sha':state['prior_plan_sha'],'wave':wave,'lanes':{}}
 for k,seq in schedule['lanes'].items():
  start=state['cursor'][k];req(0<=start<=len(seq),'cursor')
  end=min(len(seq),start+limits[k]);plan['lanes'][k]={'start':start,'end':end,'sources':seq[start:end]}
 # No auto retry. Reservation must be durably committed before launch.
 return plan
def settle(schedule,state,plan,receipts):
 """Each clean receipt proves exact durable START and finish ledger; abnormal lane burns reserved suffix.
 No automatic re-search of any begun source, including UNRESOLVED_REJECT.
 """
 req(plan['schedule_sha']==h(schedule)==state['schedule_sha']and plan['prior_plan_sha']==state['prior_plan_sha'],'plan chain')
 req(state['last_wave'] is None or plan['wave']>state['last_wave'],'nonmonotonic settle')
 req(set(receipts)==set(plan['lanes'])==set(schedule['lanes']),'lane receipt scope')
 next_state={'schedule_sha':h(schedule),'cursor':{},'prior_plan_sha':h(plan),'last_wave':plan['wave']}
 summary={}
 allowed={'NATURAL_ELIGIBLE','HELD_AMBIGUOUS','UNRESOLVED_REJECT','TERMINAL_PREFIX'}
 for k,p in plan['lanes'].items():
  start=p['start'];end=p['end'];seq=p['sources'];r=receipts[k];req(start==state['cursor'][k]and end==start+len(seq)and seq==schedule['lanes'][k][start:end],'exact reservation')
  req(r['plan_sha']==h(plan),'receipt plan binding')
  began=r['started'];done=r['finished'];req(began==seq[:len(began)]and len(began)<=len(seq),'nonprefix START')
  req(len(done)<=len(began)and [a['source']for a in done]==began[:len(done)]and all(a['reason']in allowed for a in done),'finish linkage')
  clean=r['clean'] is True
  if clean:req(len(done)==len(began),'clean receipt unresolved journal')
  consumed=len(began)if clean else len(seq)
  next_state['cursor'][k]=start+consumed
  summary[k]={'reserved':len(seq),'begun':len(began),'finished':len(done),'burned_uncertain':consumed-len(began),'unused_proven':len(seq)-consumed,'sources_begun':began,'remaining':len(schedule['lanes'][k])-next_state['cursor'][k]}
 return next_state,summary
def selftest():
 p=[{'gid':i,'feature_orbit':i.to_bytes(25,'little').hex()}for i in range(13)]
 s=freeze(p,'a'*64);assert s==freeze(list(reversed(p)),'a'*64)
 assert set(map(tuple,s['lanes']['10k-0'])).isdisjoint(map(tuple,s['lanes']['10k-1']))
 assert sum(len(s['lanes'][k])for k in ('10k-0','10k-1'))==len(p)==len(s['lanes']['20k-2'])
 st=empty_state(s);pl=reserve(s,st,206,{k:3 for k in s['lanes']});rec={}
 for k,x in pl['lanes'].items():
  src=x['sources'];rec[k]={'plan_sha':h(pl),'clean':k!='10k-1','started':src[:2],'finished':[{'source':src[0],'reason':'HELD_AMBIGUOUS'},{'source':src[1],'reason':'UNRESOLVED_REJECT'}]if k!='10k-1'else [{'source':src[0],'reason':'NATURAL_ELIGIBLE'}]}
 ns,su=settle(s,st,pl,rec);assert ns['cursor']=={'10k-0':2,'10k-1':3,'20k-2':2};assert su['10k-1']['burned_uncertain']==1 and su['10k-0']['unused_proven']==1
 pl2=reserve(s,ns,207,{k:10000 for k in s['lanes']})
 for k,z in pl2['lanes'].items():assert not (set(map(tuple,z['sources']))&set(map(tuple,s['lanes'][k][:ns['cursor'][k]])))
 r2={k:{'plan_sha':h(pl2),'clean':True,'started':z['sources'],'finished':[{'source':x,'reason':'NATURAL_ELIGIBLE'}for x in z['sources']]}for k,z in pl2['lanes'].items()}
 e,_=settle(s,ns,pl2,r2);p3=reserve(s,e,208,{k:3 for k in s['lanes']});assert all(not x['sources']for x in p3['lanes'].values())
 bad=dict(rec);bad['10k-0']=dict(bad['10k-0'],started=pl['lanes']['10k-0']['sources'][1:])
 try:settle(s,st,pl,bad)
 except ValueError:pass
 else:raise AssertionError('forged skip accepted')
 print('PASS pure scheduler deterministic, lane-disjointness, incomplete reservation burn, held/unresolved consumption, verified unstarted suffix reuse, exhaustion/no wrap, forged START rejected')
if __name__=='__main__':selftest()
