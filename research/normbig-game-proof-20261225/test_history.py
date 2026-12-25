"""Synthetic chess fixtures to verify pure checker; no real normbig or training."""
from pathlib import Path
import tempfile,json,hashlib,struct,copy,numpy as np,chess
from check_history import audit,key,canonical,pathhash,CATEGORIES,sha
def writejsonl(p,rows):p.write_text(''.join(json.dumps(r)+'\n'for r in rows))
with tempfile.TemporaryDirectory()as root:
 P=Path(root);src=P/'source.btd';out=P/'output.btd';binding=P/'binding.json';rowmap=P/'rowmap.jsonl';games=P/'games.jsonl';ev=P/'eval.jsonl';ex=P/'exclusions.json'
 rs=[];gs=[];raw=[];order=[2,0,1]
 examples=[['e2e4','e7e5','g1f3'],['d2d4','d7d5','c2c4'],['g1f3','d7d5','g2g3']]
 for i,moves in enumerate(examples):
  b=chess.Board()
  for m in moves:b.push_uci(m)
  k=key(b);raw.append(k[:24]+struct.pack('<hBBI',100,255,k[24],i))
  gs.append(dict(game_index=i,game_id='g'+str(i),start_fen=chess.Board().fen(),moves=moves))
  rs.append(dict(output_index=order.index(i),source_index=i,game_index=i,game_id='g'+str(i),split='train_candidate',ply=len(moves),fen=b.fen(en_passant='fen')))
 src.write_bytes(b''.join(raw));out.write_bytes(b''.join(raw[i]for i in order))
 writejsonl(rowmap,rs);writejsonl(games,gs)
 binding.write_text(json.dumps(dict(status='STRUCTURAL_ROW_BINDING_ONLY',source_sha256=sha(src),output_sha256=sha(out),verified_output_rows=3,retained_source_indices_sha256=hashlib.sha256(np.array(order,dtype='<i8').tobytes()).hexdigest())))
 b=chess.Board();b.push_uci('a2a3');b2=chess.Board();b2.push_uci('h2h4')
 evalrows=[dict(split='devval',game_id='dev',game_path_sha256=pathhash(chess.Board().fen(),['a2a3']),canonical_sha256=canonical(b).hex()),dict(split='test',game_id='test',game_path_sha256=pathhash(chess.Board().fen(),['h2h4']),canonical_sha256=canonical(b2).hex())]
 writejsonl(ev,evalrows);empty=P/'empty.u64';empty.write_bytes(b'')
 manifest=[dict(name=t,category=t,path=str(empty),sha256=sha(empty),count=0)for t in CATEGORIES];ex.write_text(json.dumps(manifest))
 def run():return audit(src,out,binding,rowmap,games,ev,ex,sha(src),sha(out),3)
 def reject(f):
  try:f()
  except ValueError:return
  raise AssertionError('unsafe case accepted')
 z=run();assert z['status']=='ROW_GAME_AND_LIST_STRUCTURE_ONLY_AWAIT_INDEPENDENT_PROVENANCE'and z['all_replayed_rows']==3 and not z['training_authorized']
 # Empty synthetic lists never establish actual coverage; helper must not authorize even all category names.
 ex.write_text(json.dumps(manifest[:-1]));assert run()['status']=='BLOCK'
 ex.write_text(json.dumps(manifest))
 a=copy.deepcopy(rs);a[0]['fen']=a[0]['fen'].replace(' 1 2',' 0 2');assert a[0]['fen']!=rs[0]['fen'];writejsonl(rowmap,a);reject(run);writejsonl(rowmap,rs)
 a=copy.deepcopy(rs);a[1]['output_index']=a[0]['output_index'];writejsonl(rowmap,a);reject(run);writejsonl(rowmap,rs)
 a=copy.deepcopy(rs);a[0]['source_index']=1;writejsonl(rowmap,a);reject(run);writejsonl(rowmap,rs)
 a=copy.deepcopy(gs);a[0]['moves'].append('a1a8');writejsonl(games,a);reject(run);writejsonl(games,gs)
 writejsonl(ev,evalrows[:1]);reject(run);writejsonl(ev,evalrows)
 a=copy.deepcopy(evalrows);a[0]['game_id']='g0';writejsonl(ev,a);assert run()['status']=='BLOCK';writejsonl(ev,evalrows)
 b=chess.Board()
 for m in examples[0]:b.push_uci(m)
 hit=P/'hit.u64';np.array([int.from_bytes(canonical(b)[:8],'little')],dtype='<u8').tofile(hit)
 a=copy.deepcopy(manifest);a[0].update(path=str(hit),sha256=sha(hit),count=1);ex.write_text(json.dumps(a));assert run()['status']=='BLOCK'
 print('PASS: structural-only positive plus 8 missing/bad/mismatch/overlap rejection cases. No training.')
