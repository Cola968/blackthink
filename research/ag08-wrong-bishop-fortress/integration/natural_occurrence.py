"""Read-only descriptive replay of frozen real PGNs; no training, Elo or search.
Require exact PGN SHA. Do not mix technical five-man starts into the denominator.
Run only after lease/review. Start-FEN histories before PGN are not reconstructed.
"""
import argparse, chess, chess.pgn, hashlib, json, pathlib

def fortress(b):
    if len(b.piece_map())!=4 or b.castling_rights or b.ep_square is not None:return False
    for strong in (chess.WHITE,chess.BLACK):
        p=list(b.pieces(chess.PAWN,strong)); bishop=list(b.pieces(chess.BISHOP,strong))
        if len(p)!=1 or len(bishop)!=1:continue
        f,r=chess.square_file(p[0]),chess.square_rank(p[0]);c=chess.square(f,7 if strong else 0)
        parity=lambda q:(chess.square_file(q)+chess.square_rank(q))%2
        return f in(0,7) and r in range(1,7) and parity(bishop[0])!=parity(c) and chess.square_distance(b.king(not strong),c)<=1
    return False

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--pgn',type=pathlib.Path,required=True);ap.add_argument('--sha256',required=True);ap.add_argument('--max-games',type=int,required=True);a=ap.parse_args()
    assert 1<=a.max_games<=4096 and a.pgn.is_file() and not a.pgn.is_symlink() and a.pgn.stat().st_size<=64*1024**2
    sha=hashlib.sha256(a.pgn.read_bytes()).hexdigest();assert sha==a.sha256
    seen=set();rows=[];summary=dict(read=0,duplicate=0,excluded_technical_start=0,games=0,completed=0,censored=0,legal_plies=0,matching_positions=0,games_with_hit=0,games_first_hit_after_capture_from_more_pieces=0)
    with a.pgn.open() as f:
      for _ in range(a.max_games):
        g=chess.pgn.read_game(f)
        if g is None:break
        summary['read']+=1;assert not g.errors,g.errors
        b=g.board();assert b.is_valid()
        seq=list(g.mainline_moves());identity=hashlib.sha256((b.fen()+' '+' '.join(m.uci()for m in seq)).encode()).hexdigest()
        if identity in seen:summary['duplicate']+=1;continue
        seen.add(identity)
        if len(b.piece_map())<12:summary['excluded_technical_start']+=1;continue
        assert not fortress(b)
        summary['games']+=1
        result=g.headers.get('Result','*');assert result in ('*','1-0','0-1','1/2-1/2')
        summary['censored' if result=='*' else 'completed']+=1
        first=None
        for i,m in enumerate(seq,1):
          assert m in b.legal_moves,(identity,i,m.uci())
          prev_count=len(b.piece_map());cap=b.is_capture(m);b.push(m);summary['legal_plies']+=1
          if fortress(b):
            summary['matching_positions']+=1
            if first is None:first=dict(ply=i,after_capture_from_more_pieces=cap and prev_count>4)
        if first is not None:
          summary['games_with_hit']+=1;summary['games_first_hit_after_capture_from_more_pieces']+=first['after_capture_from_more_pieces']
          rows.append(dict(game_identity=identity,**first))
    print(json.dumps(dict(scope='descriptive actual PGN path frequency, not search-node activation or Elo',pgn_sha256=sha,requested_cap=a.max_games,summary=summary,first_hits=rows),sort_keys=True))
if __name__=='__main__':main()
