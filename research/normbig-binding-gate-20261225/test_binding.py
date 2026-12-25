"""Synthetic sentinel rows, never chess/training data. No actual normbig bytes available."""
import tempfile,pathlib,hashlib,numpy as np
from check_binding import audit,sha
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);s=p/'train.btd';o=p/'d20full.btd';ld=p/'parts';ld.mkdir();ix=p/'idx.npy'
 raw=np.arange(8*32,dtype=np.uint8).reshape(8,32);raw.tofile(s)
 idx=np.array([6,3,7,2,1,5],dtype=np.int64);np.save(ix,idx)
 lab=np.zeros((6,6),dtype='<i2');lab[:,0]=[100,2222,-2500,40,50,60];lab[1,4]=2;lab[3,5]=4;lab[4,5]=1
 def write_parts():
  np.save(ld/'part-00000.npy',lab[:4]);np.save(ld/'part-00001.npy',lab[4:])
 def out_rows(q=False):
  keep=(lab[:,4]==0)&((lab[:,5]&4)==0)
  if q:keep&=(lab[:,5]&3)==0
  z=raw[idx][keep].copy();z[:,24:26]=np.clip(lab[keep,0].astype(np.int32),-2000,2000).astype('<i2').reshape(-1,1).view(np.uint8);return z
 def run(q=False,selected=6,mode='index',index=ix,source_hash=None,output_hash=None,expected=None):
  return audit(s,o,ld,source_hash or sha(s),output_hash or sha(o),expected if expected is not None else o.stat().st_size//32,selected,mode,index,q,part_size=4)
 def reject(f):
  try:f()
  except ValueError:return
  raise AssertionError('unsafe case accepted')
 write_parts();out_rows().tofile(o)
 z=run();assert z['verified_output_rows']==4 and z['training_authorized'] is False
 out_rows(True).tofile(o);assert run(True)['verified_output_rows']==3
 out_rows().tofile(o);reject(lambda:run(source_hash='0'*64));reject(lambda:run(output_hash='0'*64))
 a=out_rows();a[1,26]^=1;a.tofile(o);reject(run)
 a=out_rows();a[1,24]^=1;a.tofile(o);reject(run)
 out_rows().tofile(o);np.save(ld/'part-00000.npy',lab[:3]);reject(run);write_parts()
 np.save(ix,np.array([6,3,7,2,1,1]));reject(run);np.save(ix,idx)
 np.save(ix,np.array([6,3,7,2,1,8]));reject(run);np.save(ix,idx)
 reject(lambda:run(mode='identity'));reject(lambda:run(mode='index',index=None))
 reject(lambda:run(selected=5));reject(lambda:run(expected=3))
 np.save(ld/'part-00002.npy',lab[:1]);reject(run);(ld/'part-00002.npy').unlink()
 print('PASS: 2 positive structural cases, 12 rejection cases. No real file or training authorization.')
