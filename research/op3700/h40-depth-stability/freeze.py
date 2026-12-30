import collections,hashlib,json,pathlib,struct,os,time
import chess,numpy as np
from verify_night_selfplay import orbit,packed,phase,REC,sha
from verify_claimsafe import verify
N=pathlib.Path('blackthink-audit/ram72/night').resolve();H=N/'handover-g3';A=N/'g4-h40-own';D=A/'first-updated-quarantine';R=A/'run-v2';O=N/'g4-h40-depth-stability-20261230';F=O/'freeze'
U=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
NEW=N.parent/'endgame/pawn-king-tempo-rfp-20261230/root-depth-and-pawn-source-eval-only-orbits.hex';NEW_SHA='3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67'
MP=N/'g4-own-g3-sensible-pool-20261230/production-pool/pool.jsonl';MP_SHA='0284acb56e8cbf1814c280282e29b99bc1304875c9f92b96999134ebef2dae5d'
SEED='RAM72-H40-DEPTH-STABILITY-20261230-v1';PR=struct.Struct('<HIIH')
def jd(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def ck(v,m):
 if not v:raise RuntimeError(m)
def hit(a,k):
 d=int.from_bytes(hashlib.sha256(k).digest()[:8],'little');i=int(np.searchsorted(a,np.uint64(d)));return i<len(a)and int(a[i])==d
def main():
 t=time.monotonic();ck(os.sched_getaffinity(0)=={4}and not F.exists(),'freeze affinity/fresh')
 ck(sha(D/'receipt.json')=='2064e449181ddea61347300807cd5b4eebaeb55453220188072ae69859aada56','H40 updated receipt')
 rr=jd(D/'receipt.json');ck(rr['retained']==24535 and rr['status']=='H40_FIRST_SEGMENT_UPDATED_FILTER_QUARANTINE_ONLY' and sha(D/'H40-admitted-source-ids.jsonl')==rr['replacement_source_ids_sha'] and sha(D/'H40-admitted-feature-orbits.bin')==rr['replacement_keys_sha'],'H40 identities')
 ck(sha(U)==U_SHA and sha(NEW)==NEW_SHA and sha(MP)==MP_SHA,'latest protection')
 arr=np.memmap(U,dtype='<u8',mode='r');new={bytes.fromhex(x)for x in NEW.read_text().splitlines()};mkeys=set()
 for l in MP.open():
  b=chess.Board()
  for i,u in enumerate(json.loads(l)['prefix'],1):
   b.push_uci(u)
   if i>=12:mkeys.add(orbit(b))
 held=set();holdpins={}
 for path,h in jd(N/'g4-mid-prefix-pool-smoke-20261230/receipt.json')['hold_gid_sources'].items():
  p=pathlib.Path(path);ck(sha(p)==h,'hold gid');held.update(map(int,p.read_text().splitlines()));holdpins[str(p)]=h
 p=N/'g4-smoke-source-whole-holds-20261230/source-gids.txt';ck(sha(p)=='d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c','smoke hold');held.update(map(int,p.read_text().splitlines()));holdpins[str(p)]=sha(p)
 init=N/'g4-v2-final-known-quarantine';iv=jd(init/'receipt.json');ck(sha(init/'receipt.json')=='d8b41b4df94cfc06f24c35bbaa434262e8a01c7c387581db212d934d9196a964','source V2 receipt');source={x['source_id']:x for x in iv['source_files']};raw={(x['wave'],int(x['worker'].split('-')[1])):x for x in iv['raw_inventory']}
 labels={};proofpins={}
 for i in range(1,6):
  p=R/f'batch-{i}';br=jd(p/'receipt.json');proof=jd(p/'independent-proof.json');ck(proof['status']=='H40_INDEPENDENT_BATCH_VERIFIED_QUARANTINE'and proof['batch_receipt_sha']==sha(p/'receipt.json')and sha(p/'labels.jsonl')==br['ledger_sha']and proof['accepted']==br['accepted'],'independent batch proof')
  proofpins[str(p/'independent-proof.json')]=sha(p/'independent-proof.json')
  for l in(p/'labels.jsonl').open():
   x=json.loads(l)
   if x['accepted']:ck(x['id']not in labels,'duplicate H40 label');labels[x['id']]=x
 rawrows={}
 for z in rr['files']:
  f=D/z['file'];p=D/z['provenance_file'];ck(sha(f)==z['sha256']and sha(p)==z['provenance_sha'],'H40 retained row file')
  a=f.read_bytes();b=p.read_bytes();ck(len(a)==32*z['rows']and len(b)==12*z['rows'],'H40 retained width')
  for i in range(z['rows']):
   pr=b[i*12:(i+1)*12];sid,idx,gid,ply=PR.unpack(pr);id=f'{sid}:{idx}';ck(id not in rawrows,'duplicate H40 admitted provenance');rawrows[id]=(a[i*32:(i+1)*32],pr)
 pool=[json.loads(l)for l in(D/'H40-admitted-source-ids.jsonl').open()];ck(len(pool)==len(rawrows)==24535,'updated inventory')
 groups=collections.defaultdict(list)
 for r in pool:
  q=labels[r['id']];row,pr=rawrows[r['id']];ck(q['accepted']and q['nodes']==40000 and q['aligned']and q['new_cp']==r['new_cp']and q['old_cp']==r['old_cp']and q['static_cp']==r['static_cp']and q['key']==r['key']and q['gid']==r['gid']and q['role']==r['role']and q['budget']==r['budget']and bytes.fromhex(q['new_row_hex'])==row and bytes.fromhex(q['provenance_hex'])==pr,'updated H40 source/link')
  groups[(r['role'],r['budget'])].append(r)
 for g,x in groups.items():x.sort(key=lambda r:(hx((SEED+'|'+r['id']).encode()),r['id']))
 cache={};orig_btd={};selected=[];gids=set();keys=set();allkeys=set();reasons=collections.Counter();positions=collections.Counter()
 def getgame(r):
  spec=source[r['source_id']];w=spec['wave'];wi=(r['gid']-(3500000000+w*100000))//10000;ri=raw[(w,wi)];p=H/'runs'/f'wave-{w:03d}'/f'worker-{wi}'
  if (w,wi)not in cache:
   ck(sha(p/'receipt.json')==ri['receipt_sha256']and sha(p/'all-trajectories.jsonl')==ri['ledger_sha256'],'source worker pin')
   cache[(w,wi)]={g['game_id']:(g,hx(l))for l in(p/'all-trajectories.jsonl').open('rb')for g in[json.loads(l)]}
  return cache[(w,wi)][r['gid']],ri,spec
 for take in range(32):
  for group in [('hard',10000),('hard',20000),('random',10000),('random',20000)]:
   while positions[group]<len(groups[group]):
    r=groups[group][positions[group]];positions[group]+=1;key=bytes.fromhex(r['key'])
    if r['gid']in held or r['gid']in gids or key in keys:reasons['gid_or_root_hold_or_duplicate']+=1;continue
    if hit(arr,key)or key in new or key in mkeys:reasons['root_protected']+=1;continue
    (g,lh),ri,spec=getgame(r);q=labels[r['id']]
    ck(g['schema']=='RAM72_CLAIMSAFE_LEDGER_V2'and g['scope']=='QUARANTINE_ONLY'and g['eligibility']=='NATURAL_ELIGIBLE'and g['fixture']is False and g['initial_fen']==chess.STARTING_FEN and g['budget']==r['budget']and q['raw_line_sha']==lh and q['worker_ledger_sha']==ri['ledger_sha256'],'raw source eligibility')
    b=chess.Board();hist=g['prefix']+[z['uci']for z in g['search']];paths=[orbit(b)];root=None;target=None;protected=False
    for i,u in enumerate(hist):
     ck(b.outcome(claim_draw=False)is None,'source after terminal');m=b.parse_uci(u)
     if i==r['ply']:
      z=g['search'][i-len(g['prefix'])];ck(i>=len(g['prefix'])and z['sel']and z['aligned']and not z['protected_rejected']and z['cp']==r['old_cp']and z['nodes']>=g['budget']and phase(b)=='mid' and not b.is_check()and not b.is_capture(m)and not m.promotion and b.halfmove_clock<80,'source root eligibility')
      ck(orbit(b)==key and b.fen()in(q['fen'],) or b.fen(en_passant='fen')==q['fen']and orbit(b)==key,'root FEN/key')
      root=b.copy();target=z
     b.push(m);k=orbit(b);paths.append(k)
     if i+1>=12 and (hit(arr,k)or k in new or k in mkeys):protected=True
    if protected:reasons['source_path_protected_after11']+=1;continue
    ck(root is not None and b.outcome(claim_draw=False)is not None and b.outcome(claim_draw=False).result()==g['result']and b.fen()==g['final_fen']and hx((g['initial_fen']+'\n'+' '.join(hist)).encode())==g['final_history_sha'],'full natural source')
    ck(verify(g,scope='QUARANTINE_ONLY')['status']=='NATURAL_ELIGIBLE','corrected claims source proof')
    k=packed(root);stm=int(not root.turn);v={'1-0':2,'1/2-1/2':1,'0-1':0}[g['result']];old=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],r['old_cp'],v if stm==0 else 2-v,stm,r['gid'])
    if r['source_id']not in orig_btd:
     p=H/'runs'/f"wave-{spec['wave']:03d}"/'verified'/spec['file'];data=p.read_bytes();ck(hx(data)==spec['source_sha256'],'original BTD pin');orig_btd[r['source_id']]=data
    ix=r['source_index'];ck(orig_btd[r['source_id']][ix*32:(ix+1)*32]==old==bytes.fromhex(q['row_hex'])and hx((g['initial_fen']+'\n'+' '.join(hist[:r['ply']])).encode())==q['history_sha'],'source label bytes')
    selected.append(dict(r,history=hist[:r['ply']],full_history=hist,fen=root.fen(),raw_line_sha=lh,worker_ledger_sha=ri['ledger_sha256'],worker_receipt_sha=ri['receipt_sha256'],source_wave=spec['wave'],source_file=spec['file'],source_btd_sha=spec['source_sha256'],source_bestmove=target['uci'],source_depth=target['completed_depth'],h40_depth=q['depth'],h40_bestmove=q['played'],h40_pv_count=q['pv_count'],h40_fen=q['fen'],h40_history_sha=q['history_sha'],original_result=g['result']))
    gids.add(r['gid']);keys.add(key);allkeys.update(paths);break
   else:raise RuntimeError(('underfilled stratum',group,len(selected),dict(reasons)))
 ck(len(selected)==len(gids)==len(keys)==128,'cohort unique')
 F.mkdir();(F/'manifest.json').write_text(json.dumps(selected,sort_keys=True,indent=2)+'\n');(F/'eval-only-source-gids.txt').write_text(''.join(f'{x}\n'for x in sorted(gids)));(F/'source-full-paths.hex').write_text(''.join(x.hex()+'\n'for x in sorted(allkeys)))
 result=dict(status='FROZEN_EVAL_ONLY_NO_QUERY_YET',seed=SEED,pool_receipt_sha=sha(D/'receipt.json'),original_first_h40_source_ids_sha=rr['replacement_source_ids_sha'],known_union_sha=U_SHA,new_eval_keys_sha=NEW_SHA,production_pool_sha=MP_SHA,all_m_path_keys=len(mkeys),prior_held_gid_count=len(held),hold_pins=holdpins,batch_proof_pins=proofpins,selected=128,strata={f'{r}|{b}':32 for r,b in groups},rejected=dict(reasons),attempted_by_stratum={f'{r}|{b}':positions[(r,b)]for r,b in groups},manifest_sha=sha(F/'manifest.json'),gids_sha=sha(F/'eval-only-source-gids.txt'),full_path_sha=sha(F/'source-full-paths.hex'),full_path_keys=len(allkeys),source_sha=sha(pathlib.Path(__file__)),wall_seconds=time.monotonic()-t)
 (F/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()

