"""Actual TRUE20K 100k quality characterization; no new search, label, model, fit, training, or transfer."""
from pathlib import Path
import collections,json,hashlib,sys,numpy as np,chess,concurrent.futures,os,time
P=Path(__file__).resolve().parent;B=P.parents[1];D=P.parent/'true20k-scale';E=P.parent/'state-replacement-small';S=B/'gen17-night'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n'
assert sha(D/'FINAL-AUDIT.json')=='d89a0d081a0d9c324b01d5297e48fa77a980c893fab34f316b62fd2f8af9a26c'
audit=json.load((D/'FINAL-AUDIT.json').open());assert audit['target_met'] and not audit['training_authorized']
base_receipt=json.load((P.parent/'state-replacement-receipt/PART-RECEIPTS.json').open());assert sha(P.parent/'state-replacement-receipt/PART-RECEIPTS.json')=='9dd8211dab1dd289b2de1f292eb844bb121a16d42e262f869dc4a65642100d27'
def rows(part):
 if part=='E036':
  path=E/'train_candidate-TRUE20K-QUARANTINE.jsonl';assert sha(path)=='3a192b88792a4795aad840662442e716578d8b82f8d05ee1eb4b9bb85930b7e9'
  lookup={r['pilot_id']:r for r in map(json.loads,(P.parent/'state-replacement-receipt/SOURCE-INDEX-LOCAL.jsonl').open())}
  data=[dict(r,source_row_index=lookup[r['id']]['source_row_index'],source_row_sha256=lookup[r['id']]['source_row_sha256'])for r in map(json.loads,path.open())];assert len(data)==8192
 else:
  pp=D/part;path=pp/'TRUE20K-QUARANTINE.jsonl';rec=next(r for r in audit['parts']if r['part']==part);assert sha(path)==rec['output_sha256'];data=list(map(json.loads,path.open()));assert len(data)==rec['accepted']
 by=collections.defaultdict(dict)
 for r in data:assert r['source_row_index'] not in by[r['source_shard']];by[r['source_shard']][r['source_row_index']]=r
 results=[]
 for shard,ix in by.items():
  seen=0
  for i,l in enumerate((S/shard/'retained.jsonl').open()):
   if i not in ix:continue
   r=ix[i];q=json.loads(l);assert hashlib.sha256(l.encode()).hexdigest()==r['source_row_sha256'] and r['game_id']==q['game_id']and r['network_symmetry_sha256']==q['network_symmetry_sha256'] and r['original_split']==q['split']=='train_candidate'
   b=chess.Board()
   for u in r['history_moves']:
    m=chess.Move.from_uci(u);assert b.is_legal(m);b.push(m)
   assert b.fen(en_passant='fen')==r['true_fen']
   recon=chess.Board(r['reconstructed_fen']);legal={x.uci()for x in b.legal_moves};rlegal={x.uci()for x in recon.legal_moves}
   assert r['teacher_bestmove_true']in legal and r['actual_nodes_true']==20000 and not r['training_authorized']
   cp=int(r['teacher_cp_stm_true']);old=int(q['teacher_cp_stm']);stm=r['stm'];actual_result=q['game_result_white']
   result=0.5 if actual_result=='1/2-1/2'else float((actual_result=='1-0')==(stm=='white'))
   flags=dict(castle_recon_diff=b.castling_rights!=recon.castling_rights,legal_ep=b.has_legal_en_passant(),halfmove_ge50=b.halfmove_clock>=50,halfmove_ge80=b.halfmove_clock>=80,repetition2=b.is_repetition(2),legal_set_diff=legal!=rlegal,true_best_illegal_recon=r['teacher_bestmove_true']not in rlegal)
   results.append(dict(cp=cp,old=old,source_old_nodes=q['actual_nodes'],source_old_best_same=q['bestmove']==r['teacher_bestmove_true'],phase=r['phase'],stm=stm,halfmove=b.halfmove_clock,ply=r['ply'],outcome_stm=result,flags=flags,pieces=len(b.piece_map()),legal_moves=len(legal),source_shard=shard,old_label_legal_true=q['bestmove']in legal));seen+=1
  assert seen==len(ix)
 print(part,len(results),flush=True);return results
def stat(rs):
 if not rs:return {'n':0}
 cp=np.array([r['cp']for r in rs]);o=np.array([r['old']for r in rs]);delta=cp-o;ab=abs(cp);y=np.array([r['outcome_stm']for r in rs])
 return dict(n=len(rs),cp_quantiles={str(q):float(np.quantile(cp,q))for q in (0,.01,.05,.1,.25,.5,.75,.9,.95,.99,1)},abs_cp_lt100=int((ab<100).sum()),abs_cp_ge300=int((ab>=300).sum()),abs_cp_ge500=int((ab>=500).sum()),abs_cp_ge800=int((ab>=800).sum()),abs_cp_gt1000=int((ab>1000).sum()),cp_sign_counts={'negative':int((cp<0).sum()),'positive':int((cp>0).sum()),'zero':int((cp==0).sum())},old_source_diff_mae=float(np.mean(abs(delta))),old_source_ge50=int((abs(delta)>=50).sum()),old_source_ge100=int((abs(delta)>=100).sum()),old_source_best_same=sum(r['source_old_best_same']for r in rs),old_source_best_illegal_true=sum(not r['old_label_legal_true']for r in rs),nonzero_old_true_sign_disagree=int(((cp*o)<0).sum()),nonzero_both=int(((cp!=0)&(o!=0)).sum()),weak_selfplay_game_wdl_counts={'loss':int((y==0).sum()),'draw':int((y==.5).sum()),'win':int((y==1).sum())},weak_game_wdl_sign_opposite_decisive=int((((y==0)&(cp>0))|((y==1)&(cp<0))).sum()),mean_ply=float(np.mean([r['ply']for r in rs])),mean_halfmove=float(np.mean([r['halfmove']for r in rs])),mean_legal_moves=float(np.mean([r['legal_moves']for r in rs])))
if __name__=='__main__':
 t=time.monotonic();parts=['E036']+[r['part']for r in audit['parts']]
 with concurrent.futures.ProcessPoolExecutor(max_workers=6)as x:ret=list(x.map(rows,parts))
 rs=[r for p in ret for r in p];assert len(rs)==100000
 groups={'all':rs,'existing_E036':ret[0],'new_only':[r for p in ret[1:]for r in p]}
 for phase in ('opening','middlegame','endgame'):groups[phase]=[r for r in rs if r['phase']==phase]
 for stm in ('white','black'):groups[stm]=[r for r in rs if r['stm']==stm]
 for flag in rs[0]['flags']:
  groups[flag]=[r for r in rs if r['flags'][flag]]
 groups['any_context_recon_diff']=[r for r in rs if r['flags']['castle_recon_diff']or r['flags']['legal_ep']or r['halfmove']>0 or r['flags']['repetition2']]
 groups['no_context_recon_diff']=[r for r in rs if not(r['flags']['castle_recon_diff']or r['flags']['legal_ep']or r['halfmove']>0 or r['flags']['repetition2'])]
 report=dict(scope='Actual existing final 100k selected cohort, full history replay, no extra labels or search; phase/STM stratified not population prevalence; source prior 40k labels are diagnostic comparator only, not training targets or ground truth; weak selfplay game WDL not oracle',training_authorized=False,release_approved=False,source_audit_sha256=sha(D/'FINAL-AUDIT.json'),rows=len(rs),source_old_requested_actual_nodes=dict(collections.Counter(str(r['source_old_nodes'])for r in rs)),groups={k:stat(v)for k,v in groups.items()},context_flags={k:sum(r['flags'][k]for r in rs)for k in rs[0]['flags']},halfmove_bins=dict(collections.Counter(str(min(r['halfmove']//10*10,100))for r in rs)),material_piece_counts=dict(collections.Counter(str(r['pieces'])for r in rs)),source_shards=len({r['source_shard']for r in rs}),wall_s=time.monotonic()-t)
 (P/'REPORT.json').write_text(js(report));print('final',report['rows'],report['context_flags'],report['groups']['all'],flush=True)
