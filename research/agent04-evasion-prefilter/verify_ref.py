#!/usr/bin/env python3
"""Independent python-chess legal-set check; no data read other than synthetic transcript."""
import sys
import chess
rows=count=checks=0
for line in open(sys.argv[1]):
    fen,key,check,first,*others=line.rstrip('\n').split('|')
    b=chess.Board(fen)
    assert b.is_valid(), (fen,b.status())
    assert b.is_check()==bool(int(check))
    known,exist,g,t=first.split(':'); assert known=='-1'
    def decode(s):
        ret=[]
        for x in s.split(','):
            if not x:continue
            v=int(x); fl=v>>12; ret.append(chess.Move(v&63,(v>>6)&63,promotion=(2+(fl&3)) if fl>=8 else None))
        assert len(ret)==len(set(ret))
        return set(ret)
    actual=decode(g); tactical=decode(t); legal=set(b.legal_moves)
    assert actual==legal,(fen,actual^legal)
    assert tactical=={m for m in legal if b.is_capture(m) or m.promotion},fen
    assert bool(int(exist))==bool(legal)
    rows+=1; count+=len(legal); checks+=b.is_check()
print('Independent python-chess parity:',rows,'positions;',count,'legal successor moves;',checks,'in check')
