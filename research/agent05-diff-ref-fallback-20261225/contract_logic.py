"""Pure, read-only contract helpers; no source/label generation or execution entrypoint.
All non-synthetic use requires independently reviewed exact legal source histories,
actual terminal receipts, and an exclusive coordinator lease. No authorization implied.
"""
from collections import Counter
import hashlib
import json
import re

SEED=2600650000
ATTEMPTS=6000
RUN='AG05-V3-DIFF-FRESH-DEVREF-20261225'
BUDGETS=(20000,40000,200000)
QUOTAS={(phase,stm):192 if phase=='middlegame' else 96 for phase in ('opening','middlegame','endgame') for stm in ('white','black')}
SOURCE_CAP=24*2**20
# More restrictive actual output limit; unchanged label_v3 64MiB free-space check also applies.
REFERENCE_LABEL_CAP=8*2**20
LABEL_PREFLIGHT_CAP=64*2**20
POST_ARTIFACT_TRAIN_FLOOR=3017867264
ARTIFACT_CUSHION=16*2**20
ROW_FIELDS={'id','index','ply','phase','stm','canonical_sha256','history_sha256','game_sha256','game_moves_sha256'}
HASH_FIELDS=ROW_FIELDS-{'index','ply','phase','stm'}
LABEL_FIELDS={'id','ordinal','actual_nodes','depth','raw_cp','bestmove','search_ns','legal_move'}

def need(ok,why):
 if not ok: raise ValueError(why)
def sha_tuple(values): return hashlib.sha256(json.dumps(values,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def storage(total,free):
 floor=max(2**31,(total+9)//10);reserve=640*2**20;margin=16*2**20;base=floor+reserve+margin
 # Preserve original source full 2-arm reserve formula: train=0, dev=768.
 full=(sum(QUOTAS.values())+2*4096)*8192+16*2**20
 req_source=base+max(SOURCE_CAP, full)
 req_labels=base+LABEL_PREFLIGHT_CAP
 req_training=POST_ARTIFACT_TRAIN_FLOOR+SOURCE_CAP+REFERENCE_LABEL_CAP+ARTIFACT_CUSHION
 before=max(req_source,req_labels+SOURCE_CAP,req_training)
 return dict(total=total,free=free,floor=floor,reserve=reserve,margin=margin,source_cap=SOURCE_CAP,label_actual_cap=REFERENCE_LABEL_CAP,label_preflight_cap=LABEL_PREFLIGHT_CAP,source_full_reserve=full,source_required=req_source,label_preflight_required=req_labels,post_artifact_training_floor=POST_ARTIFACT_TRAIN_FLOOR,artifact_cushion=ARTIFACT_CUSHION,before_source_to_preserve_train=before,source_ok=free>=req_source,full_path_to_training_ok=free>=before)

def freeze(rows,quotas=QUOTAS):
 """Deterministic score-blind quota freeze; fail closed on any shortage.
    Caller must project only independently replayed eligible source rows. Whole moves
    sha (not raw receipt hash) binds score-blind ranking, raw hash/id retained for provenance.
    Synthetic tests may supply small quotas; production review must pin QUOTAS exactly.
    """
 need(all(c in QUOTAS and type(v)is int and v>0 for c,v in quotas.items()),'quota schema')
 seen_id=set();seen_ply=set();by_game={};by_raw={};ordered=[]
 for r in rows:
  need(set(r)==ROW_FIELDS and all(isinstance(r[k],str) and re.fullmatch('[0-9a-f]{64}',r[k]) for k in HASH_FIELDS),'projection only; no scores')
  need(type(r['index'])is int and SEED<=r['index']<SEED+ATTEMPTS and type(r['ply'])is int and 16<=r['ply']<300 and (r['ply']-16)%3==0,'seed/eligible sample schedule')
  need((r['phase'],r['stm'])in QUOTAS,'phase/STM')
  need(r['id'] not in seen_id and (r['index'],r['ply'])not in seen_ply,'duplicate source row')
  seen_id.add(r['id']);seen_ply.add((r['index'],r['ply']))
  pair=(r['game_sha256'],r['game_moves_sha256']);need(by_game.setdefault(r['index'],pair)==pair,'game binding changed');need(by_raw.setdefault(r['game_sha256'],r['index'])==r['index'],'raw game hash maps to distinct numeric game indices')
  # Deliberately exclude raw game SHA and source ID (the raw game receipt carries scout telemetry).
  rank=sha_tuple([RUN,r['game_moves_sha256'],r['history_sha256'],r['canonical_sha256'],r['index'],r['ply']])
  ordered.append((rank,r['index'],r['ply'],r))
 used_canon=set();used_games=set();used_paths=set();cells=Counter();out=[]
 for _,_,_,r in sorted(ordered,key=lambda x:x[:3]):
  cell=r['phase'],r['stm'];idx=r['index'];k=r['canonical_sha256'];path=r['game_moves_sha256']
  if cells[cell]>=quotas.get(cell,0) or idx in used_games or path in used_paths or k in used_canon:continue
  cells[cell]+=1;used_canon.add(k);used_games.add(idx);used_paths.add(path);out.append(r)
 need(dict(cells)==quotas and len(out)==sum(quotas.values()),'fixed representative quota shortage: stop; no replacement profile')
 return out

def common_partition(frozen,tables):
 """Only a complete three-budget frozen ordinal matrix may enter explicit common filter.
    Actual telemetry/legal-move proof still independently verified by AG07. This helper
    checks schema/accounting; it does not search or prove a caller-supplied legal flag.
    Synthetic tests may use tiny minimum; production must pin >=512 and exactly 768 requests.
    """
 need(set(tables)==set(BUDGETS),'three exact budget arms required')
 ids=[r['id'] for r in frozen];need(len(set(ids))==len(ids),'frozen ID duplicate')
 accepted=set(ids);excluded={}
 for n in BUDGETS:
  arm=tables[n];need(len(arm)==len(ids),'all frozen rows requested even after earlier rejection');bad=Counter()
  for i,(ident,r) in enumerate(zip(ids,arm)):
   need(set(r)==LABEL_FIELDS and r['id']==ident and type(r['ordinal'])is int and r['ordinal']==i,'same frozen ordinal order')
   need(type(r['actual_nodes'])is int and 0<r['actual_nodes']<=n and type(r['depth'])is int and r['depth']>=0 and type(r['raw_cp'])is int and type(r['search_ns'])is int and r['search_ns']>=0,'actual label telemetry budget')
   need(r['legal_move']is True and isinstance(r['bestmove'],str) and re.fullmatch('[a-h][1-8][a-h][1-8][qrbn]?',r['bestmove']),'legal move required')
   if r['actual_nodes']!=n or r['depth']<2:accepted.discard(ident);bad['nonexact_or_depth']+=1
   elif abs(r['raw_cp'])>=31872:accepted.discard(ident);bad['mate']+=1
  excluded[str(n)]=dict(bad)
 return [ident for ident in ids if ident in accepted],excluded

def common(frozen,tables,minimum=512):
 need(type(minimum)is int and minimum>0,'common minimum')
 out,_=common_partition(frozen,tables)
 need(len(out)>=minimum,'common exact nonmate >=512 fail; no extension')
 return out

def metric_compatibility(common_ids,tables):
 # AG01 predeclared bound; do not remove or resample these retained nonmate rows.
 keep=set(common_ids);incompatible=[r['id']for r in tables[200000]if r['id']in keep and abs(r['raw_cp'])>=30000]
 return dict(metric_compatibility_pass=not incompatible,retained_200k_abs_ge30000=len(incompatible),incompatible_ids_sha256=sha_tuple(incompatible))
