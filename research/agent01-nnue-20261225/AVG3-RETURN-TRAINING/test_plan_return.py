from plan_return import *
from tempfile import TemporaryDirectory
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except (ValueError,FileNotFoundError):C.append(k)
 else:raise AssertionError(k)
with TemporaryDirectory()as d:
 root=Path(d);pack=root/'pack';pack.mkdir();files=[]
 for split,n in [('train',16385),('validation',2)]:
  p=pack/f'{split}-000.btd';p.write_bytes(b'\0'*(32*n));files.append(dict(file=p.name,split=split,rows=n,sha256=sha(p)))
 m={'format':'BTDATA1','record_bytes':32,'rows':{'train':16385,'validation':2},'files':files};q=pack/'manifest.json';q.write_text(json.dumps(m));mh=sha(q)
 x=pack_integrity(pack,mh);y=schedule(x);check('exact synthetic shard byte and row counts',x['rows']==m['rows'] and x['files_verified']==2);check('schedule drops tail, all epochs exact',y['total_steps']==20 and y['tail_rows_per_epoch']==1 and y['total_exposures']==327680);check('cosine start/half/final',abs(y['lr_start']-.0002)<1e-12 and abs(y['lr_half']-.00011)<1e-12 and abs(y['lr_after_last']-.00002)<1e-12)
 reject('manifest identity mismatch',lambda:pack_integrity(pack,'b'*64));z=pack/'train-000.btd';z.write_bytes(z.read_bytes()[:-1]+b'x');reject('mutated shard cannot pass',lambda:pack_integrity(pack,mh));z.write_bytes(b'\0'*(32*16385));(pack/'extra.btd').touch();reject('extra shard rejected',lambda:pack_integrity(pack,mh));(pack/'extra.btd').unlink()
 r=root/'admit.json';a={'schema':'BT-AVG3-NEW-DATA-ADMISSION-v1','pack_manifest_sha256':mh,'rows':m['rows'],'parent_bnn_sha256':PINS['files'][BNN],'production_approved':False,'champion_approved':False,'old_E077_reused':False}
 for k in ('full_game_history_verified','whole_game_historical_test_exclusions_verified','independent_train_dev_test_game_path_separation','exact_labels_nodes_wdl_verified','dedup_verified','source_and_label_gate_pass','research_training_authorized'):a[k]=True
 for k in ('source_manifest_sha256','full_state_sidecar_sha256','label_receipt_sha256','independent_review_sha256','new_test_metadata_sha256','new_dev_reference_sha256'):a[k]='a'*64
 r.write_text(json.dumps(a));check('synthetic admission schema',new_admission(r,x,PINS['files'][BNN])['actual_admission_receipt_sha256']==sha(r));a['old_E077_reused']=True;r.write_text(json.dumps(a));reject('blocked E077 rejected',lambda:new_admission(r,x,PINS['files'][BNN]));a['old_E077_reused']=False;a['independent_train_dev_test_game_path_separation']=False;r.write_text(json.dumps(a));reject('split leakage gate blocked',lambda:new_admission(r,x,PINS['files'][BNN]))
 check('missing BNN not recovered',exact(root,BNN,PINS['files'][BNN])['status']=='MISSING');cmd=command(pack,root/'new',root/AVG,6);check('no actual GPU authorization token in command','--owner-approved-gpu' not in cmd and '--load-init-optimizer' not in cmd);check('seed6 arch batch LR exact',cmd[cmd.index('--seed')+1]=='6' and cmd[cmd.index('--arch')+1]=='3' and cmd[cmd.index('--batch')+1]=='16384' and cmd[cmd.index('--lr')+1]=='0.0002')
print(json.dumps({'scope':'synthetic manifest/plan only; dummy zero records not legal chess or actual BTDATA1 pack; no weights or training','passed':len(C),'checks':C},indent=2))
