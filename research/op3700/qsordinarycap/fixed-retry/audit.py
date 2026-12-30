import argparse,collections,hashlib,json,math,pathlib,random,re,sys,struct,chess
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');sys.path.insert(0,str(B/'night'));from verify_night_selfplay import orbit
MF='e084aa7428daed0d6cfa0686e901f0c51af1e0560e4ee7b6e2da2eaaf7b593c2';BASE='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';CAND='1e5f78545a0b7e6e101754df4a520030e08e87b0f8b918dda44a1dd3c1995e66';NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1';RUN='d71132e61f47d698f89ef6a1cdf912858139fef7b5970736dd74d9db7fbdba66';PREFIX='6d394eef698471b1b0398ccbd40a0a52dbfe2b66f9cc8206efb74190f0b25f79'
def req(x,m):
 if not x:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with pathlib.Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def points(result,cw):return .5 if result=='1/2-1/2'else float(result==('1-0'if cw else'0-1'))
def elo(p):return 400*math.log10(p/(1-p))if 0<p<1 else None
def bootstrap(values):
 rng=random.Random(370020261243);n=len(values);req(n>0,'empty bootstrap');x=sorted(sum(rng.choices(values,k=n))/(2*n)for _ in range(10000));p=sum(values)/(2*n)
 return dict(score=p,elo=elo(p),score_ci95=[x[249],x[9749]],elo_ci95=[elo(x[249]),elo(x[9749])])
def root(s,keys):
 b=chess.Board();keys.add(orbit(b).hex())
 for u in s['history']:b.push(b.parse_uci(u));keys.add(orbit(b).hex())
 req(b.fen()==s['fen']and orbit(b).hex()==s['feature_orbit'],'root identity')
 return b
def pv_replay(b,lines,keys,tolerant=False):
 complete=[]
 for l in lines:
  if l.startswith('info depth ')and ' pv 'in l:
   z=l.split();v=z[z.index('pv')+1:];q=b.copy(stack=False)
   try:
    for u in v:q.push(q.parse_uci(u));keys.add(orbit(q).hex())
    complete.append([z[z.index('depth')+1],z[z.index('score')+1:z.index('score')+3],z[z.index('nodes')+1],v,'seldepth'in z])
   except Exception:
    if not tolerant:raise
  elif l.startswith('bestmove '):
   try:q=b.copy(stack=False);q.push(q.parse_uci(l.split()[1]));keys.add(orbit(q).hex())
   except Exception:
    if not tolerant:raise
 return complete
def raw_queries(path,keys,salvage):
 # Independent raw command/response splitter. Every received line captured; if
 # abrupt partial query, salvage every legally replayable observed PV prefix.
 queries=[];arm=None;history=None;active=None;bad=0;gid=None;cw=None;ply=None;previous=[];prior_board=None
 def close():
  nonlocal active,bad,previous,prior_board
  if active is not None:
   try:
    h=active['history']
    if prior_board is not None and h[:len(previous)]==previous:
     b=prior_board
     suffix=h[len(previous):]
    else:b=chess.Board();keys.add(orbit(b).hex());suffix=h
    for u in suffix:b.push(b.parse_uci(u));keys.add(orbit(b).hex())
    prior_board=b;previous=h
    try:active['decoded_complete']=pv_replay(b,active['lines'],keys,tolerant=False);active['raw_valid']=True
    except Exception:
     active['raw_valid']=False;bad+=1
     if not salvage:raise
     pv_replay(b,active['lines'],keys,tolerant=True)
   except Exception:
    active['raw_valid']=False;bad+=1;prior_board=None;previous=[]
    if not salvage:raise
   queries.append(active);active=None
 for raw in path.open(errors='replace'):
  l=raw.rstrip('\n')
  if l.startswith('@@ game '):close();z=l.split();gid=int(z[2]);cw=z[4]=='True';ply=None
  elif l.startswith('@@ ply '):close();z=l.split();ply=int(z[2]);arm=z[4]
  elif l.startswith('@@ engine '):close();arm=l.split()[2]
  elif l.startswith('>> position startpos moves '):close();history=l.split()[4:]
  elif l=='>> go nodes 10000':
   close();active=dict(arm=arm,index=gid,cw=cw,ply=ply,history=history,lines=[])
  elif l.startswith('>> '):close()
  elif active is not None:
   active['lines'].append(l)
   if l.startswith('bestmove '):close()
 close()
 return queries,bad
def audit(d,r,out):
 req(sha(d/'manifest.json')==MF and sha(d/'all-attempted-prefix-orbits.hex')==PREFIX,'manifest/source keys')
 m=json.loads((d/'manifest.json').read_text());starts=m['starts'];req(len(starts)==100 and m['pairs']==100,'manifest')
 out.mkdir(exist_ok=False);keys=set((d/'all-attempted-prefix-orbits.hex').read_text().splitlines());querysets={};bad=0
 # Always recover observed raw paths before strict checks, even missing receipt.
 for phase in ('parity','match'):
  for cpu in(4,5):
   p=r/f'{phase}-{cpu}.raw'
   if p.exists():
    q,n=raw_queries(p,keys,True);querysets[phase,cpu]=q;bad+=n
 for p in r.glob('*.hex'):
  keys.update(x.strip()for x in p.open()if len(x.strip())==50)
 (out/'eval-only-orbits.hex').write_text(''.join(k+'\n'for k in sorted(keys)))
 salvage=dict(scope='EVAL_ONLY',keys=len(keys),keys_sha=sha(out/'eval-only-orbits.hex'),raw_parse_issues=bad,notes='Protect all raw legal prefixes and observed PVs; unobserved interruption may contain gap, not training clearance.')
 (out/'salvage.json').write_text(json.dumps(salvage,indent=2)+'\n')
 setup=json.loads((r/'setup.json').read_text());receipt=json.loads((r/'receipt.json').read_text())
 req(setup['manifest_sha']==MF and setup['base_sha']==BASE and setup['candidate_sha']==CAND and setup['net_sha']==NET and setup['runner_sha']==RUN and setup['nodes']==10000 and setup['pairs']==100 and setup['max_plies']==400 and setup['cpus']==[4,5] and setup['conditional_native_max']==10001 and setup['depth1_cap']==10000,'setup pin')
 req(receipt['setup_sha']==sha(r/'setup.json'),'setup receipt')
 req(receipt['files']=={p.name:sha(p)for p in r.iterdir()if p.is_file()and p.name!='receipt.json'},'raw ledger inventory/hash')
 req(bad==0,'raw PV issues')
 seen={};total=0;parity=0;faults=collections.Counter();wdl=collections.Counter();penta=collections.Counter();played_overlap=0
 raw_nodes=[]
 for qs in querysets.values():
  for q in qs:
   for line in q['lines']:
    if line.startswith('info string ram72 nodes '):raw_nodes.append(int(line.split()[4]))
 raw_overruns=[n for n in raw_nodes if n>10001 or n<=0]
 if raw_overruns:faults['RAW_NATIVE_NODE_OVERRUN']+=len(raw_overruns)
 opfile=B/'night/opus-tierDE-20261230/diagnosis-roots.u64';req(sha(opfile)=='e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab','Opus root digest pin')
 opus={x[0]for x in struct.iter_unpack('<Q',opfile.read_bytes())}
 def verify_query(b,h,x,q,arm):
  req(q['arm']==arm and q['history']==h and q['lines']==x['lines'],'raw query/ledger mismatch')
  lines=q['lines'];req(lines and lines[-1].startswith('bestmove '),'raw complete bestmove')
  req(q['raw_valid'],'raw PV legal replay');v=q['decoded_complete'];req(v==x['complete'],'PV ledger')
  tele=[l for l in lines if l.startswith('info string ram72 nodes ')];req(len(tele)==1,'native telemetry')
  f=dict(zip(tele[0].split()[3::2],tele[0].split()[4::2]));n=int(f['nodes'])
  d1=[int(z[2])for z in v if z[0]=='1' and z[4]]
  req(f==x['fields']and n==x['nodes']and len(d1)==1 and 0<d1[0]<=10000 and d1[0]<=n<=10001 and (d1[0]<10000 or n==10000)and f['hidden']=='768' and f['played']==x['uci']==lines[-1].split()[1]and x['bestmove']==lines[-1],'conditional native node/move receipt')
  req(b.parse_uci(x['uci'])in b.legal_moves,'legal move');return n
 for cpu in(4,5):
  local=0;slot=cpu-4;rows=[json.loads(l)for l in(r/f'parity-{cpu}.jsonl').open()];queries=iter(querysets['parity',cpu]);expected=list(range(slot,8,2))
  req(len(rows)==5,'parity rows')
  for i,e in zip(expected,rows[:-1]):
   req(e['event']=='parity'and e['index']==i and e['id']==starts[i]['id'],'parity identity');b=root(starts[i],keys)
   order=('original','off')if i//2%2==0 else('off','original')
   for arm in order:local+=verify_query(b,starts[i]['history'],e['arms'][arm],next(queries),arm)
   req(all(e['arms']['original'][k]==e['arms']['off'][k]for k in ('fields','complete','bestmove','uci')),'fresh OFF parity');parity+=1
  req(next(queries,None)is None and rows[-1]['actual_nodes']==local,'parity terminal')
  if not(r/f'match-{cpu}.jsonl').exists():faults['MISSING_LANE']+=1;total+=local;continue
  queries=iter(querysets['match',cpu]);schedule=[(i,cw)for i in range(slot,100,2)for cw in ((True,False)if(i//2+slot)%2==0 else(False,True))];schedule_pos=0;active=None;worker_end=False
  for l in(r/f'match-{cpu}.jsonl').open():
   e=json.loads(l);kind=e['event']
   if kind=='worker_terminal':
    req(active is None and not worker_end and e['actual_nodes']==local and e['prior_nodes']==rows[-1]['actual_nodes'],'worker node receipt');worker_end=True;continue
   req(not worker_end,'event after worker end')
   i=e['index'];cw=e['candidate_white'];k=(i,cw);req(i%2==slot and type(cw)is bool and e['cpu']==cpu and e['id']==starts[i]['id'],'game identity')
   if kind=='game_start':
    req(active is None and schedule_pos<len(schedule)and schedule[schedule_pos]==k and k not in seen and e['history']==starts[i]['history'],'game order')
    schedule_pos+=1;b=root(starts[i],keys);h=list(e['history']);ply=0;active=k;seen[k]={'result':None,'reason':'UNCLOSED','plies':0};continue
   req(active==k and b.outcome(claim_draw=False)is None if kind=='move'else active==k,'game state')
   if kind=='move':
    req(e['ply']==ply and e['arm']==('on'if b.turn==cw else'original'),'move order')
    q=next(queries);req(q['index']==i and q['cw']==cw and q['ply']==ply,'raw game/ply')
    local+=verify_query(b,h,e,q,e['arm']);b.push_uci(e['uci']);h.append(e['uci']);keys.add(orbit(b).hex());ply+=1;seen[k]['plies']=ply
    played_overlap+=int(int.from_bytes(hashlib.sha256(orbit(b)).digest()[:8],'little')in opus)
   else:
    req(kind=='game_end','unexpected game event');o=b.outcome(claim_draw=False);res=e['result'];reason=e['reason']
    if res is None:
     req(reason in ('PLY_CAP','LEASE_CAP','NODE_CAP','INFRA_OR_PROTOCOL'),'incomplete reason');faults[reason]+=1
     if reason=='PLY_CAP':req(ply==400 and o is None,'ply cap proof')
    else:req(o is not None and o.result()==res and o.termination.name==reason,'natural terminal proof')
    req(e['candidate_score']==(None if res is None else points(res,cw)),'score')
    seen[k].update(result=res,reason=reason);active=None
  if active is not None:faults['UNCLOSED_GAME']+=1
  if not worker_end:faults['UNCLOSED_WORKER']+=1
  leftover=list(queries)
  if leftover:faults['UNCONSUMED_RAW_SEARCH']+=len(leftover)
  req(local<=400000000,'worker node cap');total+=local
 req(total<=sum(raw_nodes)<=800000000 and parity==8,'total observed native node/parity cap')
 vals=[];missing=[]
 for i,s in enumerate(starts):
  pair=[seen.get((i,cw),{})for cw in(True,False)]
  if any(x.get('result')is None for x in pair):missing.append(s['id']);continue
  pts=[points(x['result'],cw)for x,cw in zip(pair,(True,False))];vals.append(sum(pts));penta[str(sum(pts))]+=1
  for x in pts:wdl[{0:'loss',.5:'draw',1:'win'}[x]]+=1
 clean=(len(vals)==100 and not faults and receipt['worker_exitcodes']==[0,0]and receipt['reason']is None)
 primary=bootstrap(vals)if clean else None
 report=dict(scope='EVAL_ONLY',primary_valid=clean,status='COMPLETE_CLEAN'if clean else'INCOMPLETE_OR_UNCLEAN',ledger_native_nodes=total,raw_observed_native_nodes=sum(raw_nodes),raw_unledgered_native_nodes=sum(raw_nodes)-total,raw_max_nodes=max(raw_nodes)if raw_nodes else None,raw_overruns=raw_overruns,conditional_plus_one_nodes=sum(n==10001 for n in raw_nodes),parity=parity,attempted_games=len(seen),completed_games=sum(x['result']is not None for x in seen.values()),complete_pairs=len(vals),incomplete_pairs=missing,faults=dict(faults),wdl=dict(wdl),penta=dict(penta),actual_plies=sum(x['plies']for x in seen.values()),played_child_opus_root_hits=played_overlap,primary=primary,screen_pass=bool(primary and primary['elo']is not None and primary['elo_ci95'][0]is not None and primary['elo']>=10 and primary['elo_ci95'][0]>=-10),positive_evidence=bool(primary and primary['elo_ci95'][0]is not None and primary['elo_ci95'][0]>0),keys_sha=sha(out/'eval-only-orbits.hex'),eval_keys=len(keys),notes='Fixed-node internal Elo-equivalent only; no timed strength or promotion. Child Opus overlap measured not outcome-filtered.')
 # Strict replay keys may add paths not available during initial salvage. Save union.
 (out/'eval-only-orbits.hex').write_text(''.join(k+'\n'for k in sorted(keys)));report['keys_sha']=sha(out/'eval-only-orbits.hex');report['eval_keys']=len(keys)
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('dir','run','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 a=p.parse_args()
 try:audit(a.dir,a.run,a.out)
 except Exception as x:
  if a.out.exists():(a.out/'strict-failure.json').write_text(json.dumps(dict(primary_valid=False,error=repr(x),notes='Salvage exists; no Elo/training clearance'),indent=2)+'\n')
  raise

