#!/usr/bin/env python3
"""Convert a validated BTN4 to zero-row BTK1 without deserializing or reordering weights."""
import hashlib, struct, sys
from pathlib import Path
N=8*36*16*4
def migrate(base):
    if len(base)<48 or base[:4]!=b'BTN4': raise ValueError('not BTN4')
    h,l1,l2=struct.unpack_from('<III',base,4)
    if not 64<=h<=1536 or h%64 or (l1,l2)!=(16,32): raise ValueError('shape')
    expected=(6144+1)*h*2+8*h*16+8*(16+2*16*32+32+32+1)*4
    pay=base[48:]
    if len(pay)!=expected or hashlib.sha256(pay).digest()!=base[16:48]: raise ValueError('payload/sha')
    pay += bytes(N)
    return b'BTK1'+base[4:16]+hashlib.sha256(pay).digest()+pay

if __name__=='__main__':
    if len(sys.argv)!=3: raise SystemExit('usage: migrate_zero.py input_BTN4 output_BTK1')
    a,b=map(Path,sys.argv[1:])
    if a.resolve()==b.resolve() or b.exists(): raise ValueError('separate new output required')
    inp=a.read_bytes(); out=migrate(inp); b.write_bytes(out)
    assert out[48:-N]==inp[48:] and out[-N:]==bytes(N)
    print('input',hashlib.sha256(inp).hexdigest(),'output',hashlib.sha256(out).hexdigest(),'size',len(out))
