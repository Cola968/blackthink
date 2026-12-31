import pathlib,tempfile,sys,json,shutil
import segment_guard as s
FAKE='''import pathlib,json,sys,os
out=pathlib.Path(sys.argv[1]);steps=int(sys.argv[2]);p=out/'checkpoint.pt';prev=json.loads(p.read_bytes())['step'] if p.exists() else 0;step=min(prev+1000,steps);t=out/'checkpoint.pt.tmp';t.write_text(json.dumps({'step':step}));os.replace(t,p);print('fake step',step);sys.exit(75 if step<steps else 0)'''
def validator(p):return json.loads(p.read_bytes())['step']
def reject(fn):
 try:fn()
 except (RuntimeError,FileNotFoundError,ValueError,BlockingIOError):return
 raise AssertionError('unexpected acceptance')
with tempfile.TemporaryDirectory() as t:
 d=pathlib.Path(t);remote=d/'fake-remote';remote.mkdir();fake=d/'fake.py';fake.write_text(FAKE)
 def persist(p,step,h,i):
  q=remote/(i+'-'+p.name);shutil.copyfile(p,q);assert s.sha(q)==h;return dict(step=step,sha256=h,identity_sha=i,verified_private_readback=True,synthetic_only=True)
 ident={'config':{'steps':12000,'kind':'graph'},'fake':True};h=s.digest(ident);o=d/'full';cmd=[sys.executable,str(fake),str(o/'child'),'12000']
 with s.SegmentGuard(o,ident,h,False,validator) as g:
  assert g.run_segment(cmd,persist)['step']==1000
  reject(lambda:s.SegmentGuard(o,ident,h,True,validator))
 with s.SegmentGuard(o,ident,h,True,validator) as g:assert g.run_segment(cmd,persist)['step']==2000
 # verified explicit restoration if active child file absent
 (o/'child/checkpoint.pt').unlink()
 with s.SegmentGuard(o,ident,h,True,validator) as g:assert g.run_segment(cmd,persist)['step']==3000
 reject(lambda:s.SegmentGuard(o,ident,h,False,validator))
 reject(lambda:s.SegmentGuard(o,{'config':{'steps':12000,'kind':'tform'},'fake':True},h,True,validator))
 q=o/'generations/checkpoint-000004000.pt';q.write_text('orphan');reject(lambda:s.SegmentGuard(o,ident,h,True,validator));q.unlink()
 p=o/'child/checkpoint.pt';bb=p.read_bytes();p.write_text('{"step":4000}');reject(lambda:s.SegmentGuard(o,ident,h,True,validator));p.write_bytes(bb)
 p=o/'generations/checkpoint-000001000.pt';bb=p.read_bytes();p.write_text('corrupt');reject(lambda:s.SegmentGuard(o,ident,h,True,validator));p.write_bytes(bb)
 with s.SegmentGuard(o,ident,h,True,validator) as g:
  reject(lambda:g.run_segment(cmd,lambda *_:{'sha256':'bad','step':4000,'identity_sha':h,'verified_private_readback':True}))
 reject(lambda:s.SegmentGuard(o,ident,h,True,validator)) # orphan after failed persist
 probe={'config':{'steps':200,'kind':'tform'},'fake':True};ph=s.digest(probe);po=d/'probe';pc=[sys.executable,str(fake),str(po/'child'),'200']
 with s.SegmentGuard(po,probe,ph,False,validator) as g:
  assert g.run_segment(pc,persist)['step']==200;reject(lambda:g.run_segment(pc,persist))
 reject(lambda:s.SegmentGuard(po,ident,h,True,validator))
 print('FAKE-ONLY external segment PASS; clean yield/resume, restoration, 200 separate, corrupt/orphan/collision/config/persist failure rejected')
