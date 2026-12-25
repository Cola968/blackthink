import json,tempfile
from pathlib import Path
from build_ordered_pack import source_records,reorder,rb,sha,GEN13
from dev_gate_v3 import assess
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except ValueError:C.append(k)
 else:raise AssertionError(k)
with tempfile.TemporaryDirectory()as d:
 p=Path(d);rows=[];files=[];allbytes={};counts={}
 for split,n in [('train',3),('validation',2)]:
  b=[]
  for i in range(n):
   gid=i+(10 if split=='train'else 20);record=bytes([gid])*28+gid.to_bytes(4,'little');h=rb(record);rows.append(dict(split=split,record_sha256=h,game_index=gid));allbytes[h]=record;b.append(record)
  q=p/(split+'-000.btd');q.write_bytes(b''.join(b));files.append(dict(file=q.name,split=split,rows=n,sha256=sha(q)));counts[split]=n
 m=dict(format='BTDATA1',record_bytes=32,research_only=True,production_gate_approved=False,champion_approved=False,dedup='network',teacher_gen13_sha256=GEN13,teacher_nodes=20000,source_scope='V3_NORMAL',files=files,rows=counts)
 z=source_records(p,m,rows);check('source immutable byte hashes exact',z==allbytes)
 c=lambda ii:dict(rows=len(ii),ordered_record_sha256=[rows[i]['record_sha256']for i in ii],ordered_game_indices=[rows[i]['game_index']for i in ii])
 plan=dict(full=c([2,0]),common_dev=c([4,3]));o=reorder(z,plan);check('exact plan bytes reorder with no label change',o['train']==allbytes[rows[2]['record_sha256']]+allbytes[rows[0]['record_sha256']]and o['validation']==allbytes[rows[4]['record_sha256']]+allbytes[rows[3]['record_sha256']]);reject('wrong game index',lambda:source_records(p,m,[{**rows[0],'game_index':99}]+rows[1:]));reject('cross split byte',lambda:source_records(p,m,[{**rows[0],'split':'validation'}]+rows[1:]));reject('missing row',lambda:source_records(p,m,rows[1:]));reject('duplicate plan digest',lambda:reorder(z,dict(full=c([0,0]),common_dev=c([4,3]))));q=p/'train-000.btd';q.write_bytes(q.read_bytes()[:-1]+b'x');reject('mutated source bytes',lambda:source_records(p,m,rows))
n=512;refs=[100]*n;base=[0]*n;a=[20]*n;games=list(map(str,range(n)));check('V3 complete 512 unique game reference pass',assess(base,[a,a],refs,games)['overall_pass']);check('both seeds required',not assess(base,[a,base],refs,games)['overall_pass']);reject('511 insufficient reference',lambda:assess(base[:-1],[a[:-1],a[:-1]],refs[:-1],games[:-1]));reject('duplicate game prohibited',lambda:assess(base,[a,a],refs,['same']*n));n=769;reject('reference cannot extend predeclared 768 cap',lambda:assess([0]*n,[[20]*n,[20]*n],[100]*n,list(map(str,range(n)))))
print(json.dumps({'scope':'synthetic only dummy 32-byte records no project pack/training/weights','passed':len(C),'checks':C},indent=2))
