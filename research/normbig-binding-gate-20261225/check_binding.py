#!/usr/bin/env python3
"""Read-only all-row BTDATA1/own_label part-binding verifier for an already accessible host.
Structural evidence only. No training release, no data transfer, no engine invocation or file modification.
Original label producer/actual nodes/true-state history/exclusion completeness require separate evidence.
"""
import argparse,hashlib,json,pathlib,random,sys
import numpy as np
PART=20000
REAL_SOURCE='45d430977ab74d3a3e1e68df19e5b8ba4d849f3adbfdccc83a6ef9c97b7660ad'
REAL_OUTPUT='2af91b3f36748e20aa2aaca0a7bcec76c915a01c7e1db71b15eb4a75649a6940'
REAL_ROWS=2556279
def need(test,msg):
 if not test:raise ValueError(msg)
def sha(f):return hashlib.file_digest(pathlib.Path(f).open('rb'),'sha256').hexdigest()
def digest(a):return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def audit(source,output,parts,source_sha,output_sha,expected_output,selected,mode,index,quiet,seed=202612251715,part_size=PART):
 need(sha(source)==source_sha,'source SHA mismatch')
 need(sha(output)==output_sha,'output SHA mismatch')
 need(source.stat().st_size%32==0 and output.stat().st_size==32*expected_output,'BTDATA1 size/row count mismatch')
 n=source.stat().st_size//32
 need(0<selected<=n,'label input count invalid')
 if mode=='identity':
  need(index is None,'identity mode must not supply index')
  order=None
 elif mode=='index':
  need(index is not None,'indexed mode requires original ordered .npy')
  ix=np.load(index,allow_pickle=False,mmap_mode='r')
  need(ix.ndim==1 and np.issubdtype(ix.dtype,np.integer) and len(ix)>=selected,'original index shape/dtype/length')
  order=np.array(ix[:selected],dtype='<i8')
  need(np.all((order>=0)&(order<n)),'index out of range')
  need(len(np.unique(order))==selected,'duplicate selected source indices')
 else:raise ValueError('explicit selection mode required')
 fns=sorted(parts.glob('part-?????.npy'))
 expected_parts=(selected+part_size-1)//part_size
 need(len(fns)==expected_parts,'part count mismatch (use actual emitter input size/logs)')
 need([f.name for f in fns]==[f'part-{i:05d}.npy' for i in range(expected_parts)],'part order/gap')
 src=np.memmap(source,dtype=np.uint8,mode='r').reshape(n,32)
 dst=np.memmap(output,dtype=np.uint8,mode='r').reshape(expected_output,32)
 all_idx=hashlib.sha256();ret_idx=hashlib.sha256();all_segments=hashlib.sha256();out_expected=hashlib.sha256();details=[];cursor=0
 for i,f in enumerate(fns):
  lo=i*part_size;hi=min((i+1)*part_size,selected);count=hi-lo
  idx=np.arange(lo,hi,dtype='<i8') if order is None else order[lo:hi]
  raw=np.asarray(src[idx]);lab=np.load(f,mmap_mode='r',allow_pickle=False)
  need(lab.shape==(count,6) and lab.dtype==np.dtype('<i2'),f'{f.name}: invalid shape/dtype, expected {count}')
  need(np.all((lab[:,5]>=0)&(lab[:,5]<=7)) and np.all(abs(lab[:,0].astype(np.int32))<=32000),f'{f.name}: flag or cp invalid')
  keep=(lab[:,4]==0)&((lab[:,5]&4)==0)
  if quiet:keep&=(lab[:,5]&3)==0
  kept=np.asarray(raw[keep]).copy();outn=len(kept)
  need(cursor+outn<=expected_output,f'{f.name}: output overrun')
  observed=np.asarray(dst[cursor:cursor+outn])
  # Explicitly compare ALL immutable row bytes, not just selected material or checksum.
  mismatch=np.flatnonzero(np.any(kept[:,:24]!=observed[:,:24],axis=1)|np.any(kept[:,26:]!=observed[:,26:],axis=1))
  need(len(mismatch)==0,f'{f.name}: immutable row mismatch at output index {cursor+int(mismatch[0])}' if len(mismatch) else '')
  cp=np.clip(lab[keep,0].astype(np.int32),-2000,2000).astype('<i2')
  m=np.flatnonzero(observed[:,24:26].copy().view('<i2').reshape(-1)!=cp)
  need(len(m)==0,f'{f.name}: label cp mismatch output index {cursor+int(m[0])}' if len(m) else '')
  kept[:,24:26]=cp.reshape(-1,1).view(np.uint8)
  need(np.array_equal(kept,observed),f'{f.name}: full row mismatch')
  all_idx.update(np.asarray(idx,dtype='<i8').tobytes());ret_idx.update(np.asarray(idx[keep],dtype='<i8').tobytes());all_segments.update(raw.tobytes());out_expected.update(kept.tobytes())
  # Fixed pre-result sample plan including boundaries, for later actual reevaluation of historical teacher.
  rng=random.Random(seed+i);local=sorted(set([0,count-1,*rng.sample(range(count),min(3,count))]))
  samples=[dict(part_row=k,source_index=int(idx[k]),label_cp=int(lab[k,0]),mate=int(lab[k,4]),flags=int(lab[k,5]),retained=bool(keep[k]))for k in local]
  details.append(dict(part=i,present_part_sha256=sha(f),source_ordered_segment_sha256=digest(raw),source_index_sha256=digest(np.asarray(idx,dtype='<i8')),labeled_lo=lo,labeled_hi_exclusive=hi,rows=count,retained_rows=outn,output_lo=cursor,output_hi_exclusive=cursor+outn,retained_indices_sha256=digest(np.asarray(idx[keep],dtype='<i8')),output_segment_sha256=digest(kept),samples=samples,mates=int((lab[:,4]!=0).sum()),no_score=int(((lab[:,5]&4)!=0).sum())))
  cursor+=outn
 need(cursor==expected_output,'filtered output count mismatch')
 need(out_expected.hexdigest()==output_sha,'reconstructed output SHA mismatch')
 return dict(status='STRUCTURAL_ROW_BINDING_ONLY',source_sha256=source_sha,output_sha256=output_sha,selection_mode=mode,original_index_sha256=sha(index) if index is not None else None,quiet_filter=bool(quiet),source_rows=n,selected_input_rows=selected,verified_output_rows=cursor,ordered_source_indices_sha256=all_idx.hexdigest(),retained_source_indices_sha256=ret_idx.hexdigest(),ordered_source_bytes_sha256=all_segments.hexdigest(),reconstructed_output_sha256=out_expected.hexdigest(),parts=details,sample_seed=seed,historical_producer_verified=False,historical_actual_nodes_verified=False,true_state_history_verified=False,raw_legal_replay_verified=False,all_exclusions_verified=False,game_symmetry_split_verified=False,training_authorized=False,release_approved=False)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=pathlib.Path);p.add_argument('--output',required=True,type=pathlib.Path);p.add_argument('--parts',required=True,type=pathlib.Path);p.add_argument('--selected-input-rows',required=True,type=int,help='from actual label emitter log, before filtering');p.add_argument('--selection',required=True,choices=('identity','index'));p.add_argument('--index',type=pathlib.Path);p.add_argument('--filter',required=True,choices=('mate-none','quiet'));a=p.parse_args()
 print(json.dumps(audit(a.source,a.output,a.parts,REAL_SOURCE,REAL_OUTPUT,REAL_ROWS,a.selected_input_rows,a.selection,a.index,a.filter=='quiet'),indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,OSError,EOFError) as e: print(json.dumps(dict(status='BLOCK',error=str(e),training_authorized=False,release_approved=False)),file=sys.stderr);sys.exit(2)
