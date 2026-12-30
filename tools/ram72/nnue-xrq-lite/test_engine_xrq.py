#!/usr/bin/env python3
"""Engine-side XRQ1 loader, nonzero feature and zero migration parity gate (no training)."""
import argparse, hashlib, subprocess, struct, tempfile
from pathlib import Path
from migrate_zero import migrate,N
FENS=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
      "k2r4/8/8/3P4/3Q4/8/8/4K3 w - - 0 1",
      "4k3/8/3P1N2/8/8/8/8/K7 b - - 0 1",
      "7k/8/8/8/8/2n1p3/8/3K4 w - - 0 1",
      "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
      "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"]
def check_engine(exe,net,fens,expected_load=True):
    cmd=f"setoption name EvalFile value {net}\nisready\n"
    for fen in fens: cmd+=f"position fen {fen}\neval\n"
    o=subprocess.run([exe],input=cmd+"quit\n",text=True,capture_output=True,timeout=20,check=True)
    lines=o.stdout.splitlines()
    if expected_load:
        assert sum("EvalFile loaded" in l for l in lines)==1 and not any("EvalFile rejected" in l for l in lines),lines
        out=[int(l.split()[3]) for l in lines if l.startswith("info string eval ") and "(side to move, " in l]
        assert len(out)==len(fens) and all("(side to move, NNUE)" in l for l in lines if l.startswith("info string eval ") and "(side to move, " in l),lines
        return out
    assert any("EvalFile rejected" in l for l in lines) and not any("EvalFile loaded" in l for l in lines),lines
def recalc(b):
    return b[:16]+hashlib.sha256(b[48:]).digest()+b[48:]
def synth():
    h=64
    q=bytes((6144+1)*h*2+8*h*16)
    f=bytearray(8*(16+2*16*32+32+32+1)*4)
    for k in range(8):
        struct.pack_into("<f",f,(8*16+k*32*32)*4,1.0) # w2[b,0,0]
        struct.pack_into("<f",f,(8*16+8*32*32+8*32+k*32)*4,1.0) # w3[b,0]
    p=q+f
    return b"BTN4"+struct.pack("<III",h,16,32)+hashlib.sha256(p).digest()+p
def main():
    a=argparse.ArgumentParser();a.add_argument("engine");a.add_argument("frozen_btn4");o=a.parse_args()
    exe=str(Path(o.engine).resolve());base=Path(o.frozen_btn4).resolve().read_bytes()
    with tempfile.TemporaryDirectory() as td:
        r=Path(td)
        def put(name,b):
            p=r/name;p.write_bytes(b);return p
        old=put("baseline.bnn",base)
        zero=migrate(base);new=put("zero.bnn",zero)
        assert check_engine(exe,old,FENS)==check_engine(exe,new,FENS)
        print("frozen G3 zero migration exact",len(FENS),"evals")
        bad=bytearray(zero); bad[-1]^=1
        check_engine(exe,put("checksum.bnn",bad),[],False)
        check_engine(exe,put("trunc.bnn",zero[:-1]),[],False)
        bad=bytearray(zero);struct.pack_into("<f",bad,len(bad)-N,float("nan"))
        check_engine(exe,put("nan.bnn",recalc(bad)),[],False)
        struct.pack_into("<f",bad,len(bad)-N,2.01)
        check_engine(exe,put("bound.bnn",recalc(bad)),[],False)
        print("malformed checksum/truncation/NaN/out-of-bound rejection: 4/4")
        b=synth();z=migrate(b);a=bytearray(z)
        for k in range(8):struct.pack_into("<f",a,len(a)-N+(k*36+1)*16*4,0.5)
        assert check_engine(exe,put("synth0.bnn",z),FENS[:2])==[0,0]
        assert check_engine(exe,put("synth1.bnn",recalc(a)),FENS[:2])==[0,100]
        print("known nonzero payload changes L1 output exactly, 0 and 100")
if __name__=="__main__":main()
