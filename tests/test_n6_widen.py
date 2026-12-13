"""Deterministic binary widening and, when available, real PyTorch QAT smoke."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_widen_nnue import read_bnn,widen_bnn,widen_pt,widen_arrays

def main():
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); h=16; nf=6144
        rng=np.random.default_rng(16)
        arrays=(rng.integers(-20,21,(nf,h),dtype=np.int16),rng.integers(-25,26,h,dtype=np.int16),
                rng.integers(-16,17,(8,h*2),dtype=np.int16),rng.integers(-1000,1001,8,dtype=np.int32))
        payload=b"".join(a.astype("<i4" if i==3 else "<i2").tobytes() for i,a in enumerate(arrays))
        header=bytearray(128);header[:4]=b"BTNN"
        struct.pack_into("<11I",header,4,2,2,2,nf,h,8,1,255,64,400,1)
        struct.pack_into("<Q",header,48,len(payload))
        header[56:88]=hashlib.sha256(header[:56]+header[88:120]+payload).digest()
        src=d/"base.bnn"; src.write_bytes(header+payload)
        for i in range(2): widen_bnn(src,d/f"new{i}.bnn",32,7)
        assert (d/"new0.bnn").read_bytes()==(d/"new1.bnn").read_bytes()
        _,info,w0,b0,w1,b1=read_bnn(d/"new0.bnn")
        assert info==(2,2,nf,32,1)
        assert np.array_equal(w0[:,:h],arrays[0]) and np.array_equal(b0[:h],arrays[1])
        assert np.array_equal(w1[:,:h],arrays[2][:,:h]) and np.array_equal(w1[:,32:32+h],arrays[2][:,h:])
        assert np.count_nonzero(w1[:,h:32])==np.count_nonzero(w1[:,32+h:])==0
        assert np.count_nonzero(w0[:,h:])>0 and np.array_equal(b1,arrays[3])
        bad=d/"bad.bnn"; bad.write_bytes(src.read_bytes()[:-1]+bytes([src.read_bytes()[-1]^1]))
        try:read_bnn(bad)
        except ValueError:pass
        else:raise AssertionError("corrupted checksum accepted")
        print("PASS binary deterministic widening, preservation of both halves, corrupt input rejected")
        try:import torch
        except ImportError:
            print("SKIP PyTorch not installed (checkpoint test required on production train host)")
            return
        from nnue_train import BTNet
        torch.set_num_threads(1)
        old=BTNet(16,123,qat=True,arch=2,scheme=1)
        init=d/"own.pt";out=d/"wide.pt"
        torch.save({"config":{"arch":"BT-A2","hidden":16,"bucket_scheme":1,"qat":True},"model":old.state_dict()},init)
        widen_pt(init,out,32,5)
        new=BTNet(32,123,qat=True,arch=2,scheme=1)
        ck=torch.load(out,map_location="cpu",weights_only=True)
        assert "optimizer" not in ck and ck["config"]["hidden"]==32
        new.load_state_dict(ck["model"],strict=True)
        g=torch.Generator().manual_seed(7)
        f=torch.randint(0,6144,(128,32),generator=g)
        other=torch.randint(0,6144,(128,32),generator=g)
        bucket=torch.randint(0,8,(128,),generator=g)
        # Floating reduction order may differ, integer export parity is separate.
        for qat in (False,True):
            assert torch.allclose(old(f,other,bucket,qat=qat),new(f,other,bucket,qat=qat),atol=2e-6,rtol=1e-5)
        new(f,other,bucket).sum().backward()
        assert torch.count_nonzero(new.w1.grad[:,16:32])+torch.count_nonzero(new.w1.grad[:,48:64])>0
        print("PASS actual Torch checkpoint QAT/float parity and new output gradient")

if __name__=="__main__":main()
