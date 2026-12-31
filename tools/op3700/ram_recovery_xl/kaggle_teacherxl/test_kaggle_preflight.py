"""Synthetic dry-run manifest only. Fake receipts never authorize production."""
import copy,json,pathlib,tempfile,shutil
import xl_resume as C
import kaggle_teacherxl as K
def reject(fn):
 try:fn()
 except (RuntimeError,FileNotFoundError,ValueError,KeyError):return
 raise AssertionError('unsafe manifest accepted')
with tempfile.TemporaryDirectory() as z:
 z=pathlib.Path(z); root=z/'code';root.mkdir();(root/'xl').mkdir()
 here=pathlib.Path(__file__).parent
 files=('train_a4.py','train_thr.py','wdl_rule.py','xl_resume.py','kaggle_teacherxl.py')
 for f in files:shutil.copyfile(here/f,root/f)
 shutil.copyfile(here/'xl/xl.py',root/'xl/xl.py')
 pack=z/'pack';pack.mkdir();exam=z/'exam';exam.mkdir()
 (pack/'t01.btd').write_bytes(bytes(32)*4);(exam/'v01.btd').write_bytes(bytes(32)*2)
 for f in ('fake-opus.json','fake-holdout.json','fake-pack.json'):(root/f).write_text('SYNTHETIC ONLY; NOT REAL AUTHORIZATION')
 c=dict(kind='graph',lam=0.,batch=4,micro=2,steps=12,ckpt_interval=2,ckpt_seconds=10,exam_bs=2,exam_cap=400000,precision='fp32',tf32=False,optimizer='AdamW',weight_decay=0.,clip=1.,ema_interval=10,ema_rate=.01,schedule='original_xl_warmup1000_cosine005',fused=True,seed=1,lr=.001,reg=0.,scaler=False)
 m=dict(scope=K.SCOPE,admitted=True,owner_message='Sentinel_9a043fc12d0c81918877d087bef55cbe',trainer_git_blob=K.TRAINER,code={f:C.pin(root/f) for f in files},opus_ack=C.pin(root/'fake-opus.json'),holdout_receipt=C.pin(root/'fake-holdout.json'),pack_manifest=C.pin(root/'fake-pack.json'))
 m['identity']=dict(config=c,train=[C.pin(pack/'t01.btd',True)],exam=[C.pin(exam/'v01.btd',True)],code=m['code'],trainer_git_blob=K.TRAINER,opus_ack_sha=m['opus_ack']['sha256'],holdout_sha=m['holdout_receipt']['sha256'],pack_manifest_sha=m['pack_manifest']['sha256'],runtime={'placeholder':'synthetic, never runnable'})
 m['identity_sha']=C.digest(m['identity'])
 K.check_files(m,root,pack,exam)
 def bad(change):
  n=copy.deepcopy(m);change(n);reject(lambda:K.check_files(n,root,pack,exam))
 bad(lambda n:n.update(admitted=False));bad(lambda n:n.update(owner_message='fake'));bad(lambda n:n['identity']['config'].update(lam=.1));bad(lambda n:n['identity']['config'].update(precision='auto'));bad(lambda n:n['identity']['config'].update(tf32=True));bad(lambda n:n['identity']['train'][0].update(rows=99));bad(lambda n:n['identity'].update(holdout_sha='0'*64))
 p=pack/'t01.btd';saved=p.read_bytes();p.write_bytes(saved[:-1]);reject(lambda:K.check_files(m,root,pack,exam));p.write_bytes(saved)
 (pack/'t02.btd').write_bytes(saved);reject(lambda:K.check_files(m,root,pack,exam))
print('PASS: synthetic exact-manifest gate, nine invalid admission/config/pack cases; no CUDA/training')
