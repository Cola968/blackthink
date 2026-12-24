#!/usr/bin/env python3
"""Construct a real digest-only exclusion receipt ONLY from independently pinned match files.
Never infer game paths from aggregate logs, never create a gate from missing files."""
import argparse,hashlib,json,pathlib,io,sys
import numpy as np,chess,chess.pgn
PLAN='c6be0824a87ce330dfbd2340c09236c80fa01c8d10c749b7db9a9a062f9ead0d'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def pinned(root,e):
 p=(root/e['file']).resolve();need(p.is_relative_to(root.resolve()) and p.is_file(),'missing or outside source folder');need(sha(p)==e['sha256'],'source hash mismatch '+p.name);return p
def record(b,hm,keys):
 a,s=hm.fen_board(b.board_fen(),'w' if b.turn else 'b')
 v=int(hm.canon_digests(a.reshape(1,64),np.array([s],np.uint8))[0]);keys.add(v)
def parse(p,meta,hm,keys,identities=None):
 games=0
 def identity(record):
  if identities is None:return
  fields=meta.get('identity_fields');need(isinstance(fields,list) and fields,'external game identity fields required')
  v=tuple(str(record[f]) for f in fields);need(v not in identities,'duplicate planned external game identity');identities.add(v)
 if meta['format']=='pgn':
  def walk(node,b):
   record(b,hm,keys)
   for child in node.variations:
    need(child.move in b.legal_moves,'illegal PGN move');b.push(child.move);walk(child,b);b.pop()
  with p.open(encoding='utf-8-sig') as f:
   while True:
    g=chess.pgn.read_game(f)
    if g is None:break
    need(not g.errors and len(list(g.mainline_moves()))>0,'empty or invalid PGN game')
    identity(g.headers);walk(g,g.board());games+=1
 elif meta['format']=='jsonl-uci':
  fields=meta['fields'];need(isinstance(fields['moves'],str) and (fields.get('fen') or fields.get('from_startpos') is True),'explicit game start/moves required')
  for l in p.open():
   row=json.loads(l);identity(row);moves=row[fields['moves']];need(isinstance(moves,list) and len(moves)>0,'missing raw game moves')
   b=chess.Board(row[fields['fen']]) if fields.get('fen') else chess.Board()
   need(b.is_valid(),'invalid start board');record(b,hm,keys)
   if fields.get('opening'):
    op=row[fields['opening']];need(isinstance(op,list),'missing opening moves')
    for s in op:m=chess.Move.from_uci(s);need(m in b.legal_moves,'illegal opening');b.push(m);record(b,hm,keys)
   # Explicit move-list semantics: following from verified current start, not guessed.
   for s in moves:m=chess.Move.from_uci(s);need(m in b.legal_moves,'illegal game move');b.push(m);record(b,hm,keys)
   # If available, explicit legal PV objects must carry their own exact base FEN.
   if fields.get('pvs'):
    for pv in row[fields['pvs']]:
     q=chess.Board(pv['fen']);need(q.is_valid(),'invalid PV base');record(q,hm,keys)
     for s in pv['moves']:m=chess.Move.from_uci(s);need(m in q.legal_moves,'illegal PV');q.push(m);record(q,hm,keys)
   games+=1
 else:raise ValueError('unsupported file schema; no automatic reconstruction')
 need(games==meta['games']>0,'game count does not match pinned source inventory')
 return games
def main():
 a=argparse.ArgumentParser();a.add_argument('--inventory',type=pathlib.Path,required=True);a.add_argument('--inventory-sha',required=True);a.add_argument('--holdout-module',type=pathlib.Path,required=True);a.add_argument('--out',type=pathlib.Path,required=True);z=a.parse_args()
 need(sha(z.inventory)==z.inventory_sha and sha(z.holdout_module)=='b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be','source pin mismatch');sys.path.insert(0,str(z.holdout_module.parent));import holdout_manifest as hm
 need(hm.VERSION=='bt-canon-1','canonical schema')
 root=z.inventory.parent;inv=json.loads(z.inventory.read_text());need(inv['schema']=='GEN17_MATCH_PATH_INVENTORY_V1','inventory schema')
 plan=pinned(root,inv['external_plan']);need(sha(plan)==PLAN,'frozen external plan mismatch')
 need(inv['external_final_complete'] is True and inv['prior_inventory_complete'] is True,'incomplete match path inventory')
 ext=inv['external_sources'];prior=inv['prior_sources'];need(len(prior)==15 and len(set(x['sha256'] for x in prior))==15,'15 distinct prior receipts required')
 sources=ext+prior;need(len({x['file'] for x in sources})==len(sources),'repeated source path')
 keys=set();records=[];actual_identities=set();expected_identities={tuple(str(v) for v in x) for x in inv['external_plan_identities']};need(len(expected_identities)==len(inv['external_plan_identities'])==600,'independently verified frozen plan must specify 600 unique identities')
 for i,meta in enumerate(sources):
  p=pinned(root,meta);before=len(keys);games=parse(p,meta,hm,keys,actual_identities if i<len(ext) else None);records.append({'role':'external' if i<len(ext) else 'prior','source_sha256':sha(p),'games':games,'new_canonical_keys':len(keys)-before})
 need(sum(x['games'] for x in records if x['role']=='external')==600 and actual_identities==expected_identities,'600 planned identities with completed or censored actual played paths required')
 need(len(keys)>0 and not z.out.exists(),'empty or existing output');z.out.mkdir(parents=True)
 d=z.out/'external-and-prior.u64';np.array(sorted(keys),dtype='<u8').tofile(d)
 rec={'schema':'GEN17_MATCH_PATH_EXCLUSION_V1','status':'AVAILABLE_MATCH_PATH_RECEIPT_ONLY','external_calibration_frozen_and_completed_paths_covered':True,'external_games':600,'all_accessible_prior_match_paths_covered':True,'prior_match_sha256s':[x['source_sha256'] for x in records if x['role']=='prior'],'file':d.name,'sha256':sha(d),'count':len(keys),'source_inventory_sha256':z.inventory_sha,'external_plan_sha256':PLAN,'records':records,'research_only':True,'local_holdouts_missing':8,'training_authorized':False}
 r=z.out/'EXTERNAL-EXCLUSION-RECEIPT.json';r.write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n');print(sha(r),len(keys))
if __name__=='__main__':main()
