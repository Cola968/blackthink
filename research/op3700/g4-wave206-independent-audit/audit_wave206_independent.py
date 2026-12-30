"""Independent source-aware wave206 audit. Read immutable completed artifacts only."""
import collections,hashlib,json,pathlib,random,struct,time,os,sys
import chess,numpy as np
N=pathlib.Path('blackthink-audit/ram72/night').resolve();H=N/'handover-g3';W=H/'runs/wave-206';V=N/'claimsafe-mid-generated-v4-20261230';S=N/'claimsafe-v2';P=N/'g4-own-g3-sensible-pool-20261230';OUT=N/'g4-independent-wave206-20261230'
REC=struct.Struct('<Q16shBBI')
GATE_SHA='3c37b7a1c4e9a2d124ddcb50fcd6ffafbc8f77fa17f8475dd254258913f6a65d';VERIFY_SHA='e8e9e57a4c1787d46d04b150bef43ba3cd671f4b456d331064067a8382ce4ca9';POOL_SHA='9d5d92eacf9a0a2c8aeb92ecb67bbe39c80b6ad9f4589ef0aa023b50322830de'
UNI_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
NEW=N.parent/'endgame/pawn-king-tempo-rfp-20261230/root-depth-and-pawn-source-eval-only-orbits.hex';NEW_SHA='3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def jd(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def ck(v,why):
 if not v:raise RuntimeError(why)
def packed_pairs(pieces,turn,mask=0,swap=False):
 rows=sorted((sq^mask,pt-1+(0 if c^swap else 6))for sq,pt,c in pieces)
 occ=0;n=bytearray(16)
 for i,(sq,v)in enumerate(rows):occ|=1<<sq;n[i//2]|=v<<(4*(i%2))
 return struct.pack('<Q16sB',occ,bytes(n),int(not(turn^swap)))
def feature(b):
 p=[(sq,x.piece_type,x.color)for sq,x in b.piece_map().items()]
 k=packed_pairs(p,b.turn);o=min(k,packed_pairs(p,b.turn,7),packed_pairs(p,b.turn,56,True),packed_pairs(p,b.turn,63,True))
 return k,o
def feature_record(r):
 occ,packed,cp,wdl,stm,gid=REC.unpack(r);p=[]
 for i,sq in enumerate(chess.scan_forward(occ)):
  v=(packed[i//2]>>(4*(i%2)))&15;ck(v<12,'packed piece');p.append((sq,v%6+1,v<6))
 ck(packed_pairs(p,not bool(stm))==r[:24]+bytes([stm]),'record canonical packing')
 o=min(packed_pairs(p,not bool(stm),mask,swap)for mask,swap in((0,False),(7,False),(56,True),(63,True)))
 return o,gid
def dig(o):return int.from_bytes(hashlib.sha256(o).digest()[:8],'little')
def hit(arr,o):
 d=dig(o);j=int(np.searchsorted(arr,np.uint64(d)));return j<len(arr)and int(arr[j])==d
def rkey(b):
 # Complete FIDE repeated-position identity: placement, side, legal castling rights and only legal en-passant.
 return (b.pawns,b.knights,b.bishops,b.rooks,b.queens,b.kings,b.occupied_co[0],b.occupied_co[1],b.turn,b.clean_castling_rights(),b.ep_square if b.has_legal_en_passant()else None)
def history_sha(root,h):return hx((root+'\n'+' '.join(h)).encode())
def phase(b):
 nonpawn=3*(len(b.pieces(chess.KNIGHT,True))+len(b.pieces(chess.KNIGHT,False))+len(b.pieces(chess.BISHOP,True))+len(b.pieces(chess.BISHOP,False)))+5*(len(b.pieces(chess.ROOK,True))+len(b.pieces(chess.ROOK,False)))+9*(len(b.pieces(chess.QUEEN,True))+len(b.pieces(chess.QUEEN,False)))
 if nonpawn<=12:return 'end'
 if (nonpawn<=32 and b.fullmove_number>=12)or b.fullmove_number>=17:return 'mid'
 return 'opening'
def verify_claim(b,h,rep,e,x,stage,summary):
 now3=rep[rkey(b)]>=3;now50=b.halfmove_clock>=100 # actual legal next proves nonmate
 by3=set();by50=set()
 if (not now3 and any(v>=2 for v in rep.values()))or (not now50 and b.halfmove_clock>=99):
  for m in b.legal_moves:
   b.push(m)
   if not now3 and rep[rkey(b)]>=2:by3.add(m.uci())
   if not now50 and b.halfmove_clock>=100 and b.is_fifty_moves():by50.add(m.uci())
   b.pop()
 expected={}
 if now3:expected['THREEFOLD_CURRENT']={None}
 elif by3:expected['THREEFOLD_PROSPECTIVE']=by3
 if now50:expected['FIFTY_CURRENT']={None}
 elif by50:expected['FIFTY_PROSPECTIVE']=by50
 ck(bool(e)==bool(expected),('claim coverage',len(h),expected,e))
 if e:
  ck(e['ply']==len(h)and e['fen']==b.fen()and e['side']==('W'if b.turn else'B')and e['history_sha']==history_sha(chess.STARTING_FEN,h)and e['stage']==stage and e['decision']=='DEFER_TO_NATURAL','claim receipt')
  ck(set(e['witnesses'])==set(expected)and all(v in expected[k]for k,v in e['witnesses'].items()),'claim witness')
  if stage=='PREFIX':ck(all(e[k]is None for k in ('completed_score','completed_depth','aligned','nodes')),'prefix label')
  else:ck(e['completed_depth']==x['completed_depth']and e['aligned']==x['aligned']and e['nodes']==x['nodes']and ((x['cp']is None and abs(e['completed_score'])>=31999)or e['completed_score']==x['cp']),'claim telemetry')
  summary.update(expected.keys())
def verify_pool(arr,sealed,held,binding):
 pr=P/'production-pool/receipt.json';pf=P/'production-pool/pool.jsonl';ck(sha(pr)==POOL_SHA,'pool receipt');x=jd(pr);ck(sha(pf)==x['pool_sha']==binding['pool_sha']and x['known_digest_sha']==UNI_SHA and x['pool_count']==1187 and x['source_kind']=='OWN_G3_NEAR_BEST_PREFIX_GENERATION','pool binding')
 parent=P/'final-pool/receipt.json';ck(sha(parent)==x['parent_pool_receipt_sha'],'parent pool receipt');parentrows=[json.loads(l)for l in(P/'final-pool/pool.jsonl').open()];ck(sha(P/'final-pool/pool.jsonl')==jd(parent)['pool_sha']and len(parentrows)==1193,'parent pool')
 rows=[json.loads(l)for l in pf.open()];old={r['gid']:r for r in parentrows};ck(len(rows)==1187 and len({r['gid']for r in rows})==1187 and len({r['feature_orbit']for r in rows})==1187 and len({tuple(r['prefix'][:16])for r in rows})==1187,'pool cardinality')
 ck(sha(P/'production-pool/excluded-source-rows.json')==x['post_smoke_excluded_sha'],'excluded source')
 lanes={}
 for sub in ('raw','tranche2/raw'):
  base=P/sub;term=base/'terminal.json';tx=jd(term);ck(tx['codes']==[0,0]and tx['failure']is None,'source terminal')
  for name,h in tx['files'].items():ck(sha(base/name)==h,'source raw hash '+name)
  for cpu in (4,5):
   l=base/f'worker-{cpu}.jsonl';lanes[(sha(term),cpu)]=(sha(l),l.read_bytes().splitlines(keepends=True))
 for r in rows:
  ck(old[r['gid']]==r and r['gid']not in held and r['source_kind']=='OWN_G3_NEAR_BEST_PREFIX_GENERATION','source row identity')
  lh,lines=lanes[(r['worker_receipt_sha256'],r['source_worker_cpu'])];raw=lines[r['line_index']];z=json.loads(raw)
  ck(lh==r['ledger_sha256']and hx(raw)==r['line_sha256']and z['event']=='end'and z['reason']=='OK'and z['gid']==r['gid']and z['seed']==r['original_seed']and z['prefix']==r['prefix']and z['fen']==r['fen']and z['feature_orbit']==r['feature_orbit']and z['own_root_cp']==r['own_root_cp'],'exact raw source row')
  b=chess.Board()
  for i,u in enumerate(r['prefix'],1):
   b.push(b.parse_uci(u))
   if i>=12:
    _,o=feature(b);ck(not hit(arr,o)and o not in sealed,'protected pool path')
  ck(b.fen()==r['fen']and feature(b)[1].hex()==r['feature_orbit']and 16<=r['ply']==len(r['prefix'])<=20 and abs(r['own_root_cp'])<=150,'pool legal identity')
 return rows
def audit_game(g,r,pool,arr,sealed,held,stats,claims,new):
 gid=g['game_id'];seed=g['seed'];budget=g['budget'];ck(g['scope']=='QUARANTINE_ONLY'and g['schema']=='RAM72_CLAIMSAFE_LEDGER_V2'and g['policy']=='NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1'and g['fixture']is False and g['initial_fen']==chess.STARTING_FEN and gid not in held,'game scope')
 row=pool[int.from_bytes(hashlib.sha256(('G4-MID-OWN-G3:'+str(seed)).encode()).digest()[:8],'big')%len(pool)]
 fields=('gid','original_seed','source_budget','source_kind','source_worker_cpu','line_index','line_sha256','ledger_sha256','worker_receipt_sha256','ply','feature_orbit','root_score_budget')
 ck(g['prefix']==row['prefix']and g['prefix_source']=={k:row[k]for k in fields},'actual prefix provenance')
 b=chess.Board();rep=collections.Counter({rkey(b):1});h=[];ev={e['ply']:e for e in g['claims']};ck(len(ev)==len(g['claims']),'duplicate claims');candidates=[];native=0;counts=collections.Counter()
 rng=random.Random(seed^0x9E3779B97F4A7C15);split='val'if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],'big')%100==7 else'train'
 for idx,x in enumerate(g['prefix']+g['search']):
  pref=idx<len(g['prefix']);stage='PREFIX'if pref else'SEARCH';u=x if pref else x['uci'];m=b.parse_uci(u)
  ck(m in b.legal_moves and not b.is_insufficient_material()and b.halfmove_clock<150 and rep[rkey(b)]<5,'played after mandatory result')
  verify_claim(b,h,rep,ev.pop(idx,None),x,stage,claims)
  if not pref:
   n=x['nodes'];cp=x['cp'];dep=x['completed_depth'];aligned=x['aligned']
   ck(type(n)is int and 0<n<=budget+max(64,budget//100)and type(dep)is int and type(aligned)is bool and (cp is None or type(cp)is int and abs(cp)<31999),'search telemetry')
   native+=n;ph=phase(b);stats['search_plies']+=1;stats['searched_'+ph]+=1
   counts['misaligned']+=not aligned
   k,o=feature(b);known=hit(arr,o);sample=o in sealed
   if known:stats['searched_known_path']+=1
   if sample:stats['searched_sealed_path']+=1
   quiet=not b.is_check()and not b.is_capture(m)and not m.promotion and b.halfmove_clock<80
   selection=bool(quiet and aligned and dep>0 and cp is not None and abs(cp)<4000 and n>=budget and ph in('mid','end')and (ph=='end'or rng.random()<.55)and(abs(cp)<=1000 or rng.random()<.3))
   blocked=selection and known
   ck(x['protected_rejected']is bool(blocked)and x['sel']is bool(selection and not blocked),'selection RNG / known gate mismatch')
   if blocked:counts['protected_rejected']+=1
   if x['sel']:
    ck(not known and not sample,'selected protected')
    candidates.append((o,k,cp,ph,int(not b.turn)))
  else:stats['prefix_plies']+=1
  b.push(m);h.append(u);rep[rkey(b)]+=1
  if pref and len(h)>=12:
   _,o=feature(b);ck(not hit(arr,o)and o not in sealed,'actual protected prefix')
 ck(not ev and g['final_fen']==b.fen()and g['final_history_sha']==history_sha(chess.STARTING_FEN,h)and native==g['native_nodes'] and len(candidates)==g['raw_candidate_count'],'final receipt')
 outcome=b.outcome(claim_draw=False)
 if outcome is None:
  ck(g['result']is None and g['termination']in('DEADLINE','PLY_CAP'),'unresolved result');status='UNRESOLVED_REJECT';v=None
 else:
  ck(g['result']==outcome.result()and g['termination']==outcome.termination.name,'natural result');v=1 if outcome.winner is None else 2 if outcome.winner else 0
  win=None if outcome.winner is None else('W'if outcome.winner else'B')
  status='HELD_AMBIGUOUS'if win and any(e['side']!=win for e in g['claims'])else'NATURAL_ELIGIBLE'
 ck(g['eligibility']==status and g['admitted_candidate_count']==(len(candidates)if status=='NATURAL_ELIGIBLE'else 0),'eligibility')
 counts[status]+=1;counts['raw_candidates']+=len(candidates);counts['admitted_candidates']+=g['admitted_candidate_count'];stats['native_nodes']+=native
 stats['games_with_claim']+=bool(g['claims']);stats['claim_events']+=len(g['claims']);stats['natural_games']+=outcome is not None
 if status!='NATURAL_ELIGIBLE':return [],counts,row['gid']
 out=[]
 for o,k,cp,ph,stm in candidates:
  record=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],cp,v if stm==0 else 2-v,stm,gid)
  out.append((o,f'QUARANTINE-{split}-n{budget}-{ph}.btd',record))
 return out,counts,row['gid']
def main():
 t=time.monotonic();ck(os.sched_getaffinity(0)in({4},{4,5}),'audit affinity');ck(not OUT.exists(),'fresh out')
 receipt=W/'verified/verified.json';ck(sha(receipt)==VERIFY_SHA,'immutable verified receipt');v=jd(receipt)
 gatep=H/'quarantine-gate-claimsafe-v2-g4-mid-generated-night-20261230.json';ck(sha(gatep)==GATE_SHA and v['gate_sha256']==GATE_SHA and v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','production gate');g=jd(gatep)
 for spec in (g['engine'],g['network'],g['known_all_digests'],g['base_gate'],g['prospective_production_binding'],g['known_abc_digests'],g['known_exact_exclusion'],g['p0_receipt']):ck(sha(H/spec['path'])==spec['sha256'],'gate input '+spec['path'])
 for n,h in g['sources'].items():ck(sha(S/n)==h,'source pin '+n)
 vb=v['mid_binding'];mp=V/'variant-manifest.json';ck(sha(mp)==vb['variant_manifest_sha']and jd(mp)['variant_sources']==vb['variant_sources'],'variant manifest')
 for n,h in vb['variant_sources'].items():ck(sha(V/n)==h,'variant source '+n)
 up=H/g['known_all_digests']['path'];ck(sha(up)==UNI_SHA==vb['known_digest_sha'],'union pin');arr=np.memmap(up,dtype='<u8',mode='r');ck(np.all(arr[1:]>arr[:-1]),'union order')
 bind=jd(H/g['prospective_production_binding']['path']);ss=N/'g4-v2-final-known-quarantine/sealed-eval-only-full-paths.hex';sg=N/'g4-v2-final-known-quarantine/sealed-source-gids.txt'
 ck(sha(ss)==bind['sample_paths_sha']and sha(sg)==bind['sample_source_gids_sha'],'sealed pins');sealed={bytes.fromhex(l)for l in ss.read_text().splitlines()};held={int(l)for l in sg.read_text().splitlines()};ck(len(sealed)==139312 and len(held)==1000,'sample cardinality')
 # All known whole-game hold sidecars actually in prior smoke receipt, plus smoke source game IDs.
 for path,h in jd(N/'g4-mid-prefix-pool-smoke-20261230/receipt.json')['hold_gid_sources'].items():
  p=pathlib.Path(path);ck(sha(p)==h,'held source gid pin');held.update(int(x)for x in p.read_text().splitlines())
 hold=N/'g4-smoke-source-whole-holds-20261230/source-gids.txt';ck(sha(hold)=='d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c','smoke hold');held.update(map(int,hold.read_text().splitlines()))
 ck(sha(NEW)==NEW_SHA,'new research protection pin');new={bytes.fromhex(x)for x in NEW.read_text().splitlines()}
 pool=verify_pool(arr,sealed,held,vb);print('POOL PASS',len(pool),flush=True)
 retained={};file_records={};newhits=[];newcounts=collections.Counter();observed_counts={}
 for name,z in v['files'].items():
  p=W/'verified'/name;ck(sha(p)==z['sha256']and p.stat().st_size==32*z['rows'],'BTD file pin')
  rs=[r for r in map(bytes, np.fromfile(p,dtype='V32'))];file_records[name]=rs;observed_counts[name]=len(rs)
  for rec in rs:
   o,gid=feature_record(rec);ck(o not in retained and gid not in held and not hit(arr,o)and o not in sealed,'retained duplicate/protected')
   retained[o]=(name,rec)
   if o in new:newhits.append(dict(feature_orbit=o.hex(),gid=gid,file=name));newcounts[name]+=1
 ck(observed_counts==v['counts'],'verified BTD counts')
 stats=collections.Counter();claims=collections.Counter();allc=[];ids=set();seeds=set();worker_results=[];source_used=collections.Counter();policy=collections.Counter()
 selected_by_budget=collections.Counter()
 for j,wi in enumerate(v['workers']):
  p=W/wi['path'];r=jd(p/'receipt.json');ck(sha(p/'receipt.json')==wi['receipt_sha256']and r['status']=='PRODUCED_CLAIMSAFE_V2' and r['mid_binding']==vb and r['gate_sha256']==GATE_SHA and r['sources']==g['sources']and r['source_sha256']==vb['variant_sources']['produce_mid.py'],'worker receipt binding')
  ck(sha(p/'attempts.jsonl')==r['attempts_sha256']and sha(p/'all-trajectories.jsonl')==r['ledger_sha256'],'worker raw hashes')
  attempts=[json.loads(l)for l in(p/'attempts.jsonl').open()];ck(len(attempts)==r['attempts'],'attempt count');lookup={};wc=collections.Counter();ws=collections.Counter();startc=len(allc)
  for k,a in enumerate(attempts):
   gid=a['gid'];seed=a['seed'];ck(gid==r['game_id_base']+k and seed==r['seed_base']+k and gid not in ids and seed not in seeds and gid not in held,'attempt identity');ids.add(gid);seeds.add(seed);lookup[gid]=a
  for l in(p/'all-trajectories.jsonl').open():
   x=json.loads(l);a=lookup.pop(x['game_id']);ck(x['seed']==a['seed']and x['native_nodes']==a['nodes']and x['eligibility']==a['reason']and x['budget']==r['budget'],'attempt linkage')
   c,cc,source=audit_game(x,r,pool,arr,sealed,held,ws,claims,new);allc.extend(c);wc.update(cc);source_used[source]+=1
  ck(not lookup and dict(+wc)==r['counts'] and ws['native_nodes']==r['native_nodes'] and wi['nodes']==r['native_nodes'],'worker counts')
  stats.update(ws);policy.update(wc);worker_results.append(dict(worker=wi['path'],budget=r['budget'],attempts=len(attempts),native_nodes=r['native_nodes'],wall_seconds=r['wall_seconds'],counts=dict(wc),raw_admitted=len(allc)-startc,controller_retained=wi['accepted']))
  print(wi['path'],'PASS',dict(wc),flush=True)
 # Byte-exact first occurrence and file ordering. No live sqlite access.
 first={};expected={n:[]for n in file_records};later=0;omitted=set();by_budget_candidates=collections.Counter()
 for o,name,rec in allc:
  by_budget_candidates[name]+=1
  if o in first:later+=1;continue
  first[o]=(name,rec)
  if o in retained:
   ck(retained[o]==(name,rec),'retained not first eligible matching byte row');expected[name].append(rec)
  else:omitted.add(o)
 ck(len(first)==len(retained)+len(omitted)and set(retained)<=set(first)and expected==file_records,'exact BTD row membership/order')
 ck(len(allc)-len(retained)==v['dedup'] and len(allc)==policy['admitted_candidates'],'duplicate accounting')
 # Immutable prior final datasets: distinguish within-wave duplicate and known prior identities; never open mutable live dedup DB.
 v1=N/'g4-v1-final-known-quarantine';v2=N/'g4-v2-supplemented-quarantine-20261230';r1=jd(v1/'receipt.json');r2=jd(v2/'supplemental-receipt.json')
 p1=v1/'v1-retained-orbits.bin';p2=v2/'retained-feature-orbits.bin';ck(sha(p1)==r1['retained_key_sha'],'prior V1 key hash')
 h2=r2['output']['retained-feature-orbits.bin']['sha256'] if 'retained-feature-orbits.bin' in r2['output'] else r2['files']['retained-feature-orbits.bin']['sha256']
 ck(sha(p2)==h2,'prior V2 key hash')
 def prior_hits(p,keys):
  a=np.memmap(p,dtype='S25',mode='r');ck(np.all(a[1:]>=a[:-1]),'prior sorted '+str(p));b=np.array(sorted(keys),dtype='S25');i=np.searchsorted(a,b);ok=(i<len(a))&(a[np.minimum(i,len(a)-1)]==b);return set(bytes(b[j]).ljust(25,b'\0')for j in np.flatnonzero(ok))
 rv1=prior_hits(p1,retained);rv2=prior_hits(p2,retained);ck(not rv1 and not rv2,'prior retained duplicate')
 ov1=prior_hits(p1,omitted);ov2=prior_hits(p2,omitted);known_prior=ov1|ov2
 policy['dedup']=len(allc)-len(retained);ck(dict(+policy)==v['policy_counts'],'global policy')
 budgets={}
 for b in (10000,20000):
  mid=sum(n for k,n in observed_counts.items()if f'-n{b}-mid.'in k);end=sum(n for k,n in observed_counts.items()if f'-n{b}-end.'in k);rw=[r for r in worker_results if r['budget']==b]
  budgets[str(b)]=dict(mid=mid,end=end,total=mid+end,mid_fraction=mid/(mid+end),wall_rate_per_hour=(mid+end)*3600/415.22304940199683,worker_core_hour_rate=(mid+end)*3600/sum(r['wall_seconds']for r in rw),admitted_before_dedup=sum(r['raw_admitted']for r in rw),native_nodes=sum(r['native_nodes']for r in rw))
 OUT.mkdir();(OUT/'new-eval-overlaps.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n'for x in newhits))
 result=dict(status='INDEPENDENT_WAVE206_VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',wave=206,verified_receipt_sha=VERIFY_SHA,gate_sha=GATE_SHA,pool_receipt_sha=POOL_SHA,pool_rows=len(pool),distinct_source_prefixes_used=len(source_used),attempts=len(ids),held_source_ids=len(held),sealed_keys=len(sealed),stats=dict(stats),claim_witness_counts=dict(claims),policy_counts=dict(policy),worker_results=worker_results,retained_rows=len(retained),counts=observed_counts,budgets=budgets,within_wave_later_duplicate_candidates=later,first_omitted=len(omitted),first_omitted_matching_prior_immutable_retained=len(known_prior),first_omitted_unexplained_by_final_prior_retained=len(omitted-known_prior),prior_v1_retained_overlap=len(rv1),prior_v2_retained_overlap=len(rv2),known_or_sealed_retained_overlap=0,new_research_keys_sha=NEW_SHA,new_research_overlap=len(newhits),new_research_overlap_counts=dict(newcounts),new_research_overlap_file_sha=sha(OUT/'new-eval-overlaps.jsonl'),limitations='No live database read; historical omitted first identities not present in final V1/V2 may reflect prior DB quarantined/removed rows and are not independently attributable. Verify exact row provenance, legal history / claim and selection; worker receipt telemetry not per-search raw UCI proof. Known scope only; new research exclusions frozen after gate require final supplemental removal if hit.',source_sha=sha(pathlib.Path(__file__)),wall_seconds=time.monotonic()-t)
 (OUT/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()

