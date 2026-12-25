import chess,chess.engine,pathlib,hashlib,json
P=pathlib.Path('.').resolve();B=P.parents[1];old=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13';table=P.parent/'kbnk-conversion/TABLE.i16';fn=P/'bad-sha-table.i16'
a=bytearray(table.read_bytes());a[0]^=1;fn.write_bytes(a);assert fn.stat().st_size==table.stat().st_size
fen='2k4B/8/8/8/6N1/8/3K4/8 w - - 0 1';b=chess.Board(fen)
checks=[]
with chess.engine.SimpleEngine.popen_uci(str(P/'build/blackthink')) as e:
 e.configure({'EvalFile':str(old/'blackthink.bnn'),'KbnkRootFile':str(fn)})
 z=e.play(b,chess.engine.Limit(time=.02),info=chess.engine.INFO_ALL);assert 'KBNKRoot self-generated' not in z.info.get('string','') and z.move in b.legal_moves;checks.append('same-length corrupted SHA fallback')
 e.configure({'KbnkRootFile':str(table)})
 z=e.play(b,chess.engine.Limit(time=.02,depth=2),info=chess.engine.INFO_ALL);assert 'KBNKRoot self-generated' not in z.info.get('string','');checks.append('explicit depth fallback')
 m=next(iter(b.legal_moves));z=e.play(b,chess.engine.Limit(time=.02),root_moves=[m],info=chess.engine.INFO_ALL);assert z.move==m and 'KBNKRoot self-generated' not in z.info.get('string','');checks.append('explicit searchmoves respected')
 x=chess.Board(fen);x.halfmove_clock=48;z=e.play(x,chess.engine.Limit(time=.02),info=chess.engine.INFO_ALL);assert 'KBNKRoot self-generated' not in z.info.get('string','');checks.append('insufficient rule50 distance fallback')
 z=e.play(chess.Board(),chess.engine.Limit(time=.02),info=chess.engine.INFO_ALL);assert 'KBNKRoot self-generated' not in z.info.get('string','');checks.append('other material fallback')
 e.configure({'KbnkRootFile':'<empty>'});z=e.play(b,chess.engine.Limit(time=.02),info=chess.engine.INFO_ALL);assert 'KBNKRoot self-generated' not in z.info.get('string','');checks.append('explicit unload fallback')
fn.unlink()
P.joinpath('GUARD-UCI.json').write_text(json.dumps({'passed':checks,'table_sha256':hashlib.sha256(table.read_bytes()).hexdigest()},indent=2)+'\n');print(checks)
