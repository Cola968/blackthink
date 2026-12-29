"""Independent legal replay of own composed endgame trajectories; export quarantine only."""
import argparse, collections, hashlib, json, sqlite3, struct
from pathlib import Path
import chess, numpy as np
from verify_night_selfplay import REC, orbit, packed, sha, require
from produce_night_selfplay import digest_hit
from targeted import GATE, OWNER

def material(b):
 return tuple(sorted(''.join(sorted(p.symbol().upper() for p in b.piece_map().values() if p.color==c and p.piece_type!=chess.KING)) for c in (True,False)))
M={ 'KBN-K':('','BN'),'KBB-K':('','BB'),'KQ-KR':('Q','R'),'KPK':('','P'),'KRP-KR':('PR','R'),'KBP-KNP':('BP','NP'),'KRP-KBP':('BP','PR'),'KPPP-KPP':('PP','PPP')}

def verify(root,folders,out):
 gate=root/'quarantine-gate.json';require(sha(gate)==GATE,'gate changed');cfg=json.loads(gate.read_text());dp=root/cfg['known_all_digests']['path'];require(sha(dp)==cfg['known_all_digests']['sha256'],'holdout digest changed');dig=np.memmap(dp,dtype='<u8',mode='r')
 db=sqlite3.connect('file:'+str(root/'night-dedup.sqlite')+'?mode=ro',uri=True,timeout=2);out.mkdir(exist_ok=False)
 # Read-only cross-dedup is provisional while general production continues; final full join required.
 seen=set(); gids=set();seeds=set(); starts=set();counts=collections.Counter();stats=collections.Counter();games=collections.Counter(); metrics=collections.defaultdict(collections.Counter); handles={}; manifests=[]
 try:
  for folder in folders:
   receipt=json.loads((folder/'receipt.json').read_text());ledger=folder/'games.jsonl';require(receipt['owner']==OWNER and receipt['gate_sha']==GATE and receipt['status']=='QUARANTINE_ONLY' and receipt['ledger_sha']==sha(ledger),'receipt mismatch');require(receipt['producer_sha']==sha(Path(__file__).with_name('targeted.py')),'producer changed');ns=0; rr=collections.Counter()
   for line in ledger.open():
    g=json.loads(line); b=chess.Board(g['start']); name=g['class_name'];budget=g['budget'];gid=g['gid'];seed=g['seed'];require(g['owner']==OWNER and g['origin']=='OWN_COMPOSED_FEN_NO_PRIOR_HISTORY' and b.is_valid() and b.halfmove_clock==0 and b.fullmove_number==1 and not b.castling_rights and b.ep_square is None and not b.is_check() and b.outcome(claim_draw=False) is None,'invalid composition');require(material(b)==M[name] and budget in (10000,20000) and budget==receipt['budget'],'incorrect material/budget')
    require(gid not in gids and seed not in seeds,'duplicate identity');gids.add(gid);seeds.add(seed);k=orbit(b);require(not digest_hit(b,dig),'known protected start');ifdup=k in starts;starts.add(k);stats['duplicate_starts']+=ifdup
    rows=[];n=0; initial=b.copy(); white_attacker=len([p for p in b.piece_map().values() if p.color and p.piece_type!=chess.KING])>len([p for p in b.piece_map().values() if not p.color and p.piece_type!=chess.KING]);
    # Attacker determined by material, not number of pieces (KQKR).
    vals={1:1,2:3,3:3,4:5,5:9,6:0};tot=[sum(vals[p.piece_type] for p in b.piece_map().values() if p.color==c) for c in (False,True)];attacker=(tot[1]>tot[0]) if tot[0]!=tot[1] else None
    for m in g['moves']:
     require(b.outcome(claim_draw=False) is None,'move after terminal');mv=b.parse_uci(m['uci']);nn=m['nodes'];cp=m['cp'];require(type(nn) is int and 0<nn<=budget+max(64,budget//100) and type(cp) is int and abs(cp)<=32000 and type(m['aligned']) is bool and type(m['depth']) is int,'invalid telemetry');n+=nn
     if nn>=budget and m['aligned'] and m['depth']>0 and abs(cp)<4000 and not b.is_check() and not b.is_capture(mv) and mv.promotion is None and b.halfmove_clock<80:
      rows.append((orbit(b),packed(b),cp,b.turn))
     else:stats['ineligible_labels']+=1
     b.push(mv)
    require(n==g['nodes'],'nodes mismatch');ns+=n;rr[g['reason']]+=1;metrics[(budget,name)]['attempts']+=1;metrics[(budget,name)]['nodes']+=n
    o=b.outcome(claim_draw=False)
    if g['reason']!='terminal':require(o is None and g['result'] is None,'wrong nonterminal');continue
    require(o and o.result()==g['result'],'incorrect terminal');games[(budget,name)]+=1;metrics[(budget,name)]['terminal']+=1;metrics[(budget,name)]['plies']+=len(g['moves']);metrics[(budget,name)]['draw' if o.winner is None else 'attacker_win' if attacker is not None and o.winner==attacker else 'other_win']+=1
    if ifdup:continue
    # Thin to max 12 evenly spread per game. Avoid serially correlated duplicated trajectories.
    if len(rows)>12: rows=[rows[i*(len(rows)-1)//11] for i in range(12)]
    split='val' if int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:8],'big')%10==0 else 'train'
    for key,k,cp,white in rows:
     h=int.from_bytes(hashlib.sha256(key).digest()[:8],'little');ix=int(np.searchsorted(dig,np.uint64(h)))
     if ix<len(dig) and int(dig[ix])==h:stats['known_protected_rejected']+=1;continue
     if key in seen:stats['within_target_duplicate']+=1;continue
     if db.execute('SELECT 1 FROM seen WHERE k=?',(key,)).fetchone():stats['general_snapshot_duplicate']+=1;continue
     seen.add(key);stm=int(not white);v=1 if o.winner is None else 2 if o.winner==white else 0;rec=REC.pack(int.from_bytes(k[:8],'little'),k[8:24],cp,v,stm,gid);fname=f'QUARANTINE-targeted-n{budget}-{name}-{split}.btd'
     if fname not in handles:handles[fname]=(out/fname).open('xb')
     handles[fname].write(rec);counts[fname]+=1;metrics[(budget,name)]['accepted']+=1
   require(ns==receipt['totals'].get('nodes',0) and all(v==receipt['totals'].get(k,0) for k,v in rr.items()),'receipt total mismatch');manifests.append({'path':folder.name,'receipt_sha':sha(folder/'receipt.json'),'ledger_sha':sha(ledger)})
 finally:
  for f in handles.values():f.close()
  db.close()
 report=dict(status='VERIFIED_COMPOSED_QUARANTINE_ONLY',scope='No prior game history; known exclusion only; current general dedup snapshot provisional; not for training or delivery',owner=OWNER,stats=dict(stats),total=sum(counts.values()),counts=dict(counts),by_class={f'{k[0]}:{k[1]}':dict(v) for k,v in metrics.items()},files={f.name:sha(f) for f in out.glob('*.btd')},inputs=manifests)
 (out/'verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);p.add_argument('folders',nargs='+');a=p.parse_args();print(json.dumps(verify(Path(a.root).resolve(),[Path(f) for f in a.folders],Path(a.out)),indent=2))
