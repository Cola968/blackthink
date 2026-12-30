import argparse,collections,hashlib,json,pathlib,random,sys,time
import chess,numpy as np
from generate import allowed,sanity,SEED,GID,N,BUDGET,ROOT_BUDGET,MAX_NATIVE,BASE_SHA,NET_SHA
from verify_night_selfplay import orbit,sha
def jd(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def hit(arr,key):
 d=int.from_bytes(hashlib.sha256(key).digest()[:8],'little');i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr) and int(arr[i])==d
def raw_queries(path):
 marker=None;lines=[]
 with path.open()as f:
  for l in f:
   l=l.rstrip('\n')
   if l.startswith('@@ '):
    if marker is not None:assert lines and lines[-1].startswith('bestmove ');yield marker,lines
    marker=l.split() if l.startswith(('@@ query ','@@ root '))else None;lines=[]
   elif marker is not None:
    if l.startswith('>> quit'):
     assert lines[-1].startswith('bestmove ');yield marker,lines;marker=None;lines=[]
    else:lines.append(l)
 if marker is not None:assert lines[-1].startswith('bestmove ');yield marker,lines
def verify_q(r,marker,lines,b,hist):
 root=r['event']=='root_query';i=r['index'];assert marker==(['@@','root',str(i)] if root else ['@@','query',str(i),'ply',str(r['ply']),'group',str(r['group'])])
 budget=ROOT_BUDGET if root else BUDGET
 assert lines[:3]==['>> ucinewgame','>> position startpos'+(' moves '+' '.join(hist) if hist else ''),'>> go nodes '+str(budget)+(' searchmoves '+' '.join(r['allowed']) if r['allowed'] else '')]
 assert len([z for z in lines if z.startswith('bestmove ')])==1
 legal={m.uci()for m in b.legal_moves};assert r['uci']in legal and (not r['allowed']or r['uci']in r['allowed']) and r['uci']==lines[-1].split()[1]
 telemetry=[z for z in lines if z.startswith('info string ram72 nodes ')];assert len(telemetry)==1
 f=dict(zip(telemetry[0].split()[3::2],telemetry[0].split()[4::2]));n=int(f['nodes'])
 complete=[]
 for l in lines:
  if l.startswith('info depth ')and ' pv 'in l:
   z=l.split();q=b.copy();pv=z[z.index('pv')+1:]
   for u in pv:q.push(q.parse_uci(u))
   if 'seldepth'in z:complete.append((int(z[z.index('depth')+1]),int(z[z.index('nodes')+1]),z[z.index('score')+1:z.index('score')+3],pv))
 d1=[z[1]for z in complete if z[0]==1];assert len(d1)==1 and 0<d1[0]<=budget and d1[0]<=n<=budget+1 and (d1[0]<budget or n==budget)
 assert f['hidden']=='768' and f['played']==r['uci'] and int(f['score'])==r['cp'] and n==r['nodes'] and d1[0]==r['d1']and int(f['depth'])==r['depth']
 assert r['aligned']==(f['completed']==f['played'] and complete[-1][2][0]=='cp' and int(complete[-1][2][1])==r['cp'] and complete[-1][3][0]==r['uci'])
 return n
def main():
 p=argparse.ArgumentParser();p.add_argument('--run',type=pathlib.Path,required=True);p.add_argument('--union',type=pathlib.Path,required=True);p.add_argument('--union-sha',required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--extra',type=pathlib.Path,required=True);p.add_argument('--extra-sha',required=True);a=p.parse_args()
 assert not a.out.exists() and sha(a.union)==a.union_sha and sha(a.extra)==a.extra_sha;arr=np.memmap(a.union,dtype='<u8',mode='r');extras={bytes.fromhex(x)for x in a.extra.read_text().splitlines()}
 t=jd(a.run/'terminal.json');setup=jd(a.run/'setup.json')
 assert t['codes']==[0,0] and t['failure']is None and setup['engine_sha']==BASE_SHA and setup['net_sha']==NET_SHA and setup['extra_sha']==a.extra_sha and setup['known_digest_sha']==a.union_sha
 assert t['wall_seconds']<=600 and setup['attempts']==N and setup['node_cap']==MAX_NATIVE
 for name,h in t['files'].items():assert sha(a.run/name)==h
 reasons=collections.Counter();candidates=[];seen=set();nodes=0;queries=0;plus=0;all_attempts=set();path_hits=0;attempt_paths=0
 for cpu in (4,5):
  rawiter=iter(raw_queries(a.run/f'worker-{cpu}.raw'));ledger=a.run/f'worker-{cpu}.jsonl';lh=sha(ledger);local=0;last=None;idx=None
  for line_index,raw in enumerate(ledger.open('rb')):
   r=json.loads(raw);event=r['event']
   if event=='attempt':
    assert idx is None and r['index']not in all_attempts and r['index']%2==cpu-4 and r['seed']==SEED+r['index'] and r['gid']==GID+r['index']
    idx=r['index'];all_attempts.add(idx);rng=random.Random(SEED+idx);target=rng.randrange(16,21);assert r['target']==target
    b=chess.Board();hist=[];qs=[];groups=None;final=None;known=False
   elif event in ('query','root_query'):
    assert r['index']==idx
    if event=='query':
     assert r['ply']==len(hist)
     if groups is None:
      choices=sorted(m.uci()for m in b.legal_moves if allowed(b,m,len(hist)));rng.shuffle(choices);groups=[sorted(choices[::2]),sorted(choices[1::2])]
     assert r['group']==len(qs)and r['allowed']==groups[r['group']];qs.append(r)
    else:
     assert len(hist)==target and not r['allowed']and sanity(b) and not known;final=r
    m,ls=next(rawiter);n=verify_q(r,m,ls,b,hist);local+=n;queries+=1;plus+=n==(ROOT_BUDGET if event=='root_query'else BUDGET)+1
   elif event=='selected':
    assert r['index']==idx and r['ply']==len(hist) and len(qs)==sum(bool(g)for g in groups) and all(q['aligned']for q in qs)
    best=max(q['cp']for q in qs);assert abs(best)<=180
    x=rng.choice([q for q in qs if q['cp']>=best-45 and abs(q['cp'])<=180])
    assert (r['uci'],r['cp'],r['best_cp'])==(x['uci'],x['cp'],best)
    b.push_uci(x['uci']);hist.append(x['uci']);groups=None;qs=[]
    if len(hist)>=12 and (hit(arr,orbit(b)) or orbit(b) in extras):known=True;path_hits+=1
   elif event=='end':
    assert r['index']==idx and r['gid']==GID+idx and r['seed']==SEED+idx and r['native_nodes_total']==local and r['prefix']==hist and r['fen']==b.fen() and r['feature_orbit']==orbit(b).hex()
    reasons[r['reason']]+=1;attempt_paths+=len(hist)
    if r['reason']=='OK':
     assert len(hist)==target and sanity(b) and final and final['aligned']and abs(final['cp'])<=150 and r['own_root_cp']==final['cp']
     if not known:
      candidates.append(dict(gid=r['gid'],original_seed=r['seed'],source_budget=BUDGET,source_kind='OWN_G3_NEAR_BEST_PREFIX_GENERATION',source_worker_cpu=cpu,line_index=line_index,line_sha256=hx(raw),ledger_sha256=lh,worker_receipt_sha256=sha(a.run/'terminal.json'),ply=target,prefix=hist,fen=b.fen(),feature_orbit=r['feature_orbit'],own_root_cp=final['cp'],root_score_budget=ROOT_BUDGET))
    idx=None
   elif event=='terminal':
    assert idx is None and r['cpu']==cpu and r['native_nodes']==local;last=r
   else:raise RuntimeError(event)
  assert last is not None and next(rawiter,None)is None;nodes+=local
 assert nodes<=MAX_NATIVE and len(all_attempts)==sum(reasons.values())
 selected=[];unique_open=set()
 for r in sorted(candidates,key=lambda x:hx(('G4-OWN-PREFIX-20261230:'+str(x['original_seed'])).encode())):
  k=r['feature_orbit'];opening=tuple(r['prefix'][:16])
  if k not in seen and opening not in unique_open:seen.add(k);unique_open.add(opening);selected.append(r)
 # Frozen rule: all eligible distinct rows, no post-result top-up or relaxed filter.
 a.out.mkdir();fp=a.out/'pool.jsonl';fp.write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n'for x in selected))
 result=dict(status='OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING' if len(selected)>=1024 else 'BLOCK_UNDERFILLED_OWN_G3_POOL',source_kind='OWN_G3_NEAR_BEST_PREFIX_GENERATION',known_digest_sha=a.union_sha,extra_source_exclusion_sha=a.extra_sha,pool_sha=sha(fp),pool_count=len(selected),source_gid_count=len(selected),root_orbits=len(seen),attempts=len(all_attempts),attempted_path_plies=attempt_paths,actual_native_nodes=nodes,queries=queries,conditional_plus_one=plus,rejections=dict(reasons),duplicate_eligible=len(candidates)-len(selected),known_or_extra_path_hits=path_hits,terminal_sha=sha(a.run/'terminal.json'),setup_sha=sha(a.run/'setup.json'),generator_sha=setup['source_sha'],engine_sha=BASE_SHA,net_sha=NET_SHA,ply_distribution=dict(collections.Counter(x['ply']for x in selected)),limit='Source generation only; own low-budget restricted-root scores proxy, not verified opening optimality; no labels or training. Synthetic source IDs, not V2 GIDs.')
 (a.out/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()

