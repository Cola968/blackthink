#!/usr/bin/env python3
"""Independent bytes, split, WDL, EOF publish, resume and corruption checks."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_native_qc import run, key

def main():
    engine = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as td:
        t=Path(td); root=t/'raw'
        args=[engine,'--nodes','150','--random-plies','0','--max-plies','300','--sample-every','3']
        def native(jobs,block=0):
            return subprocess.run(args+['--btd-dir',str(root),'--block-games','2','--start-block',str(block)],input=jobs,text=True,capture_output=True,timeout=60)
        legacy = json.loads(subprocess.check_output(args,input='0 -\n',text=True,timeout=60))
        r=native('0 -\n1 -\ncommit\n2 -\n'); assert r.returncode==0,r.stderr
        r=native('3 -\n4 -\n',2); assert r.returncode==0,r.stderr
        assert len(list(root.glob('block-*')))==3
        assert native('5 -\n',2).returncode!=0
        raw=(root/'block-0'/'train.btd').read_bytes(); assert raw and len(raw)%32==0
        # First eligible sample is startpos only if the legacy first search is quiet.
        first=legacy['samples'][0]; assert first['ply']==0
        first_cp=first['cp']; assert first_cp is not None
        # Known absolute squares and low nibble first, independent of C++ packer.
        # Construct independently rather than rely on a handwritten nibble literal.
        pieces=[3,1,2,4,5,2,1,3]+[0]*8+[6]*8+[9,7,8,10,11,8,7,9]
        want=struct.pack('<Q16shBBI',0xffff00000000ffff,bytes(pieces[i]|pieces[i+1]<<4 for i in range(0,32,2)),first_cp,2,0,0)
        assert raw[:32]==want,(raw[:32].hex(),want.hex())
        (root/'block-999.partial').mkdir()
        excludes=t/'exclude.txt'; excludes.write_text(key(raw[:32]).hex()+'\n')
        m=run([root],t/'pack',excludes,0,10); assert m['games']==5
        train=(t/'pack'/'train.btd').read_bytes(); val=(t/'pack'/'validation.btd').read_bytes()
        def keys(b): return {key(b[i:i+32]) for i in range(0,len(b),32)}
        assert not keys(train)&keys(val) and key(raw[:32]) not in keys(train)|keys(val)
        assert sum(x['excluded_or_duplicate'] for x in m['splits'].values())>0
        assert m['splits']['validation']['sha256']==hashlib.sha256(val).hexdigest()
        p=root/'block-0'/'train.btd'; p.write_bytes(raw[:-1])
        try: run([root],t/'bad',excludes,0,10)
        except ValueError: pass
        else: raise AssertionError('truncated block accepted')
        assert not (t/'bad').exists()
    print('native BTDATA1: byte/split/WDL/dedup/resume/corruption checks PASS')

if __name__=='__main__': main()
