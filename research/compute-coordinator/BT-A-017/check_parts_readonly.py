#!/usr/bin/env python3
"""Fail-closed structural audit of existing own-label parts. Not a labeling script or training gate.
Run only on already-authorized host/files. A structural pass verifies present bytes/lengths and claimed
ordered source segments. It can NEVER identify historical producer, engine, NNUE, budget, or score truth.
No file writes; JSON goes to stdout. Never repairs/relabels/resumes an old path.
"""
import argparse,hashlib,json,pathlib,re,sys
import numpy as np
PART=20000

def require(c,m):
 if not c:raise ValueError(m)
def sha(p):return hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
def audit(rows,labels,expected,idx=None):
 nbytes=rows.stat().st_size;require(nbytes%32==0 and nbytes>0,'source bytes not valid record width');n=nbytes//32
 require(isinstance(expected,int) and 0<expected<=n,'invalid expected row count')
 order=None
 if idx is not None:
  order=np.load(idx,allow_pickle=False,mmap_mode='r');require(order.ndim==1 and np.issubdtype(order.dtype,np.integer),'index must be one-dimensional integer array');require(expected<=len(order),'expected count exceeds index length');selected=np.array(order[:expected],dtype=np.int64);require(np.all((selected>=0)&(selected<n)),'index out of range');require(len(np.unique(selected))==expected,'duplicate ordered indices');del selected
 files=sorted(labels.glob('part-?????.npy'));need=(expected+PART-1)//PART
 require(len(files)==need,f'part count {len(files)} != expected {need}');require([x.name for x in files]==[f'part-{i:05d}.npy' for i in range(need)],'noncontiguous part names')
 source=np.memmap(rows,np.uint8,'r').reshape(n,32);ordered_hash=hashlib.sha256();out=[]
 for i,f in enumerate(files):
  lo=i*PART;hi=min((i+1)*PART,expected);cnt=hi-lo
  arr=np.load(f,mmap_mode='r',allow_pickle=False);require(arr.shape==(cnt,6),f'{f.name}: shape {arr.shape} != {(cnt,6)}');require(arr.dtype==np.dtype('<i2'),f'{f.name}: dtype not int16 LE')
  # known own_label format: [cp, W, D, L, mate, flags]. Checks below are structural only.
  require(np.all((arr[:,5]>=0)&(arr[:,5]<=7)),f'{f.name}: invalid flags');require(np.all(np.abs(arr[:,0].astype(np.int32))<=32000),f'{f.name}: cp outside source-defined range');
  seg=np.asarray(source[lo:hi] if order is None else source[order[lo:hi].astype(np.int64)])
  raw=seg.tobytes(order='C');ordered_hash.update(raw)
  out.append({'part':i,'rows':cnt,'present_part_sha256':sha(f),'claimed_ordered_source_segment_sha256':hashlib.sha256(raw).hexdigest(),'mate_count':int(np.count_nonzero(arr[:,4])),'no_score_count':int(np.count_nonzero(arr[:,5]&4))})
 return {'status':'STRUCTURAL_ONLY_PRESENT_BYTES','present_source_sha256':sha(rows),'present_index_sha256':sha(idx) if idx is not None else None,'ordered_source_prefix_sha256':ordered_hash.hexdigest(),'expected_rows':expected,'present_total_rows':sum(x['rows'] for x in out),'parts':out,'historical_producer_verified':False,'actual_nodes_verified':False,'actual_row_label_binding_verified':False,'training_authorized':False}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rows',required=True,type=pathlib.Path);p.add_argument('--labels',required=True,type=pathlib.Path);p.add_argument('--expected-rows',required=True,type=int);p.add_argument('--index',type=pathlib.Path);a=p.parse_args();print(json.dumps(audit(a.rows,a.labels,a.expected_rows,a.index),sort_keys=True,indent=2))
if __name__=='__main__':
 try: main()
 except (ValueError,OSError,EOFError) as e: print('STRUCTURAL CHECK REJECTED:',e,file=sys.stderr);sys.exit(2)
