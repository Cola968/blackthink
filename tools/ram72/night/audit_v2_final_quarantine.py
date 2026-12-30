"""V2 final independent known-scope quarantine filter + sealed audit-only 500+500.
No engine execution, training or original writes. Two CPU workers maximum.
All original row bytes preserved; provenance map refers to original file/index/ply.
"""
import argparse,collections,concurrent.futures as cf,hashlib,json,os,pathlib,random,struct,sys,time
import chess,numpy as np
from verify_night_selfplay import orbit, packed, sha, phase, REC, require, game_rows
from claim_core import new_state,advance,claim_flags
from verify_claimsafe import verify as full_python_claim_verify
from produce_night_selfplay import prefix_moves
from gate_v2 import gate_load
ACTIVE='3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f'
SWITCH='d6260633e2a7a8fd51348162940bd78b61401e0572f2547b095e14d1531dcb0f'
POLICY='NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1'
FIRST,LAST=181,205
EXPECT=924420
SEAL=500
RANK='RAM72_V2_SEALED_AUDIT_20261230'
# source index in manifest, zero-based original row, gid, absolute ply
PROV=struct.Struct('<HIIH')
def req(x,m):
 if not x:raise RuntimeError(m)
def get(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def dig(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def member(arr,vs):
 vs=np.asarray(vs,dtype='<u8');i=np.searchsorted(arr,vs)
 return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==vs)
def dump(p,d):
 with p.open('x')as f:json.dump(d,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
def write_jsonl(f,d):f.write(json.dumps(d,sort_keys=True,separators=(',',':'))+'\n')
def history_hash(root,hist):return hx((root+'\n'+' '.join(hist)).encode())
def independent_packed(b):
 occ=b.occupied;n=bytearray(16)
 for i,sq in enumerate(chess.scan_forward(occ)):
  p=b.piece_at(sq);v=p.piece_type-1+(0 if p.color else 6);n[i//2]|=v<<(4*(i%2))
 return struct.pack('<Q16sB',occ,n,int(not b.turn))
def independent_orbit(b):
 pos=[(sq,int(t)-1+(0 if c else 6))for c in (True,False)for t in range(1,7)for sq in chess.scan_forward(b.pieces_mask(t,c))]
 ks=[]
 for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
  occ=0;n=bytearray(16)
  for i,(sq,v)in enumerate(sorted((s^flip,(t+6)%12 if swap else t)for s,t in pos)):
   occ|=1<<sq;n[i//2]|=v<<(4*(i%2))
  ks.append(struct.pack('<Q16sB',occ,n,int((not b.turn)^swap)))
 return min(ks)
def independent_phase(b):
 npm=sum(v*(len(b.pieces(t,True))+len(b.pieces(t,False)))for t,v in ((2,3),(3,3),(4,5),(5,9)))
 if npm<=12:return 'end'
 if 13<=npm<=32 and b.fullmove_number>=12:return 'mid'
 if b.fullmove_number>=17:return 'mid'
 return 'opening'
def verify_game(g,attempt,budget):
 gid=attempt['gid'];seed=attempt['seed']
 req(g['schema']=='RAM72_CLAIMSAFE_LEDGER_V2'and g['scope']=='QUARANTINE_ONLY'and g['policy']==POLICY and g['fixture']is False,'game source/policy')
 req(g['game_id']==gid and g['seed']==seed and g['budget']==budget and g['native_nodes']==attempt['nodes']and g['eligibility']==attempt['reason'],'attempt/game binding')
 req(g['initial_fen']==chess.STARTING_FEN and g['prefix']==prefix_moves(seed)and 8<=len(g['prefix'])<=20 and len(g['search'])<=400,'prefix provenance')
 b,rep,dup=new_state(chess.Board());hist=[];events={e['ply']:e for e in g['claims']};req(len(events)==len(g['claims']),'claim duplicates')
 rng=random.Random(seed^0x9E3779B97F4A7C15);counts=collections.Counter();selected=[];old_blocked=[];nodes=0;parity=0
 split='val'if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],'big')%100==7 else'train'
 v={'1-0':2,'1/2-1/2':1,'0-1':0}.get(g['result'])
 for ply,x in enumerate(g['prefix']+g['search']):
  prefix=ply<len(g['prefix']);u=x if prefix else x['uci'];m=b.parse_uci(u)
  req(m in b.legal_moves and not b.is_insufficient_material()and b.halfmove_clock<150 and rep[b._transposition_key()]<5,'illegal/after mandatory terminal')
  flags=claim_flags(b,rep,dup,has_actual_legal_next=True);e=events.pop(ply,None);req(bool(flags)==bool(e),'claim presence')
  if flags:
   req(e['ply']==ply and e['side']==('W'if b.turn else'B')and e['fen']==b.fen()and e['history_sha']==history_hash(g['initial_fen'],hist)and e['stage']==('PREFIX'if prefix else'SEARCH')and e['decision']=='DEFER_TO_NATURAL'and e['witnesses']==flags,'claim witness/position history')
   # Independent python-chess claim existence on every recorded witness.
   req(bool(set(flags)&{'THREEFOLD_CURRENT','THREEFOLD_PROSPECTIVE'})==b.can_claim_threefold_repetition()and bool(set(flags)&{'FIFTY_CURRENT','FIFTY_PROSPECTIVE'})==b.can_claim_fifty_moves(),'claim library mismatch')
   if prefix:req(all(e[k]is None for k in ('completed_score','completed_depth','aligned','nodes')),'prefix label')
   else:req(e['completed_depth']==x['completed_depth']and e['aligned']==x['aligned']and e['nodes']==x['nodes']and ((x['cp']is None and abs(e['completed_score'])>=31999)or e['completed_score']==x['cp']),'claim score provenance')
  if not prefix:
   n=x['nodes'];cp=x['cp'];dep=x['completed_depth'];aligned=x['aligned']
   req(type(n)is int and 0<n<=budget+max(64,budget//100)and type(dep)is int and dep>=0 and type(aligned)is bool and (cp is None or(type(cp)is int and abs(cp)<31999)),'search record schema')
   nodes+=n;counts['misaligned']+=not aligned
   ph=independent_phase(b);quiet=not b.is_check()and not b.is_capture(m)and m.promotion is None and b.halfmove_clock<80
   expected=(quiet and aligned and dep>0 and cp is not None and abs(cp)<4000 and n>=budget and ph in ('mid','end') and (ph=='end'or rng.random()<.55)and(abs(cp)<=1000 or rng.random()<.3))
   req(type(x['sel'])is bool and type(x['protected_rejected'])is bool and not(x['sel']and x['protected_rejected']) and bool(expected)==(x['sel']or x['protected_rejected']),'selection RNG/provenance')
   if expected:
    k=independent_orbit(b);d=dig(k)
    if (gid+ply)%97==0:
     req(k==orbit(b)and ph==phase(b)and independent_packed(b)==packed(b),'independent encoder parity');parity+=1
    if x['protected_rejected']:old_blocked.append(d);counts['protected_rejected']+=1
    else:
     counts['raw_candidates']+=1
     rec=None
     if v is not None:
      pk=independent_packed(b);stm=pk[24];record=pk[:24]+struct.pack('<hBBI',cp,v if stm==0 else 2-v,stm,gid)
      req(len(record)==REC.size,'record width');rec=record
     selected.append((k,d,ply,f'QUARANTINE-{split}-n{budget}-{ph}.btd',rec))
  rep,dup=advance(b,m,rep,dup);hist.append(u)
 req(not events and g['final_fen']==b.fen()and g['final_history_sha']==history_hash(g['initial_fen'],hist)and nodes==g['native_nodes']and counts['raw_candidates']==g['raw_candidate_count'],'final receipt')
 o=b.outcome(claim_draw=False)
 if o is None:
  req(g['result']is None and g['termination']in ('DEADLINE','PLY_CAP'),'unresolved result');status='UNRESOLVED_REJECT'
 else:
  req(g['result']==o.result()and g['termination']==o.termination.name,'natural result')
  winner=None if o.winner is None else('W'if o.winner else'B')
  status='HELD_AMBIGUOUS'if winner and any(e['side']!=winner for e in g['claims'])else'NATURAL_ELIGIBLE'
 req(status==g['eligibility']and g['admitted_candidate_count']==(len(selected)if status=='NATURAL_ELIGIBLE'else 0),'eligibility leakage')
 counts[status]+=1;counts['admitted_candidates']+=g['admitted_candidate_count']
 return selected,old_blocked,counts,len(hist),parity
def audit_wave(task):
 root,w,vsha,cfg,old_path,union_path=task
 p=root/'runs'/f'wave-{w:03d}';vf=p/'verified/verified.json';req(sha(vf)==vsha,'wave controller pin');v=get(vf)
 req(v['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2'and v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'and v['gate_sha256']==ACTIVE and v['sources']==cfg['sources'],'wave scope')
 old=np.memmap(old_path,dtype='<u8',mode='r');union=np.memmap(union_path,dtype='<u8',mode='r')
 rows_by_gid=collections.defaultdict(dict);files={};allret=0;retained_keys=set()
 for name,spec in sorted(v['files'].items()):
  f=p/'verified'/name;req(sha(f)==spec['sha256']and f.stat().st_size==spec['rows']*REC.size,'BTD file pin')
  data=f.read_bytes();files[name]={'sha256':spec['sha256'],'rows':spec['rows'],'keys':[None]*spec['rows'],'plies':[None]*spec['rows'],'gids':[None]*spec['rows']}
  for i in range(spec['rows']):
   record=data[i*REC.size:(i+1)*REC.size];gid=REC.unpack(record)[-1];k=(name,record)
   req(k not in rows_by_gid[gid],'duplicate exact row');rows_by_gid[gid][k]=i;allret+=1
 req(allret==sum(v['counts'].values())and all(v['counts'][n]==f['rows']for n,f in files.items()),'file counts')
 seen_local=set();old_sel=[];old_blk=[];stats=collections.Counter();raw_inventory=[];gameinfo={};totalplies=parity=0;seeds=set();gids=set()
 for wi,x in enumerate(sorted(v['workers'],key=lambda x:x['path'])):
  worker=x['path'];req(worker==f'worker-{wi}','worker order');s=p/worker;rp=s/'receipt.json';req(sha(rp)==x['receipt_sha256'],'worker receipt');r=get(rp);budget=10000 if wi<3 else 20000
  req(r['schema']=='RAM72_CLAIMSAFE_WORKER_V2'and r['scope']=='QUARANTINE_ONLY'and r['status']=='PRODUCED_CLAIMSAFE_V2'and r['gate_sha256']==ACTIVE and r['sources']==cfg['sources']and r['source_sha256']==cfg['sources']['produce_v2.py']and r['budget']==x['budget']==budget,'worker binding')
  req(r['game_id_base']==3500000000+w*100000+wi*10000 and r['seed_base']==202612300000000000+w*100000+wi*10000,'worker lease range')
  al=s/'attempts.jsonl';gl=s/'all-trajectories.jsonl';req(sha(al)==r['attempts_sha256']and sha(gl)==r['ledger_sha256'],'raw worker integrity');att=[json.loads(l)for l in al.open()]
  req(len(att)==r['attempts']and sum(z['nodes']for z in att)==r['native_nodes'],'attempt counts')
  wc=collections.Counter();lookup={};accepted=0
  for i,z in enumerate(att):
   gid=z['gid'];seed=z['seed'];req(gid==r['game_id_base']+i and seed==r['seed_base']+i and gid not in gids and seed not in seeds,'attempt lease duplicate')
   gids.add(gid);seeds.add(seed)
   if z['reason']=='TERMINAL_PREFIX':req(prefix_moves(seed)is None and z['nodes']==0,'prefix reject');wc['TERMINAL_PREFIX']+=1;req(gid not in rows_by_gid,'prefix retained')
   else:lookup[gid]=z
  raw_inventory.append(dict(wave=w,worker=worker,receipt_sha256=x['receipt_sha256'],attempts_sha256=r['attempts_sha256'],ledger_sha256=r['ledger_sha256'],attempts=len(att),budget=budget))
  previous_gid=-1
  with gl.open('rb') as f:
   for lineidx,raw in enumerate(f):
    g=json.loads(raw);gid=g['game_id'];req(gid>previous_gid and gid in lookup,'ledger sequence');previous_gid=gid;attempt=lookup.pop(gid)
    cand,blocked,c,plies,pp=verify_game(g,attempt,budget);wc.update(c);totalplies+=plies;parity+=pp
    old_sel.extend(z[1]for z in cand);old_blk.extend(blocked)
    actual=rows_by_gid.pop(gid,{})
    if g['eligibility']!='NATURAL_ELIGIBLE':req(not actual,'held/unresolved retained');continue
    for key,d,ply,name,record in cand:
     match=actual.pop((name,record),None);first=key not in seen_local;seen_local.add(key)
     if match is None:continue
     req(first and key not in retained_keys,'duplicate canonical candidate retained');retained_keys.add(key);accepted+=1
     f=files[name];req(f['keys'][match]is None,'row assigned twice');f['keys'][match]=key;f['plies'][match]=ply;f['gids'][match]=gid
    req(not actual,'BTD row not reproduced from selected source ply')
    gameinfo[gid]=dict(wave=w,worker=worker,line_index=lineidx,line_sha256=hx(raw),ledger_sha256=r['ledger_sha256'],worker_receipt_sha256=x['receipt_sha256'],seed=g['seed'],budget=budget)
  req(not lookup and dict(+wc)=={k:n for k,n in r['counts'].items()if n}and accepted==x['accepted'],'worker full accounting')
  stats.update(wc)
 req(not rows_by_gid and allret==len(retained_keys) and dict(+stats)=={k:n for k,n in v['policy_counts'].items()if n and k!='dedup'},'wave full accounting')
 req(allret+v['dedup']==stats['admitted_candidates'],'wave dedup/retained accounting')
 req(not member(old,old_sel).any()and member(old,old_blk).all(),'old protected gate selection mismatch')
 postgames=collections.Counter();hits=0
 for name,f in files.items():
  req(all(k is not None for k in f['keys'])and all(i is not None for i in f['plies']),'missing row origin')
  mask=member(union,[dig(k)for k in f['keys']]);f['known_mask']=mask.tobytes();hits+=int(mask.sum())
  for gid,blocked in zip(f['gids'],mask):
   if not blocked:postgames[gid]+=1
  f['keys']=b''.join(f['keys']);f['plies']=np.array(f['plies'],dtype='<u2').tobytes();f['gids']=np.array(f['gids'],dtype='<u4').tobytes()
 sample_candidates=[]
 for gid,count in postgames.items():
  info=gameinfo[gid];info['known_scope_rows']=count;info['gid']=gid
  info['rank']=hx(f'{RANK}|{info["budget"]}|{info["seed"]}|{gid}|{info["ledger_sha256"]}'.encode());sample_candidates.append(info)
 print('wave',w,'retained',allret,'known_hits',hits,'legal_plies',totalplies,'games',stats['NATURAL_ELIGIBLE'],flush=True)
 return dict(wave=w,files=files,candidates=seen_local,retained=retained_keys,stats=dict(stats),raw_inventory=raw_inventory,legal_plies=totalplies,parity=parity,hits=hits,sample_candidates=sample_candidates,verified_sha=vsha)
def inventory(root):
 switch=root.parent/'claimsafe-v1-to-v2-switch-20261230.json';req(sha(switch)==SWITCH,'switch SHA');sw=get(switch);req(sw['first_v2_wave']==FIRST and sw['active_gate_sha256']==ACTIVE,'switch gate')
 state=root/'night-status.json';st=get(state);req(st['status']=='DEADLINE_COMPLETE'and st['controller']=='CLAIMSAFE_V2'and st['gate_sha256']==ACTIVE and st['next_wave']==LAST+1,'terminal scope')
 log=root/'night-controller-v2.log';entries={}
 for l in log.open():
  try:j=json.loads(l)
  except json.JSONDecodeError:continue
  if j.get('status')=='WAVE_COMPLETE':
   w=j['last_wave'];req(w not in entries and j['controller']=='CLAIMSAFE_V2'and j['gate_sha256']==ACTIVE and j['workers']==6,'controller wave ledger');entries[w]=j
 req(set(entries)==set(range(FIRST,LAST+1))and entries[LAST]['totals']==st['totals'],'controller wave inventory')
 total=sum(sum(z['last_budget_counts'].values())for z in entries.values());req(total==EXPECT and sum(st['totals'].values())-sum(sw['totals'].values())==EXPECT,'terminal total')
 return root/sw['active_gate'],entries,dict(status_sha=sha(state),log_sha=sha(log),switch_sha=SWITCH,active_gate_sha=ACTIVE)
def sample_select(results,root,union):
 candidates=[x for r in results for x in r['sample_candidates']]
 chosen=[]
 for b in (10000,20000):
  xs=sorted((x for x in candidates if x['budget']==b),key=lambda x:(x['rank'],x['gid']))
  req(len(xs)>=SEAL,'insufficient natural eligible sample');chosen.extend(xs[:SEAL])
 byworker=collections.defaultdict(dict)
 for x in chosen:byworker[(x['wave'],x['worker'])][x['line_index']]=x
 raw_lines={};pathkeys=set();verified={};expected_rows={}
 for (w,worker),indexes in sorted(byworker.items()):
  s=root/'runs'/f'wave-{w:03d}'/worker;gl=s/'all-trajectories.jsonl'
  req(sha(gl)==next(iter(indexes.values()))['ledger_sha256'],'sample source ledger')
  with gl.open('rb')as f:
   for i,raw in enumerate(f):
    if i not in indexes:continue
    x=indexes[i];g=json.loads(raw);gid=x['gid'];req(hx(raw)==x['line_sha256']and g['game_id']==gid and g['eligibility']=='NATURAL_ELIGIBLE'and g['result']in ('1-0','0-1','1/2-1/2'),'sealed raw source')
    # Independent existing verifier uses python-chess full can_claim_* on every ply.
    vv=full_python_claim_verify(g,scope='QUARANTINE_ONLY');req(vv['status']=='NATURAL_ELIGIBLE','independent sample policy')
    b=chess.Board();pathkeys.add(orbit(b))
    for u in g['prefix']+[m['uci']for m in g['search']]:b.push(b.parse_uci(u));pathkeys.add(orbit(b))
    raw_lines[gid]=raw;verified[gid]=vv
    _,_,_,split,records,_,_=game_rows(g);expected_rows[gid]={(f'QUARANTINE-{split}-n{g["budget"]}-{ph}.btd',rec)for _,_,rec,ph in records}
 req(len(raw_lines)==2*SEAL and len(verified)==len(raw_lines),'sealed sample incomplete')
 return chosen,raw_lines,pathkeys,verified,expected_rows
def main():
 a=argparse.ArgumentParser();a.add_argument('--root',type=pathlib.Path,required=True);a.add_argument('--union',type=pathlib.Path,required=True);a.add_argument('--union-sha',required=True);a.add_argument('--union-receipt',type=pathlib.Path,required=True);a.add_argument('--union-receipt-sha',required=True);a.add_argument('--required-digest',action='append',default=[]);a.add_argument('--required-keys',action='append',default=[]);a.add_argument('--out',type=pathlib.Path);a.add_argument('--test-wave',type=int);a.add_argument('--workers',type=int,default=2);a=a.parse_args()
 root=a.root.resolve();req(1<=a.workers<=2 and len(os.sched_getaffinity(0))<=2 and os.sched_getaffinity(0)<={2,3},'CPU allocation')
 req(sha(a.union)==a.union_sha and sha(a.union_receipt)==a.union_receipt_sha,'union/receipt pin')
 gate,entries,pins=inventory(root);cfg,checked=gate_load(gate,ACTIVE,'QUARANTINE_ONLY');old=checked('known_all_digests');union=np.memmap(a.union,dtype='<u8',mode='r');od=np.memmap(old,dtype='<u8',mode='r')
 req(len(union)>0 and np.all(union[1:]>union[:-1])and np.all(od[1:]>od[:-1]),'digest order')
 for chunk in range(0,len(od),250000):req(member(union,od[chunk:chunk+250000]).all(),'union misses active digest')
 dependencies=[]
 for spec in a.required_digest:
  path,pin=spec.rsplit('::',1);p=pathlib.Path(path);req(sha(p)==pin and p.stat().st_size%8==0,'required digest pin');d=np.memmap(p,dtype='<u8',mode='r');req(len(d)>0 and np.all(d[1:]>d[:-1]),'required digest sorted')
  for chunk in range(0,len(d),250000):req(member(union,d[chunk:chunk+250000]).all(),'union misses required digest')
  dependencies.append(dict(path=str(p),sha256=pin,count=len(d),type='digest'))
 for spec in a.required_keys:
  path,pin=spec.rsplit('::',1);p=pathlib.Path(path);req(sha(p)==pin,'required exact source keys pin');ks=[bytes.fromhex(l.strip())for l in p.open()];req(all(len(k)==25 for k in ks)and member(union,[dig(k)for k in ks]).all(),'union misses required exact keys');dependencies.append(dict(path=str(p),sha256=pin,count=len(ks),type='hex-orbit'))
 if a.test_wave:
  r=audit_wave((root,a.test_wave,entries[a.test_wave]['receipt_sha256'],cfg,old,a.union));print('READONLY_TEST',r['wave'],r['hits'],r['legal_plies']);return
 req(a.out is not None and not a.out.exists(),'fresh output required');req(len(a.required_digest)>=3 and len(a.required_keys)>=1,'D/E and actual SEE coverage required')
 tasks=[(root,w,entries[w]['receipt_sha256'],cfg,old,a.union)for w in range(FIRST,LAST+1)]
 allc=set();allr=set();results=[]
 with cf.ProcessPoolExecutor(max_workers=a.workers) as pool:
  for r in pool.map(audit_wave,tasks):
   req(not (r['retained']&allc)and not (r['retained']&allr),'cross-wave retained duplicate')
   allc.update(r.pop('candidates'));allr.update(r.pop('retained'));results.append(r)
 req(len(allr)==EXPECT,'retained total');del allc
 chosen,raw_lines,pathkeys,verified,expected_rows=sample_select(results,root,union);chosen_by_gid={x['gid']:x for x in chosen};sample_gids=set(chosen_by_gid)
 a.out.mkdir(exist_ok=False)
 with (a.out/'original-v2-feature-orbits.bin').open('xb')as f:
  for k in sorted(allr):f.write(k)
 del allr
 retained_final=set();retained_budget=collections.defaultdict(set);keyfile=a.out/'sealed-eval-only-full-paths.hex';keyfile.write_text(''.join(k.hex()+'\n'for k in sorted(pathkeys)))
 (a.out/'sealed-source-gids.txt').write_text(''.join(str(g)+'\n'for g in sorted(sample_gids)))
 with (a.out/'sealed-games-original.jsonl').open('xb')as f:
  for x in sorted(chosen,key=lambda z:(z['budget'],z['rank'])):f.write(raw_lines[x['gid']])
 handles={};provs={};sources=[];masks=collections.Counter();budget_masks=collections.defaultdict(collections.Counter);sample_counts=collections.Counter();sample_original=collections.Counter();allrows=0
 with (a.out/'sealed-row-provenance.jsonl').open('x')as sf,(a.out/'excluded-rows.jsonl').open('x')as ef:
  for r in results:
   w=r['wave'];p=root/'runs'/f'wave-{w:03d}'/'verified'
   for name,f in sorted(r['files'].items()):
    path=p/name;data=path.read_bytes();req(hx(data)==f['sha256']and len(data)==f['rows']*REC.size,'source changed after audit')
    fileid=len(sources);keys=f['keys'];plies=np.frombuffer(f['plies'],dtype='<u2');gids=np.frombuffer(f['gids'],dtype='<u4');known=np.frombuffer(f['known_mask'],dtype='?')
    counts=collections.Counter();budget=int(name.split('-n')[1].split('-')[0]);allrows+=f['rows']
    for i in range(f['rows']):
     key=keys[i*25:(i+1)*25];gid=int(gids[i]);record=data[i*REC.size:(i+1)*REC.size];ply=int(plies[i]);req(REC.unpack(record)[-1]==gid,'source gid mismatch')
     hit=key in pathkeys;own_sample=gid in sample_gids;mask=int(known[i])|2*own_sample|4*hit
     counts[str(mask)]+=1;budget_masks[str(budget)][str(mask)]+=1;masks[str(mask)]+=1
     if own_sample:
      req(hit and (name,record)in expected_rows[gid],'independent sealed row source/path mismatch');sample_original[gid]+=1;sample_counts[gid]+=not known[i]
      write_jsonl(sf,dict(wave=w,file=name,source_file_sha256=f['sha256'],row_index=i,source_ply=ply,gid=gid,row_hex=record.hex(),row_sha256=hx(record),feature_orbit=key.hex(),known_scope_protected=bool(known[i])))
     if mask:
      write_jsonl(ef,dict(source_id=fileid,row_index=i,gid=gid,source_ply=ply,mask=mask,row_sha256=hx(record)));continue
     req(gid not in sample_gids and key not in pathkeys,'sealed scope leak')
     if name not in handles:
      handles[name]=(a.out/name).open('xb');provs[name]=(a.out/(name+'.provenance.bin')).open('xb')
     req(key not in retained_final,'final canonical duplicate');retained_final.add(key);retained_budget[budget].add(key);handles[name].write(record);provs[name].write(PROV.pack(fileid,i,gid,ply))
    sources.append(dict(source_id=fileid,wave=w,file=name,source_sha256=f['sha256'],source_rows=f['rows'],masks=dict(counts),kept=counts['0']))
 for f in list(handles.values())+list(provs.values()):f.flush();os.fsync(f.fileno());f.close()
 req(allrows==EXPECT and sum(masks.values())==EXPECT and all(sample_counts[x['gid']]==x['known_scope_rows']for x in chosen),'sealed row counts')
 with (a.out/'sealed-source-manifest.jsonl').open('x')as f:
  for x in sorted(chosen,key=lambda z:(z['budget'],z['rank'])):write_jsonl(f,dict(x,python_chess_independent=verified[x['gid']],sealed_rows_after_known=sample_counts[x['gid']],original_retained_rows=sample_original[x['gid']]))
 req(len(retained_final)==masks['0'],'final orbit cardinality')
 with (a.out/'retained-feature-orbits.bin').open('xb')as f:
  for k in sorted(retained_final):f.write(k)
 for b in (10000,20000):
  with (a.out/f'retained-n{b}-orbits.bin').open('xb')as f:
   for k in sorted(retained_budget[b]):f.write(k)
 output={n.name:dict(sha256=sha(n),bytes=n.stat().st_size)for n in sorted(a.out.iterdir())if n.is_file()}
 report=dict(status='V2_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',source_waves=[FIRST,LAST],source_retained=EXPECT,original_pins=pins,union_sha=a.union_sha,union_receipt_sha=a.union_receipt_sha,union_digests=len(union),required_dependency_membership=dependencies,legal_plies=sum(r['legal_plies']for r in results),encoder_parity=sum(r['parity']for r in results),wave_receipts={r['wave']:r['verified_sha']for r in results},raw_inventory=[x for r in results for x in r['raw_inventory']],policy_counts=dict(sum((collections.Counter(r['stats'])for r in results),collections.Counter())),mask_legend={'1':'prior/final known digest','2':'whole sealed audit-only GID','4':'sealed full path exact orbit'},exclusive_masks=dict(masks),budget_masks={b:dict(x)for b,x in budget_masks.items()},known_scope_filtered_before_seal=EXPECT-sum(r['hits']for r in results),final_quarantine_rows=masks['0'],sealed_games=len(chosen),sealed_by_budget=dict(collections.Counter(x['budget']for x in chosen)),sealed_rows_after_known=sum(sample_counts.values()),sealed_original_retained_rows=sum(sample_original.values()),sealed_full_path_keys=len(pathkeys),rank_policy=RANK,source_files=sources,provenance_struct='<HIIH source_id,row_index,gid,absolute_ply',output=output,limitations='All V2 source rows independently reconstructed and newly known symmetric keys filtered. First occurrences checked V2; earlier V1/other corpus dedup relies source receipts and separate cross-scope audits. All sample GIDs and full source paths protected. Full historical holdout remains incomplete; no training, no label rewrite, no Champion.')
 dump(a.out/'receipt.json',report);print(json.dumps({k:v for k,v in report.items()if k not in ('raw_inventory','source_files','output','wave_receipts')},sort_keys=True),flush=True)
if __name__=='__main__':main()
