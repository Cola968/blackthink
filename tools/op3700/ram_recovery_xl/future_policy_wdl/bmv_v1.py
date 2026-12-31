"""Strict adapter for Opus BMV8 v1, no training admission or file production."""
import chess,struct,hashlib
CHECK,CAPTURE,PROMO,STALE,FULL,TREE,SAMPLE=1,2,4,8,16,32,64
PROMO_FLAGS={chess.KNIGHT:8,chess.BISHOP:9,chess.ROOK:10,chess.QUEEN:11}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def btd_board_identity(b):
 need(not b.chess960 and b.is_valid(),'valid orthodox position required')
 occ=int(b.occupied).to_bytes(8,'little');pieces=bytearray(16)
 for i,sq in enumerate(chess.scan_forward(b.occupied)):
  p=b.piece_at(sq);v=p.piece_type-1+(0 if p.color else 6);pieces[i//2]|=v<<(4*(i%2))
 return occ+bytes(pieces)
def check_byte(row):
 need(len(row)==32 and row[27] in (0,1),'BTD row length/side');c=(0x5a+row[27])&255
 for x in row[:24]:c=(c*31+x)&255
 return c
def encode(b,m):
 need(m in b.legal_moves,'move not legal in actual full history')
 if m.promotion:fl=PROMO_FLAGS[m.promotion]+(4 if b.is_capture(m) else 0)
 elif b.is_en_passant(m):fl=5
 elif b.is_kingside_castling(m):fl=2
 elif b.is_queenside_castling(m):fl=3
 elif b.is_capture(m):fl=4
 elif b.piece_type_at(m.from_square)==chess.PAWN and abs(m.from_square-m.to_square)==16:fl=1
 else:fl=0
 v=m.from_square|(m.to_square<<6)|(fl<<12);need(v!=0,'reserved null encoding');return v
def decode(b,v):
 need(type(v) is int and 0<=v<=65535,'invalid move encoding')
 if not v:return None
 fl=v>>12;need(fl not in (6,7),'reserved move flag');m=chess.Move(v&63,(v>>6)&63,[chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN][fl&3] if fl>=8 else None)
 need(encode(b,m)==v,'wrong move flag');return m
def make_bmv(row,actual_board,played,best,depth=0,stale=False,natural_automatic=False,tree=False,sample_selected_proven=False):
 # The caller must pass the independently replayed full board and proof of actual applied move,
 # documented completed-search best or None, AND separately verified complete terminal natural status.
 need(row[:24]==btd_board_identity(actual_board) and row[27]==int(not actual_board.turn),'BTD row does not match exact replay board')
 need(type(depth) is int and 0<=depth<=255,'depth out of range')
 need(not tree or played is None,'search tree position not actually played')
 need(not natural_automatic or (row[26] in (0,1,2) and not tree),'natural outcome not eligible')
 need(best is not None or not stale,'unknown best cannot prove stale')
 bv=encode(actual_board,best) if best is not None else 0;pv=encode(actual_board,played) if played is not None else 0
 flags=int(actual_board.is_check())*CHECK+int(best is not None and actual_board.is_capture(best))*CAPTURE+int(best is not None and best.promotion is not None)*PROMO+int(stale)*STALE+int(natural_automatic)*FULL+int(tree)*TREE+int(sample_selected_proven)*SAMPLE
 return struct.pack('<HHBBBB',bv,pv,depth,flags,check_byte(row),1)
def audit_bmv(row,aux,b,*,natural_automatic_proven=False,applied_move_proven=None,sample_selected_proven=False):
 need(len(aux)==8,'BMV exact byte length');best,played,dep,flags,check,ver=struct.unpack('<HHBBBB',aux)
 need(ver==1 and check==check_byte(row) and flags<128,'version/check/unknown flags')
 bv,pv=decode(b,best),decode(b,played)
 need(row[:24]==btd_board_identity(b) and row[27]==int(not b.turn),'BTD board mismatch')
 need(bool(flags&CHECK)==b.is_check(),'check flag')
 need(bool(flags&CAPTURE)==(bv is not None and b.is_capture(bv)) and bool(flags&PROMO)==(bv is not None and bv.promotion is not None),'best move flags')
 need(not flags&FULL or (natural_automatic_proven and row[26] in (0,1,2) and not flags&TREE),'unproved full flag')
 need(not flags&TREE or pv is None,'search position with played move')
 need(bool(flags&SAMPLE)==bool(sample_selected_proven),'no-adjudication selection flag lacks independent proof')
 need(pv==applied_move_proven,'played move lacks exact application proof or mismatches')
 return dict(best=bv.uci() if bv else None,played=pv.uci() if pv else None,depth=dep,flags=flags,policy_training_mask=False,wdl_training_mask=False)
def verify_pair_lengths(btd_bytes,bmv_bytes):
 need(type(btd_bytes) is int and type(bmv_bytes) is int and btd_bytes>=0 and bmv_bytes>=0 and not btd_bytes%32 and not bmv_bytes%8 and btd_bytes//32==bmv_bytes//8,'paired files mismatched/truncated')
 return btd_bytes//32
