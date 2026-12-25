"""Read-only conversion and exact ordered stream hashes from E045. No BTDATA output or training."""
from pathlib import Path
import hashlib,json,collections,sys,numpy as np,chess
P=Path(__file__).resolve().parent;B=P.parents[1];D=P.parent/'true20k-scale';E=P.parent/'state-replacement-small'
sys.path[:0]=[str(B/'gen17-pipeline-audit-20261225/tools'),str(B/'bt-feature-audit/h512-ab-match')]
import nnue_pack as pk
from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
assert sha(D/'FINAL-AUDIT.json')=='d89a0d081a0d9c324b01d5297e48fa77a980c893fab34f316b62fd2f8af9a26c'
audit=json.load((D/'FINAL-AUDIT.json').open());assert not audit['training_authorized'] and audit['target_met']
base=json.load((E/'SPLIT-MANIFEST.json').open());sources={'train':[(E/'train_candidate-TRUE20K-QUARANTINE.jsonl',base['splits']['train_candidate']['split_file_sha256'])]+[(D/r['part']/'TRUE20K-QUARANTINE.jsonl',r['output_sha256'])for r in audit['parts']], 'validation':[(E/'devval-TRUE20K-QUARANTINE.jsonl',base['splits']['devval']['split_file_sha256'])]}
known=json.load((E/'SELECTION.json').open())['known_exclusion_lists'];union=[]
for f,h in known.items():p=B/f;assert sha(p)==h;union.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(union));assert len(union)==13524635
gids=set();keys=set();network=set();result={}
for split,files in sources.items():
 n=clip=0;h=hashlib.sha256();raw=hashlib.sha256();ids=hashlib.sha256();stm=collections.Counter()
 for f,pin in files:
  assert sha(f)==pin
  for line in f.open():
   q=json.loads(line);b=chess.Board(q['true_fen']);g=q['game_id'];k=q['network_symmetry_sha256'];assert g not in gids and k not in keys and digest(b)==k and q['actual_nodes_true']==20000 and not q['training_authorized']
   assert (split=='train'and q['original_split']=='train_candidate')or(split=='validation' and q['original_split']=='devval')
   gids.add(g);keys.add(k);v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v);assert i==len(union)or union[i]!=v
   cp=q['teacher_cp_stm_true'];cap=max(-1000,min(1000,cp));clip+=cap!=cp
   a=pk.pack_board(b,cap,pk.wdl_of(None),int(g.rsplit('-',1)[1]));z=pk.pack_board(b,cp,pk.wdl_of(None),int(g.rsplit('-',1)[1]))
   record=pk.unpack_record(a);assert record['pieces']==b.piece_map() and record['stm']==(0 if b.turn else 1) and record['score_cp']==cap and record['wdl']==255 and record['game_index']==int(g.rsplit('-',1)[1])
   key=pk.network_key(a);assert key not in network;network.add(key)
   h.update(a);raw.update(z);ids.update((g+' '+k+'\n').encode());n+=1;stm[q['stm']]+=1
 result[split]=dict(rows=n,bytes=n*32,hypothetical_clipped_stream_SHA256=h.hexdigest(),hypothetical_raw_stream_SHA256=raw.hexdigest(),ordered_identity_SHA256=ids.hexdigest(),cp_clip_1000_rows=clip,wdl_unknown_rows=n,stm=dict(stm),source_sha256=[x[1]for x in files])
assert result['train']['rows']==100000 and result['validation']['rows']==1024
r=dict(status='TECHNICAL_READ_ONLY_PLAN_NOT_PACK',scope='exact hypothetical BTDATA1 stream/roundtrip on E045 only, does not produce BTDATA files or permit trainer, actual gate required',training_authorized=False,release_approved=False,source_audit_sha256=sha(D/'FINAL-AUDIT.json'),packer_sha256=sha(Path(pk.__file__)),rows=result,canonical_overlap=0,game_overlap=0,packed_network_overlap=0,known_exclusion_hits=0,known_exclusion_keys=len(union),missing_receipts=audit['missing_exclusions'],owner_pilot_instruction='#8073183928',planned_wdl_lambda=0,cp_clip_policy='proposed symmetric ±1000, apply equally to both label arms only after gate; raw hash also reported',production_training_started=False)
(P/'PACK-PLAN.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
