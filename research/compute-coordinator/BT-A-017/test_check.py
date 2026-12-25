#!/usr/bin/env python3
import pathlib,tempfile,numpy as np,subprocess,sys,json,hashlib
from check_parts_readonly import audit
P=pathlib.Path(__file__).parent
with tempfile.TemporaryDirectory(prefix='bt-structural-synthetic-') as td:
 p=pathlib.Path(td);l=p/'parts';l.mkdir();rows=p/'synthetic-invalid-board-rows.btd';d=np.zeros((20002,32),np.uint8);d[:,16:20]=np.arange(20002,dtype='<u4').view(np.uint8).reshape(-1,4);d.tofile(rows)
 def mk(i,n,dtype=np.int16):np.save(l/f'part-{i:05d}.npy',np.zeros((n,6),dtype=dtype))
 def reject(label,fn):
  try:fn()
  except (ValueError,OSError,EOFError) as e:print('REJECT',label,str(e));return
  raise AssertionError('unexpected pass '+label)
 mk(0,20000);mk(1,2)
 good=audit(rows,l,20002);assert good['present_total_rows']==20002 and good['status']=='STRUCTURAL_ONLY_PRESENT_BYTES' and good['training_authorized'] is False;assert good['ordered_source_prefix_sha256']==hashlib.sha256(d.tobytes()).hexdigest()
 print('PASS contiguous 20002 structural only')
 idx=p/'index.npy';rev=np.arange(20001,-1,-1,dtype=np.int64);np.save(idx,rev);assert audit(rows,l,20002,idx)['ordered_source_prefix_sha256']==hashlib.sha256(d[rev].tobytes()).hexdigest();print('PASS indexed structural only')
 mk(0,1);reject('short nonfinal part',lambda:audit(rows,l,20002));mk(0,20000)
 (l/'part-00001.npy').rename(l/'part-00002.npy');reject('misnumbered part',lambda:audit(rows,l,20002));(l/'part-00002.npy').rename(l/'part-00001.npy')
 mk(1,2,np.int32);reject('wrong dtype',lambda:audit(rows,l,20002));mk(1,2)
 (l/'part-00001.npy').write_bytes(b'CORRUPT');reject('corrupt npy',lambda:audit(rows,l,20002));mk(1,2)
 rev[1]=rev[0];np.save(idx,rev);reject('duplicate index',lambda:audit(rows,l,20002,idx));rev[1]=25000;np.save(idx,rev);reject('out-of-range index',lambda:audit(rows,l,20002,idx))
 print('PASS 8/8 checks; all synthetic, no engine/training/actual labels')
