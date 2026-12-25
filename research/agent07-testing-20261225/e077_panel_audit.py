#!/usr/bin/env python3
"""Independent E077 panel/job audit: only atomic final manifests, never RAW or pending."""
import hashlib,json,collections,sys,ast,os
from pathlib import Path
import chess
B=Path.cwd();D=B/'day25-expansion';O=D/'agent05-fresh-source-small';G=D/'agent05-source-driver/fresh_source_small.py'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'))
from opening_keys import digest
RUN='AG07-E077-PANEL-AUDIT-20261225T1958Z'
PIN='f6930115253d74925a74f61b3740077c66010b1b66cb7ae1fd12778ee4c44335'
def sha(f):
 with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def ck(v,s):
 if not v:raise ValueError(s)
def rows(p):
 with p.open() as f:
  for l in f:yield json.loads(l)
def unpack(q,strict=True):
 b=chess.Board();ks=[];ms=q['moves_uci'];ck(len(ms)==12,'opening length')
 for i,u in enumerate(ms,1):
  m=chess.Move.from_uci(u);ck(m in b.legal_moves,'illegal');b.push(m)
  if i>=10:ks.append(digest(b))
 ck(not b.is_game_over() and not b.is_check(),'terminal/check opening')
 if strict:ck(len(set(ks))==3,'intra-opening suffix duplicate')
 return b,ks
def main():
 ck(sha(G)==PIN,'pinned driver changed')
 tree=ast.parse(G.read_text());pins={}
 for node in tree.body:
  if isinstance(node,ast.Assign) and any(isinstance(v,ast.Name) and v.id=='PINS' for v in node.targets):pins.update(ast.literal_eval(node.value))
  if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Attribute) and isinstance(node.value.func.value,ast.Name) and node.value.func.value.id=='PINS' and node.value.func.attr=='update':pins.update(ast.literal_eval(node.value.args[0]))
 ck(len(pins)==16,'driver pin extraction')
 r={'run':RUN,'driver_sha256':PIN,'driver_pins':len(pins),'mode':'read only; no RAW, no labels, no games, no training or release'}
 final=[O/n for n in ('CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl')]
 if not all(p.is_file() for p in final):
  r.update(status='WAIT_FINAL_ATOMIC_MANIFESTS',present=[p.name for p in final if p.is_file()]);print(json.dumps(r));return
 ck(not any(p.is_symlink() for p in final),'symlink final file')
 c=json.loads(final[0].read_text())
 ck(c['self_sha256']==PIN and c['source_only'] is True and not c['training_authorized'] and not c['labels_authorized'] and not c['historical_clearance'],'source/permission contract')
 ck(c['run']=='AG05-FRESH-SOURCE-20261225T2002Z' and c['seed']==2600250000 and c['attempts']==6000 and c['train']==4000 and c['dev']==1000 and c['lease'],'source contract scope')
 ck(c['pins']==pins,'contract differs from driver pins')
 ck(sha(final[1])==c['holdout_sha256'],'holdout hash mismatch')
 old=D/'fresh-pilot';plan=json.loads((old/'OPENINGS-PLAN.json').read_text())
 ck(sha(old/'OPENINGS-PLAN.json')=='bcbea47675f605e7c79260440dfcd6d09643a83d6442d60c5280334a9b372d9b','old plan hash')
 ck(sha(old/'produce.py')==c['source_sha256']=='292c52f28f69bfc9682ecb4d0fe5e913575110a7d0d0dd8395de1b722993803b','source producer hash')
 refs=c['exclusions']['refs'];expected={**pins,**plan['known_lists'],**plan['prior_source_hashes']}
 ck(all(refs.get(k)==v for k,v in expected.items()),'contract missing baseline pinned refs')
 ck(c['exclusions']['known_union']==plan['known_digest_union_keys'] and c['exclusions']['missing']==plan['missing'],'known union/missing mismatch')
 for k,v in pins.items():ck(sha(B/k)==v,'driver explicit pin mismatch '+k)
 # Bound independent old-match hash checks and old technical panel membership: not the large raw datasets.
 newpgn=sorted(p for d in (old,D/'current-wide-v3/real-pilot',D/'current-wide-v3/active-width-lr') for p in d.rglob('*.pgn'));oldkeys=set()
 for p in newpgn:ck(refs.get(str(p.relative_to(B)))==sha(p),'actual E050/51/58/62/66 PGN SHA mismatch')
 panel_count=0
 for d in (old,D/'current-wide-v3/real-pilot',D/'current-wide-v3/active-width-lr',D/'true20k-pilot-preflight'):
  for p in sorted(d.glob('*-openings.jsonl')):
   ck(refs.get(str(p.relative_to(B)))==sha(p),'old reserve panel hash mismatch')
   for q in rows(p):oldkeys.update(q['suffix_keys'])
   panel_count+=1
 hk={};armkeys=collections.defaultdict(set);idx=collections.defaultdict(list);hist=set()
 for q in rows(final[1]):
  b,ks=unpack(q);arm=q['arm'];idx[arm].append(q['index'])
  ck(q['suffix_keys']==ks and q['opening_key']==ks[-1] and q['fen']==b.fen(en_passant='fen'),'holdout manifest state mismatch')
  ck(not set(ks)&set(hk),'holdout suffix collision');ck(not set(ks)&oldkeys,'old reserved test panel overlap')
  ck(tuple(q['moves_uci']) not in hist,'holdout exact history duplication');hist.add(tuple(q['moves_uci']))
  for k in ks:hk[k]=(arm,q['index'])
  armkeys[arm].update(ks)
 ck(dict(idx)=={'node':list(range(128)),'time':list(range(256))} and len(hk)==1152,'holdout counts/ids')
 ck(not armkeys['node']&armkeys['time'],'node/time overlap')
 ids=[];ends=set();paths=set();source_hits=collections.Counter();hit_jobs=[];old_hits=collections.Counter();source_suffixes=set();cross=0
 for q in rows(final[2]):
  b,ks=unpack(q,False);ids.append(q['index']);ck(q['opening_key']==ks[-1] and ks[-1] not in ends,'source endpoint collision/mismatch')
  ends.add(ks[-1]);m=tuple(q['moves_uci']);ck(m not in paths and m not in hist,'duplicate source history');paths.add(m)
  for ply,k in zip((10,11,12),ks):
   if k in hk:source_hits[(ply,hk[k][0])]+=1;hit_jobs.append({'source_index':q['index'],'ply':ply,'holdout_arm':hk[k][0]})
   if k in oldkeys:old_hits[ply]+=1
   if k in source_suffixes:cross+=1
   source_suffixes.add(k)
 ck(ids==list(range(c['seed'],c['seed']+c['attempts'])),'jobs index contract')
 ck(not (ends&set(hk)) and not ends&oldkeys,'source endpoint overlap')
 r.update(status='HOLDOUT_PANEL_PASS_AND_SOURCE_SUFFIX_'+('OVERLAP' if source_hits else 'DISJOINT'),holdout_hash=sha(final[1]),contract_hash=sha(final[0]),jobs_hash=sha(final[2]),holdout_counts={k:len(v) for k,v in idx.items()},holdout_suffix_unique=len(hk),actual_source_jobs=len(ids),unique_source_endpoints=len(ends),unique_source_histories=len(paths),new_holdout_source_hits={f'ply{p}/{a}':n for (p,a),n in source_hits.items()},source_jobs_requiring_whole_game_exclusion=hit_jobs,prior_reserve_source_hits=dict(old_hits),source_internal_suffix_repeat_occurrences=cross,explicit_pins_verified=len(pins),recent_actual_pgn_hashes_verified=len(newpgn),old_reserved_panel_hashes_verified=panel_count,prior_reserve_unique_keys=len(oldkeys),reference_entries=len(refs),known_union_receipt=c['exclusions']['known_union'],historical_gaps=c['exclusions']['missing'],known_union_not_reread=True,research_only=True)
 print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
