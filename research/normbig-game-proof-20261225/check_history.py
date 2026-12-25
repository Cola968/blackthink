#!/usr/bin/env python3
"""Read-only normbig historical game binding, full legal replay, game/symmetry overlap and known exclusion check.
Requires existing original game catalog and source-row mapping (not reconstructed or invented), sorted by game_index/ply.
No writes, engine, option changes, raw transfer or training. Even structural success is never training approval.
"""
import argparse,collections,hashlib,itertools,json,pathlib,struct,sys
import numpy as np
import chess
SRC='45d430977ab74d3a3e1e68df19e5b8ba4d849f3adbfdccc83a6ef9c97b7660ad'
OUT='2af91b3f36748e20aa2aaca0a7bcec76c915a01c7e1db71b15eb4a75649a6940'
N=2556279
CATEGORIES=['tierA','tierB','own_static','claude_latest_full_paths','kaggle_external600','kaggle_prior15','owner_sealed600','owner_historic_exclusion','owner_positions512','owner_label_quality','owner_independent_23dec','owner_unused_openings','owner_release_sprt','owner_other_local','crosscloud_membership']
def fail_if(test,msg):
 if not test:raise ValueError(msg)
def sha(f):return hashlib.file_digest(pathlib.Path(f).open('rb'),'sha256').hexdigest()
def lines(f):
 for i,l in enumerate(pathlib.Path(f).open()):
  try:yield json.loads(l)
  except Exception as e:raise ValueError(f'{f} line {i+1}: JSON')from e
def key(b):
 pcs=sorted(b.piece_map().items());nib=bytearray(16)
 for i,(_,p)in enumerate(pcs):
  code=(0 if p.color else 6)+p.piece_type-1;nib[i//2]|=code<<(4*(i%2))
 return struct.pack('<Q',int(b.occupied))+bytes(nib)+bytes([0 if b.turn else 1])
def canonical(b):return hashlib.sha256(min(key(x)for x in (b,b.transform(chess.flip_horizontal),b.mirror(),b.mirror().transform(chess.flip_horizontal)))).digest()
def repkey(b):return (b.board_fen(),b.turn,b.clean_castling_rights(),b.ep_square if b.has_legal_en_passant()else None)
def pathhash(start,moves):return hashlib.sha256((start+'\n'+' '.join(moves)).encode()).hexdigest()
def audit(source,output,binding,rowmap,games,eval_rows,exclusions,expected_source,expected_output,n):
 fail_if(sha(source)==expected_source and sha(output)==expected_output,'source/output SHA mismatch')
 fail_if(source.stat().st_size%32==0 and output.stat().st_size==32*n,'BTDATA1 size')
 r=json.load(binding.open())
 fail_if(r['status']=='STRUCTURAL_ROW_BINDING_ONLY'and r['source_sha256']==expected_source and r['output_sha256']==expected_output and r['verified_output_rows']==n,'binding receipt identity/scope')
 src=np.memmap(source,dtype=np.uint8,mode='r').reshape(-1,32);dst=np.memmap(output,dtype=np.uint8,mode='r').reshape(-1,32)
 order=np.full(n,-1,dtype='<i8');keys=np.zeros(n,dtype='V32');parts=np.zeros(n,dtype=np.uint8);game_seen={};path_seen={};counts=collections.Counter();prev=-1
 # Catalog original provenance must be independently attested; script checks supplied actual bytes and legal replay only.
 cat=iter(lines(games));cur=next(cat,None);last_catalog=-1
 for gi,group in itertools.groupby(lines(rowmap),key=lambda q:int(q['game_index'])):
  fail_if(gi>prev,'rowmap must have contiguous ascending game_index groups');prev=gi
  while cur is not None and int(cur['game_index'])<gi:
   fail_if(int(cur['game_index'])>last_catalog,'game catalog unsorted/duplicate');last_catalog=int(cur['game_index']);cur=next(cat,None)
  fail_if(cur is not None and int(cur['game_index'])==gi and gi>last_catalog,'original game_index missing/unsorted in catalog')
  gid=cur['game_id'];fail_if(gid not in game_seen,'same game_id maps multiple game indices')
  b=chess.Board(cur['start_fen']);fail_if(b.is_valid(),'invalid original start_fen')
  start=b.fen(en_passant='fen');moves=cur['moves'];ph=pathhash(start,moves)
  rs=list(group);fail_if(rs,'empty row group')
  split=rs[0]['split'];fail_if(split in ('train','train_candidate','devval','test'),'invalid split')
  code=1 if split in ('train','train_candidate')else 2 if split=='devval'else 3
  fail_if(all(q['game_id']==gid and q['split']==split for q in rs),'inconsistent identity/split within original game')
  if ph in path_seen:fail_if(path_seen[ph]==code,'duplicate complete path crosses split')
  path_seen[ph]=code;game_seen[gid]=code
  byply=collections.defaultdict(list)
  for q in rs:
   ply=int(q['ply']);fail_if(0<=ply<=len(moves),'ply outside game');byply[ply].append(q)
  seenpos=collections.Counter()
  for ply in range(len(moves)+1):
   rk=repkey(b);seenpos[rk]+=1
   for q in byply.get(ply,[]):
    oi=int(q['output_index']);si=int(q['source_index'])
    fail_if(0<=oi<n and 0<=si<len(src)and order[oi]==-1,'out of range / duplicate output index')
    a=src[si];z=dst[oi]
    fail_if(int.from_bytes(a[28:32].tobytes(),'little')==gi,'BTDATA1 original game_index mismatch')
    fail_if(a[:24].tobytes()+bytes([a[27]])==key(b),'replayed pieces/STM differ from original record')
    fail_if(a[:24].tobytes()==z[:24].tobytes()and a[26:].tobytes()==z[26:].tobytes(),'output immutable bytes differ')
    fail_if(q['fen']==b.fen(en_passant='fen'),'original full 6-field FEN not raw replay-exact (cannot silently replace)')
    order[oi]=si;keys[oi]=np.void(canonical(b));parts[oi]=code
    recon=chess.Board(None);recon.set_piece_map(b.piece_map());recon.turn=b.turn;recon.castling_rights=chess.BB_CORNERS;recon.castling_rights=recon.clean_castling_rights()
    counts['rows']+=1;counts['rows_'+split]+=1
    counts['castling_guess_diff']+=int(recon.castling_rights!=b.castling_rights)
    counts['legal_ep_lost']+=int(b.has_legal_en_passant());counts['halfmove_nonzero']+=int(b.halfmove_clock!=0)
    counts['halfmove_ge50']+=int(b.halfmove_clock>=50);counts['prior_repetition']+=int(seenpos[rk]>=2)
   if ply<len(moves):
    mv=chess.Move.from_uci(moves[ply]);fail_if(mv in b.legal_moves,'illegal move in complete original game');b.push(mv)
  counts['selected_full_games']+=1;last_catalog=gi;cur=next(cat,None)
 fail_if(np.all(order>=0)and counts['rows']==n and len(np.unique(order))==n,'missing or duplicate source/output rows')
 ordered=hashlib.sha256(order.tobytes()).hexdigest();fail_if(ordered==r['retained_source_indices_sha256'],'retained source-index order digest mismatch')
 board_groups={}
 for code in (1,2,3):board_groups[code]=np.unique(keys[parts==code])
 duplicate_within={str(code):int((parts==code).sum()-len(board_groups[code]))for code in (1,2,3)}
 cross={f'{a}-{b}':int(np.intersect1d(board_groups[a],board_groups[b]).size)for a,b in ((1,2),(1,3),(2,3))}
 # External dev/test manifest entries must carry actual original replay path SHA and full board canonical keys,
 # with evidence separately checked by Ram; compare to the selected source game and board identities.
 ev_game=set();ev_path=set();ev_canon=set();eval_counts=collections.Counter()
 for q in lines(eval_rows):
  fail_if(q['split']in ('devval','test'),'frozen eval split invalid')
  fail_if(isinstance(q['game_id'],str)and len(q['game_path_sha256'])==64 and len(q['canonical_sha256'])==64,'frozen eval identity missing')
  ev_game.add(q['game_id']);ev_path.add(q['game_path_sha256']);ev_canon.add(bytes.fromhex(q['canonical_sha256']));eval_counts[q['split']]+=1
 fail_if(eval_counts['devval']>0 and eval_counts['test']>0,'both frozen devval and test actual identities required')
 ev_board=np.array(list(ev_canon),dtype='V32')
 train_eval_game=sum(v==1 and k in ev_game for k,v in game_seen.items());train_eval_path=sum(v==1 and k in ev_path for k,v in path_seen.items());train_eval_board=int(np.intersect1d(board_groups[1],ev_board).size)
 # u64 known exclusions, all manifest hashes and sorted uniqueness verified. No coverage inferred from a category name.
 key64=np.frombuffer(keys.tobytes(),dtype='<u8').reshape(n,4)[:,0].copy()
 manifest=json.load(exclusions.open());seen_names=set();seen_categories=set();list_results=[]
 for entry in manifest:
  name=entry['name'];catname=entry['category'];fail_if(name not in seen_names and catname in CATEGORIES,'duplicate or unknown exclusion name/category')
  seen_names.add(name);seen_categories.add(catname);f=pathlib.Path(entry['path']);fail_if(sha(f)==entry['sha256'],'exclusion SHA mismatch: '+name)
  z=np.fromfile(f,'<u8');fail_if(len(z)==entry['count'] and f.stat().st_size==len(z)*8 and(len(z)==0 or np.all(z[1:]>z[:-1])),'exclusion list size/order/duplicates: '+name)
  if len(z):
   at=np.searchsorted(z,key64);hits=(at<len(z))&(z[np.minimum(at,len(z)-1)]==key64)
  else:hits=np.zeros(n,bool)
  list_results.append(dict(name=name,category=catname,sha256=entry['sha256'],count=len(z),hits_all=int(hits.sum()),hits_train=int((hits&(parts==1)).sum()),hits_devval=int((hits&(parts==2)).sum()),hits_test=int((hits&(parts==3)).sum())))
 missing=sorted(set(CATEGORIES)-seen_categories)
 blocked=bool(sum(duplicate_within.values())or sum(cross.values())or train_eval_game or train_eval_path or train_eval_board or any(z['hits_all']for z in list_results)or missing)
 return dict(status='BLOCK' if blocked else 'ROW_GAME_AND_LIST_STRUCTURE_ONLY_AWAIT_INDEPENDENT_PROVENANCE',training_authorized=False,release_approved=False,source_sha256=expected_source,output_sha256=expected_output,rowmap_sha256=sha(rowmap),games_catalog_sha256=sha(games),binding_receipt_sha256=sha(binding),retained_source_indices_sha256=ordered,all_replayed_rows=n,counts=dict(counts),duplicate_rows_within_split=duplicate_within,canonical_cross_split=cross,complete_path_cross_split=0,original_game_id_cross_split=0,external_eval_manifest_sha256=sha(eval_rows),external_eval_counts=dict(eval_counts),train_vs_external_eval_game_hits=train_eval_game,train_vs_external_eval_complete_path_hits=train_eval_path,train_vs_external_eval_board_hits=train_eval_board,exclusion_lists=list_results,missing_exclusion_categories=missing,historical_producer_verified=False,historical_label_true_state_verified=False,list_category_coverage_independently_verified=False,notes='Supplied original game/index provenance, complete exclusion coverage and historic label producer/node/true-state binding still separate. This cannot prove a reconstructed historical label used exact state or authorize training.')
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('source','output','binding','rowmap','games','eval-rows','exclusions'):p.add_argument('--'+name,required=True,type=pathlib.Path)
 a=p.parse_args();print(json.dumps(audit(a.source,a.output,a.binding,a.rowmap,a.games,a.eval_rows,a.exclusions,SRC,OUT,N),indent=2))
if __name__=='__main__':
 try:main()
 except (KeyError,ValueError,OSError,EOFError)as e:print(json.dumps(dict(status='BLOCK',error=str(e),training_authorized=False,release_approved=False)),file=sys.stderr);sys.exit(2)
