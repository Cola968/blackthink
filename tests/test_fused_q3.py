"""Parity of all Q3 metrics, including partial diagnostic blocks and hybrid."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
try:
    import torch
    import numpy as np
    import chess
    import nnue_train as nt
    import nnue_pack
    from nnue_export import fused_q3,score_mse,float_vs_quantised,quantise,quantised_cp_batch,SCALE
except ModuleNotFoundError:
    torch=None

@unittest.skipIf(torch is None,"Torch/own decoder dependencies unavailable")
class Parity(unittest.TestCase):
    def test_metrics_and_boundary(self):
        import random
        rng=random.Random(11);board=chess.Board();rows=[]
        for i in range(45):
            rows.append(nnue_pack.pack_board(board,i*11-230,i%3,i))
            if board.is_game_over():board.reset()
            else:board.push(rng.choice(list(board.legal_moves)))
        val=np.frombuffer(b"".join(rows),dtype=np.uint8).copy().reshape(-1,32)
        for arch,scheme,activation,factor,residual in (
            (1,0,1,False,False),(1,0,1,False,True),
            (2,1,1,True,False),(2,1,2,True,False)):
            net=nt.BTNet(32,42,qat=True,residual=residual,arch=arch,scheme=scheme,
                        activation=activation,factorize=factor)
            sd=nt.fold_factor(net.state_dict())
            q=quantise({k:sd[k] for k in ("ft.weight","b0","w1","b1")},scheme=scheme)
            res=lambda d: d["classical"].double() if residual else 0.0
            for el,ml in ((19,43),(48,50),(16,32)):
                kw=dict(limit=ml,batch=8,arch=arch,scheme=scheme,include_classical=residual)
                old={"fidelity_export_grid":float_vs_quantised(net,q,val,limit=el,batch=8,forward="grid"),
                     "float_vs_quantised_validation":float_vs_quantised(net,q,val,limit=el,batch=8,forward="plain"),
                     "integer_val_score_mse":score_mse(val,lambda d:quantised_cp_batch(q,d).double()+res(d),**kw),
                     "plain_float_val_score_mse":score_mse(val,lambda d:net(d["f_stm"],d["f_nstm"],d["bucket"],qat=False).double()*SCALE+res(d),**kw)}
                self.assertEqual(old,fused_q3(net,q,val,error_limit=el,mse_limit=ml,batch=8))
if __name__=="__main__":unittest.main()
