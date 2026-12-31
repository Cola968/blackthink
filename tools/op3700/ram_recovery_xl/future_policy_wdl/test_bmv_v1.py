import chess,struct
from bmv_v1 import *
def row(b,w=2):return btd_board_identity(b)+struct.pack('<hBBI',37,w,int(not b.turn),3)
def reject(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('unexpected acceptance')
fixtures=[(chess.Board(),'e2e4',1),(chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'),'e1g1',2),(chess.Board('r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1'),'e8c8',3),(chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1'),'e5d6',5),(chess.Board('4k3/P7/8/8/8/8/7p/4K3 w - - 0 1'),'a7a8n',8),(chess.Board('1r2k3/P7/8/8/8/8/7p/4K3 w - - 0 1'),'a7b8q',15)]
for b,u,f in fixtures:
 m=chess.Move.from_uci(u);assert encode(b,m)>>12==f;assert decode(b,encode(b,m))==m;r=row(b);a=make_bmv(r,b,m,m,5,natural_automatic=True);x=audit_bmv(r,a,b,natural_automatic_proven=True,applied_move_proven=m);assert x['best']==u and not x['policy_training_mask'] and not x['wdl_training_mask']
b=chess.Board();m=chess.Move.from_uci('e2e4');r=row(b);a=make_bmv(r,b,m,None);assert audit_bmv(r,a,b,applied_move_proven=m)['best'] is None
assert audit_bmv(r,make_bmv(r,b,None,m),b)['played'] is None
reject(lambda:audit_bmv(r,a,b,applied_move_proven=None));reject(lambda:make_bmv(row(b,33),b,m,m,natural_automatic=True));reject(lambda:make_bmv(row(b,255),b,m,m,natural_automatic=True));reject(lambda:make_bmv(r,b,m,m,tree=True));reject(lambda:audit_bmv(r,a[:-1],b));reject(lambda:audit_bmv(r,a[:-1]+b'\x02',b,applied_move_proven=m));reject(lambda:decode(b,encode(b,m)^4096));reject(lambda:verify_pair_lengths(65,16));reject(lambda:verify_pair_lengths(64,8));assert verify_pair_lengths(64,16)==2
a64=make_bmv(r,b,m,m,sample_selected_proven=True);assert audit_bmv(r,a64,b,applied_move_proven=m,sample_selected_proven=True)['flags']&64
reject(lambda:audit_bmv(r,a64,b,applied_move_proven=m));reject(lambda:audit_bmv(r,a64[:5]+bytes([a64[5]|128])+a64[6:],b,applied_move_proven=m,sample_selected_proven=True))
print('PASS BMV8 corrected Gen14 flags, unknown best, unplayed best, 11 bad cases, both masks false')
