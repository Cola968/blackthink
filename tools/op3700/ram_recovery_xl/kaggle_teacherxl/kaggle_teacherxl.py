"""Private Teacher XL wrapper, inactive until Opus/owner/holdout actual joint admission.
No training or CUDA allocation in default dry-run. No external transfer or network code."""
import argparse,hashlib,json,math,os,pathlib,random,time,sys
import numpy as np
import torch
import xl_resume as C
import importlib.util
_xspec=importlib.util.spec_from_file_location('blackthink_xl_pinned',pathlib.Path(__file__).resolve().parent/'xl/xl.py')
X=importlib.util.module_from_spec(_xspec);_xspec.loader.exec_module(X)
SCOPE='PRIVATE_KAGGLE_OWN_BLACKTHINK_XL_CP_ONLY'
TRAINER='61dfe295799633de656ae55ad3c7c15aaac34ba8'
def gitblob(p):
    data=pathlib.Path(p).read_bytes();return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def need(x,msg):C.need(x,msg)
def pin_list(paths,expected):
    need(len(paths)==len(expected) and bool(paths),'missing expected file inventory')
    pins=[C.pin(p,True) for p in paths];need(pins==expected,'pack order/count/SHA mismatch');return pins
def check_files(m,root,pack,examdir):
    need(m['scope']==SCOPE and m['admitted']==True,'no jointly admitted run')
    need(m['owner_message']=='Sentinel_9a043fc12d0c81918877d087bef55cbe','owner scope mismatch')
    need(m['trainer_git_blob']==TRAINER and gitblob(root/'xl/xl.py')==TRAINER,'trainer source pin')
    for f in ('train_a4.py','train_thr.py','wdl_rule.py','xl_resume.py','kaggle_teacherxl.py'):
        need(C.pin(root/f)==m['code'][f],'code pin: '+f)
    for k in ('opus_ack','holdout_receipt','pack_manifest'):
        f=root/m[k]['name'];need(C.pin(f)==m[k],k+' pin mismatch')
    tr=sorted(pack.glob('t*.btd')); ev=[examdir/x['name'] for x in m['identity']['exam']]
    need(len({p.name for p in ev})==len(ev),'duplicate exam names')
    pin_list(tr,m['identity']['train']);pin_list(ev,m['identity']['exam'])
    c=m['identity']['config'];need(c['kind'] in ('graph','tform','ctl768'),'unexpected architecture')
    need(c['lam']==0.0 and c['batch']>0 and c['micro']>0 and c['batch']%c['micro']==0 and c['steps']>0 and c['ckpt_interval']>0 and c['ckpt_seconds']>0 and c['exam_bs']>0 and c['exam_cap']==400000,'training config/lock')
    need(c['precision'] in ('fp32','fp16','bf16') and c['tf32'] is False,'explicit agreed precision required')
    need(c['optimizer']=='AdamW' and c['weight_decay']==0. and c['clip']==1. and c['ema_interval']==10 and c['ema_rate']==.01 and c['schedule']=='original_xl_warmup1000_cosine005','training math mismatch')
    need(c['fused'] is True and c['seed']>=0 and c['lr']>0 and c['reg']>=0,'training config')
    need(m['identity']['code']==m['code'] and m['identity']['trainer_git_blob']==TRAINER and m['identity']['opus_ack_sha']==m['opus_ack']['sha256'] and m['identity']['holdout_sha']==m['holdout_receipt']['sha256'] and m['identity']['pack_manifest_sha']==m['pack_manifest']['sha256'],'identity provenance mismatch')
    need(C.digest(m['identity'])==m['identity_sha'],'identity checksum')
    need(sum(f['rows'] for f in m['identity']['train'])>=c['batch'],'pack too small')
    return tr,ev,c
def runtime():
    need(torch.cuda.is_available() and torch.cuda.device_count()==1,'one allocated CUDA device required, no CPU fallback')
    d=torch.cuda.get_device_properties(0)
    return dict(torch=str(torch.__version__),cuda=str(torch.version.cuda),cudnn=torch.backends.cudnn.version(),device=d.name,capability=list(torch.cuda.get_device_capability(0)),total_memory=d.total_memory,deterministic=torch.are_deterministic_algorithms_enabled(),threads=torch.get_num_threads())
def perm_sha(p):
    h=hashlib.sha256()
    for q in p.split(1<<20):h.update(q.detach().cpu().contiguous().numpy().astype('<i4',copy=False).tobytes())
    return h.hexdigest()
def run(m,root,pack,examdir,out,grant,seconds,resume):
    tr,ev,c=check_files(m,root,pack,examdir)
    need(grant==dict(status='ROOT_AUTHORIZED_PRIVATE_KAGGLE_XL',identity_sha=m['identity_sha'],segment_seconds=seconds,resume=resume,out=str(out.resolve())),'grant mismatch')
    need(0<seconds<=9*3600,'bounded session')
    torch.set_num_threads(1); X.DEV='cuda';torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    rt=runtime();need(rt==m['identity']['runtime'],'runtime identity mismatch, no silent substitution')
    need('T4' in rt['device'],'unexpected device')
    precision=c['precision'];need(precision!='bf16' or rt['capability'][0]>=8,'native BF16 unavailable')
    amp=precision!='fp32';dtype={'fp16':torch.float16,'bf16':torch.bfloat16,'fp32':torch.float32}[precision]
    use_scaler=precision=='fp16';need(c['scaler']==use_scaler,'explicit scaler configuration required')
    if use_scaler:
        sd=c['scaler_config'];need(set(sd)=={'init_scale','growth_factor','backoff_factor','growth_interval'},'scaler config not pinned')
        scaler=torch.amp.GradScaler('cuda',**sd)
    else:scaler=None
    def forward(net,r):
        with torch.autocast('cuda',dtype,enabled=amp and isinstance(net,(X.Graph,X.Tform))):y=net(r)
        return y.float()
    def predict(net,r,bs):
        net.eval()
        with torch.no_grad():return torch.cat([torch.sigmoid(forward(net,r[i:i+bs])) for i in range(0,len(r),bs)])
    X.A.R.require(0)
    out.mkdir(parents=True,exist_ok=True)
    with C.Checkpoints(out,m['identity'],m['identity_sha'],resume) as ck:
        need(not (out/'teacher.pt').exists() and not (out/'result.json').exists(),'final artifact already exists; verify separately')
        n=sum(p['rows'] for p in m['identity']['train']); per=n//c['batch']
        data=torch.empty((n,32),dtype=torch.uint8,device='cuda');i=0
        for f in tr:
            x=X.rows(f,None);data[i:i+len(x)]=x;i+=len(x)
        need(i==n,'row count after load');pin_list(tr,m['identity']['train']);pin_list(ev,m['identity']['exam'])
        torch.manual_seed(c['seed']);random.seed(c['seed']);np.random.seed(c['seed'])
        model=X.make(c['kind'],c['seed']).to('cuda');opt=torch.optim.AdamW(model.parameters(),lr=c['lr'],weight_decay=0.,fused=True)
        ema={k:v.detach().clone() for k,v in model.state_dict().items()};step=0;pe=-1;perm=None;tot=torch.zeros((),device='cuda');used=0.
        def newperm(e):return torch.randperm(n,device='cuda',generator=torch.Generator('cuda').manual_seed(c['seed']*1000+e),dtype=torch.int32)
        if resume:
            old=ck.load('cuda');model.load_state_dict(old['model']);opt.load_state_dict(old['opt']);ema=old['ema'];step=old['step'];used=old['used'];pe=old['pe'];tot=old['tot'].to('cuda')
            need(step>0 and pe==(step-1)//per,'epoch identity')
            perm=newperm(pe);need(perm_sha(perm)==old['perm_sha'],'sampler order mismatch')
            if scaler:scaler.load_state_dict(old['scaler'])
            else:need(old['scaler'] is None,'unexpected scaler')
            C.restore_rng(old['rng'])
        began=time.monotonic();last_ck=began;initial_step=step;start_time=time.time()-used;model.train()
        # At segment boundary consume only steps completed, never pretend a timeout was a step.
        def checkpoint():
            nonlocal last_ck
            if ck.last==step:return
            need(perm is not None and pe==(step-1)//per,'checkpoint epoch')
            torch.cuda.synchronize()
            h=ck.save(dict(model=model.state_dict(),opt=opt.state_dict(),ema=ema,step=step,used=time.time()-start_time,pe=pe,perm_sha=perm_sha(perm),tot=tot,rng=C.rng(),scaler=scaler.state_dict() if scaler else None))
            last_ck=time.monotonic();print(json.dumps(dict(event='checkpoint',step=step,sha256=h)),flush=True)
        while step<c['steps']:
            if time.monotonic()-began>=seconds-30:
                if step>initial_step:checkpoint()
                print(json.dumps(dict(event='segment_checkpoint_stop',step=step)),flush=True);return
            e,k=divmod(step,per)
            if e!=pe:perm=newperm(e);pe=e
            lr=c['lr']*min(1,(step+1)/1000)*(.005+.995*.5*(1+math.cos(math.pi*step/c['steps'])))
            for g in opt.param_groups:g['lr']=lr
            r=data[perm[k*c['batch']:(k+1)*c['batch']].long()];opt.zero_grad(set_to_none=True)
            for q in r.split(c['batch']//c['micro']):
                t,_,_=X.target(q);l=((torch.sigmoid(forward(model,q))-t)**2).sum()/len(r);loss=l+c['reg']*model.act*len(q)/len(r)
                need(bool(torch.isfinite(loss)),'nonfinite loss; hold previous checkpoint')
                (scaler.scale(loss) if scaler else loss).backward();tot+=l.detach()
            if scaler:scaler.unscale_(opt)
            gnorm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            need(bool(torch.isfinite(gnorm)),'nonfinite gradient; hold previous checkpoint')
            if scaler:scaler.step(opt);scaler.update()
            else:opt.step()
            step+=1
            if step%10==0:
                with torch.no_grad():torch._foreach_lerp_(list(ema.values()),list(model.state_dict().values()),.01)
            if step%500==0 or step==c['steps']:
                torch.cuda.synchronize(); print(json.dumps(dict(event='step',step=step,loss=tot.item()/(step%500 or 500),segment_pos_s=(step-initial_step)*c['batch']/max(1e-6,time.monotonic()-began),peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved())),flush=True);tot.zero_()
            if step%c['ckpt_interval']==0 or time.monotonic()-last_ck>=c['ckpt_seconds'] or step==c['steps']:checkpoint()
        pin_list(tr,m['identity']['train']);pin_list(ev,m['identity']['exam']);model.load_state_dict(ema)
        report=dict(identity_sha=m['identity_sha'],step=step,train_seconds=time.time()-start_time,train_rows=n,exam={})
        for f in ev:
            r=X.rows(f,c['exam_cap']);report['exam'][f.stem]=X.score(predict(model,r,c['exam_bs']),r,X.valued(f))
        # Publish once, never overwrite a final output.
        t=out/'teacher.pt.tmp'
        with t.open('xb') as f:torch.save(dict(kind=c['kind'],model=ema,identity=m['identity'],identity_sha=m['identity_sha']),f);f.flush();os.fsync(f.fileno())
        os.link(t,out/'teacher.pt');t.unlink();C.syncdir(out);report['teacher_sha']=C.sha(out/'teacher.pt')
        C.json_atomic(out/'result.json',report);print(json.dumps(report),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=pathlib.Path,required=True);p.add_argument('--manifest-sha',required=True);p.add_argument('--pack',type=pathlib.Path,required=True);p.add_argument('--examdir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--run',action='store_true');p.add_argument('--grant',type=pathlib.Path);p.add_argument('--grant-sha');p.add_argument('--resume',action='store_true');p.add_argument('--seconds',type=int,default=300);a=p.parse_args()
    need(C.sha(a.manifest)==a.manifest_sha,'manifest SHA');m=json.loads(a.manifest.read_text());root=pathlib.Path(__file__).resolve().parent
    if not a.run:
        tr,ev,c=check_files(m,root,a.pack,a.examdir);print(json.dumps(dict(status='DRY_RUN_NO_GPU',kind=c['kind'],train_files=len(tr),exam_files=len(ev),identity_sha=m['identity_sha'])));return
    need(a.grant and a.grant_sha and C.sha(a.grant)==a.grant_sha,'separate exact launch grant')
    run(m,root,a.pack,a.examdir,a.out,json.loads(a.grant.read_text()),a.seconds,a.resume)
if __name__=='__main__':main()
