"""Independent V2 final output conservation and sealed audit verification, read-only by default."""
import argparse,collections,hashlib,json,os,pathlib,struct
import chess,numpy as np
from verify_night_selfplay import orbit,sha,REC,phase
from verify_claimsafe import verify as full_python_claim_verify
P=struct.Struct('<HIIH')
RANK='RAM72_V2_SEALED_AUDIT_20261230'
EXPECT=924420
def req(v,m):
 if not v:raise RuntimeError(m)
def get(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def member(arr,vs):
 vs=np.asarray(vs,dtype='<u8');i=np.searchsorted(arr,vs)
 return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==vs)
def canonical_record(row):
 occ,n,cp,wdl,stm,gid=REC.unpack(row);req(stm in (0,1)and wdl in (0,1,2)and abs(cp)<4000,'record cp/wdl/stm')
 pos=[];z=occ
 while z:
  bit=z&-z;sq=bit.bit_length()-1;i=len(pos);v=(n[i//2]>>(4*(i%2)))&15
  req(v<12,'piece nibble');pos.append((sq,v));z^=bit
 req(len(pos)<=32 and sum(v==5 for _,v in pos)==sum(v==11 for _,v in pos)==1,'king count')
 req(all(((n[i//2]>>(4*(i%2)))&15)==0 for i in range(len(pos),32)),'nonzero spare nibble')
 ks=[]
 for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
  bits=0;a=bytearray(16)
  for i,(sq,v)in enumerate(sorted((s^flip,(t+6)%12 if swap else t)for s,t in pos)):
   bits|=1<<sq;a[i//2]|=v<<(4*(i%2))
  ks.append(struct.pack('<Q16sB',bits,a,stm^swap))
 return min(ks),gid
def independent_sample_rows(g):
 full_python_claim_verify(g,scope='QUARANTINE_ONLY')
 b=chess.Board();keys={orbit(b)};candidates={};gid=g['game_id'];seed=g['seed'];budget=g['budget'];split='val'if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],'big')%100==7 else'train'
 v={'1-0':2,'1/2-1/2':1,'0-1':0}[g['result']]
 for u in g['prefix']:b.push(b.parse_uci(u));keys.add(orbit(b))
 for i,x in enumerate(g['search'],len(g['prefix'])):
  if x['sel']:
   a=bytearray(16);occ=b.occupied
   for j,sq in enumerate(chess.scan_forward(occ)):
    p=b.piece_at(sq);a[j//2]|=(p.piece_type-1+(0 if p.color else 6))<<(4*(j%2))
   stm=int(not b.turn);row=REC.pack(occ,bytes(a),x['cp'],v if stm==0 else 2-v,stm,gid);name=f'QUARANTINE-{split}-n{budget}-{phase(b)}.btd'
   # Identical record can recur later, but production global dedup keeps first.
   candidates.setdefault((name,row),i)
  m=b.parse_uci(x['uci']);req(m in b.legal_moves,'sample illegal move');b.push(m);keys.add(orbit(b))
 req(b.fen()==g['final_fen']and b.outcome(claim_draw=False)and b.outcome(claim_draw=False).result()==g['result'],'sample actual natural outcome')
 return keys,candidates
def main():
 a=argparse.ArgumentParser()
 for k in ('root','pack','union','union-receipt'):a.add_argument('--'+k,type=pathlib.Path,required=True)
 a.add_argument('--out',type=pathlib.Path);a=a.parse_args();req(os.sched_getaffinity(0)<={2,3},'CPU allocation')
 root=a.root.resolve();pack=a.pack.resolve();r=get(pack/'receipt.json')
 req(r['status']=='V2_FINAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING'and r['source_retained']==EXPECT,'quarantine scope')
 req(sha(a.union)==r['union_sha']and sha(a.union_receipt)==r['union_receipt_sha'],'union receipt')
 for n,x in r['output'].items():
  p=pack/n;req(p.is_file()and sha(p)==x['sha256']and p.stat().st_size==x['bytes'],'output file mismatch '+n)
 req(set(r['output'])=={p.name for p in pack.iterdir()if p.is_file()and p.name!='receipt.json'},'output inventory')
 union=np.memmap(a.union,dtype='<u8',mode='r');req(len(union)==r['union_digests']and np.all(union[1:]>union[:-1]),'digest order')
 seal_ids={int(l)for l in(pack/'sealed-source-gids.txt').read_text().splitlines()};seal_keys={bytes.fromhex(l)for l in(pack/'sealed-eval-only-full-paths.hex').read_text().splitlines()}
 req(len(seal_ids)==1000 and len(seal_keys)==r['sealed_full_path_keys']and all(len(k)==25 for k in seal_keys),'sealed identity scope')
 sources={};origkeys=set();allmasks=collections.Counter();postgames=collections.Counter();budget_masks=collections.defaultdict(collections.Counter);sample_expected={}
 rawinv={(x['wave'],int(x['worker'].split('-')[1])):x for x in r['raw_inventory']}
 req(len(rawinv)==150,'raw inventory size')
 for spec in r['source_files']:
  sid=spec['source_id'];w=spec['wave'];name=spec['file'];req(sid not in sources and 181<=w<=205,'source ID')
  p=root/'runs'/f'wave-{w:03d}'/'verified'/name;b=p.read_bytes()
  req(hx(b)==spec['source_sha256'] and len(b)==spec['source_rows']*REC.size,'original BTD changed')
  budget=int(name.split('-n')[1].split('-')[0]);keys=[];gids=[];counts=collections.Counter()
  for i in range(spec['source_rows']):
   row=b[i*REC.size:(i+1)*REC.size];key,gid=canonical_record(row)
   req(key not in origkeys,'original V2 canonical duplicate');origkeys.add(key);keys.append(key);gids.append(gid)
   wi=(gid-(3500000000+w*100000))//10000;info=rawinv[(w,wi)];req(info['budget']==budget and 0<=gid-(3500000000+w*100000+wi*10000)<info['attempts'],'gid range')
  km=member(union,[digest(k)for k in keys]);masks=np.empty(len(keys),dtype=np.uint8)
  for i,(key,gid,known) in enumerate(zip(keys,gids,km)):
   mask=int(known)|2*int(gid in seal_ids)|4*int(key in seal_keys);masks[i]=mask;counts[str(mask)]+=1
   if not known:postgames[(gid,w,budget)]+=1
   if gid in seal_ids:sample_expected[(w,name,i)]=(gid,bool(known))
  req(dict(counts)==spec['masks']and counts['0']==spec['kept'],'original mask mismatch');allmasks.update(counts);budget_masks[str(budget)].update(counts)
  sources[sid]=dict(spec=spec,data=b,keys=b''.join(keys),masks=masks,seen=np.zeros(len(keys),dtype=np.bool_),budget=budget)
 req(len(origkeys)==EXPECT and dict(allmasks)==r['exclusive_masks'] and {b:dict(x)for b,x in budget_masks.items()}==r['budget_masks'],'source conservation/masks')
 req((pack/'original-v2-feature-orbits.bin').read_bytes()==b''.join(sorted(origkeys)),'original exact key receipt');del origkeys
 # Recompute deterministic rank universe independently from original BTD and immutable worker receipt metadata.
 candidates=collections.defaultdict(list)
 for (gid,w,budget),rows in postgames.items():
  wi=(gid-(3500000000+w*100000))//10000;info=rawinv[(w,wi)];seed=202612300000000000+w*100000+wi*10000+(gid-(3500000000+w*100000+wi*10000))
  rank=hx(f'{RANK}|{budget}|{seed}|{gid}|{info["ledger_sha256"]}'.encode());candidates[budget].append((rank,gid,rows))
 expected={gid:(rank,n)for budget in (10000,20000)for rank,gid,n in sorted(candidates[budget])[:500]}
 req(len(expected)==1000 and set(expected)==seal_ids,'deterministic sealed cohort mismatch')
 finalkeys=collections.defaultdict(set);retained=0
 for n in sorted(pack.glob('QUARANTINE-*.btd')):
  filedata=n.read_bytes();pv=(pack/(n.name+'.provenance.bin')).read_bytes();req(len(filedata)%REC.size==0 and len(pv)==len(filedata)//REC.size*P.size,'provenance size')
  for j in range(len(filedata)//REC.size):
   sid,i,gid,ply=P.unpack_from(pv,j*P.size);x=sources[sid];spec=x['spec'];req(spec['file']==n.name and i<spec['source_rows']and not x['seen'][i]and x['masks'][i]==0 and 8<=ply<=420,'retained row disposition')
   row=filedata[j*REC.size:(j+1)*REC.size];orig=x['data'][i*REC.size:(i+1)*REC.size];key=x['keys'][i*25:(i+1)*25]
   req(row==orig and REC.unpack(row)[-1]==gid and gid not in seal_ids and key not in seal_keys,'retained bytes/seal leakage')
   req(key not in finalkeys[x['budget']],'duplicate output');finalkeys[x['budget']].add(key);x['seen'][i]=True;retained+=1
 with (pack/'excluded-rows.jsonl').open()as f:
  for l in f:
   z=json.loads(l);x=sources[z['source_id']];i=z['row_index'];req(i<x['spec']['source_rows']and not x['seen'][i]and x['masks'][i]==z['mask']and z['mask']>0,'excluded row disposition')
   row=x['data'][i*REC.size:(i+1)*REC.size];req(hx(row)==z['row_sha256']and REC.unpack(row)[-1]==z['gid'],'excluded row hash');x['seen'][i]=True
 req(all(x['seen'].all()for x in sources.values())and retained==r['final_quarantine_rows']==allmasks['0'],'every source row exactly once')
 for budget in (10000,20000):
  req((pack/f'retained-n{budget}-orbits.bin').read_bytes()==b''.join(sorted(finalkeys[budget])),'retained budget orbit set')
 req(not(finalkeys[10000]&finalkeys[20000])and (pack/'retained-feature-orbits.bin').read_bytes()==b''.join(sorted(finalkeys[10000]|finalkeys[20000])),'retained union')
 # Exact 1000 sealed original game ledgers and independent source row checks.
 sm=[json.loads(l)for l in(pack/'sealed-source-manifest.jsonl').open()];raws=list((pack/'sealed-games-original.jsonl').open('rb'));req(len(sm)==len(raws)==1000,'sealed game count')
 byworker=collections.defaultdict(dict);sample_paths=set();sample_cand={};seal_counts=collections.Counter()
 for x,raw in zip(sm,raws):
  g=json.loads(raw);gid=x['gid'];req(gid in expected and x['rank']==expected[gid][0]and x['known_scope_rows']==expected[gid][1]and hx(raw)==x['line_sha256'] and gid==g['game_id']and g['eligibility']=='NATURAL_ELIGIBLE'and g['result']in ('1-0','0-1','1/2-1/2'),'sealed manifest/game')
  wi=int(x['worker'].split('-')[1]);info=rawinv[(x['wave'],wi)];req(info['ledger_sha256']==x['ledger_sha256']and info['receipt_sha256']==x['worker_receipt_sha256'],'sealed raw worker pin')
  byworker[(x['wave'],wi)][x['line_index']]=raw;keys,cands=independent_sample_rows(g);sample_paths.update(keys);sample_cand[gid]=cands;seal_counts[g['budget']]+=1
 req(set(sample_cand)==seal_ids and seal_counts=={10000:500,20000:500}and sample_paths==seal_keys,'sealed sample history/path proof')
 for (w,wi),idx in byworker.items():
  gl=root/'runs'/f'wave-{w:03d}'/f'worker-{wi}'/'all-trajectories.jsonl';req(sha(gl)==rawinv[(w,wi)]['ledger_sha256'],'sealed original ledger bytes')
  got=set()
  for i,raw in enumerate(gl.open('rb')):
   if i in idx:req(raw==idx[i],'sealed line mismatch');got.add(i)
  req(got==set(idx),'missing sealed source line')
 srcmap={(x['spec']['wave'],x['spec']['file']):x for x in sources.values()};seen=set();row_counts=collections.Counter();known_survives=collections.Counter()
 for l in(pack/'sealed-row-provenance.jsonl').open():
  z=json.loads(l);k=(z['wave'],z['file'],z['row_index']);req(k in sample_expected and k not in seen,'unexpected sealed row');seen.add(k)
  gid,known=sample_expected[k];x=srcmap[k[:2]];i=k[2];row=x['data'][i*REC.size:(i+1)*REC.size];key=x['keys'][i*25:(i+1)*25]
  req(z['gid']==gid and z['known_scope_protected']==known and z['source_file_sha256']==x['spec']['source_sha256']and z['row_hex']==row.hex()and z['row_sha256']==hx(row)and z['feature_orbit']==key.hex()and sample_cand[gid][(z['file'],row)]==z['source_ply'],'sealed exact source row/ply')
  row_counts[gid]+=1;known_survives[gid]+=not known
 req(seen==set(sample_expected)and all(row_counts[x['gid']]==x['original_retained_rows']and known_survives[x['gid']]==x['sealed_rows_after_known']for x in sm),'sealed source row conservation')
 out=dict(status='INDEPENDENT_V2_FINAL_QUARANTINE_VERIFIED_NO_TRAINING',source_rows=EXPECT,final_rows=retained,exclusive_masks=dict(allmasks),sealed_games=len(seal_ids),sealed_original_rows=sum(row_counts.values()),sealed_rows_after_known=sum(known_survives.values()),sealed_full_path_keys=len(seal_keys),final_exact_by_budget={str(b):len(k)for b,k in finalkeys.items()},filter_receipt_sha=sha(pack/'receipt.json'),union_sha=r['union_sha'],note='Exact original row disposition and sealed independent histories verified. Historical full holdout still blocked. No training release.')
 if a.out:
  with a.out.open('x')as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()
