"""Generate a review-only isolated candidate from the exact pinned ZIP. Never launches it."""
import ast,hashlib,zipfile,sys,pathlib,difflib
z=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);assert hashlib.sha256(z.read_bytes()).hexdigest()=='1c9ecec60be64b53bdf8ae8c33c06cb70e306b632dc934af01f5302abe6afd39'
with zipfile.ZipFile(z) as f:raw=f.read('xl/xl.py')
assert hashlib.sha256(raw).hexdigest()=='8ed05d021de61b850044ebefe1769f199986dd843bd105e40c1df37e45c89884'
s=raw.decode();source=s
def rep(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
rep('def run(net, r):\n    with torch.autocast(DEV, torch.bfloat16,','AMP_DTYPE = torch.bfloat16\n\ndef run(net, r):\n    with torch.autocast(DEV, AMP_DTYPE,')
rep('def train(o):\n    A.R.require','''def train(o):
    global AMP_DTYPE
    fp16=o.precision=='fp16'; AMP_DTYPE=torch.float16 if fp16 else torch.bfloat16
    if fp16:
        import re
        if DEV!='cuda' or o.kind not in ('graph','tform') or torch.cuda.device_count()!=1 or not re.fullmatch('[0-9a-f]{64}',o.fp16_approval_sha or '') or o.exam or o.lam!=0 or o.batch!=16384 or o.micro not in (4,8): raise RuntimeError('FP16 explicit admission/config required; approval SHA alone is not authorization')
    elif o.fp16_approval_sha: raise RuntimeError('unexpected FP16 approval in BF16 run')
    scaler=torch.amp.GradScaler('cuda',init_scale=65536.,growth_factor=2.,backoff_factor=.5,growth_interval=2000,enabled=fp16)
    attempted=skipped=streak=0; train_only=0.;peak_alloc=peak_res=0;last_loss=None
    A.R.require''')
rep('    data = torch.empty((sum(f.stat().st_size // 32 for f in tr), 32), dtype=torch.uint8, device=DEV); i = 0','''    if fp16: torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); load_t0=time.perf_counter()
    data = torch.empty((sum(f.stat().st_size // 32 for f in tr), 32), dtype=torch.uint8, device=DEV); i = 0''')
rep('    n = len(data); net = make','''    if fp16:
        torch.cuda.synchronize(); load_seconds=time.perf_counter()-load_t0; load_alloc=torch.cuda.max_memory_allocated();load_reserved=torch.cuda.max_memory_reserved()
        if i!=len(data):raise RuntimeError('load row count mismatch')
        print('FP16_LOAD',json.dumps(dict(rows=i,seconds=load_seconds,rows_per_s=i/load_seconds,allocated=load_alloc,reserved=load_reserved)),flush=True)
    n = len(data); net = make''')
old="    if ck.exists(): c = torch.load(ck, map_location=DEV, weights_only=True); net.load_state_dict(c['model']); opt.load_state_dict(c['opt']); ema, step, used = c['ema'], c['step'], c['used']; print('resumed at', step, flush=True)"
rep(old,'''    if ck.exists():
        c=torch.load(ck,map_location=DEV,weights_only=True)
        if fp16:
            if set(c)!={'model','opt','ema','step','used','amp'} or not c['amp']['scaler'] or c['amp']['precision']!='fp16' or c['amp']['micro']!=o.micro or c['amp']['steps']!=o.steps or c['amp']['approval_sha']!=o.fp16_approval_sha:raise RuntimeError('incompatible FP16 checkpoint')
            v=c['amp'];attempted,skipped,train_only,peak_alloc,peak_res,last_loss=v['attempted'],v['skipped'],v['train_only'],v['peak_alloc'],v['peak_reserved'],v['last_loss'];scaler.load_state_dict(v['scaler'])
            if attempted-skipped!=c['step']:raise RuntimeError('attempted/successful inconsistency')
        elif 'amp' in c:raise RuntimeError('FP16 checkpoint in BF16 run')
        net.load_state_dict(c['model']);opt.load_state_dict(c['opt']);ema,step,used=c['ema'],c['step'],c['used'];print('resumed at',step,flush=True)''')
rep('    while step < o.steps:', '    if fp16: torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); seg_t0=time.perf_counter()\n    while step < o.steps:')
a=s.index('        r = data[perm[');b=s.index('        if step % 10 == 0:',a);old=s[a:b]
new='''        r = data[perm[k * o.batch:(k + 1) * o.batch].long()]
        if fp16:
            trial=torch.zeros((),device=DEV);opt.zero_grad(set_to_none=True)
            for q in r.split(o.batch // o.micro):
                t,w,ok=target(q);t=torch.where(ok,t*(1-o.lam)+w*o.lam,t)
                l=((torch.sigmoid(run(net,q))-t)**2).sum()/len(r);objective=l+o.reg*net.act.float()*len(q)/len(r)
                if not torch.isfinite(objective).item():raise RuntimeError('nonfinite FP16 forward/loss')
                scaler.scale(objective).backward();trial+=l.detach()
            attempted+=1;scaler.unscale_(opt);grad=[p.grad for p in net.parameters() if p.grad is not None]
            if len(grad)!=sum(p.requires_grad for p in net.parameters()):raise RuntimeError('missing gradients')
            good=torch.stack([torch.isfinite(g).all() for g in grad]).all().item();before=scaler.get_scale()
            if good:nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            scaler.step(opt);scaler.update();after=scaler.get_scale()
            if not good:
                if not (after<before and after>0):raise RuntimeError('expected scaler skip/backoff missing')
                skipped+=1;streak+=1;print(f'FP16_SKIP accepted_step={step} attempted={attempted} skipped={skipped} scale={before}->{after}',flush=True)
                if streak>8:raise RuntimeError('too many consecutive FP16 retries')
                continue
            if after<before:raise RuntimeError('unexpected scaler skip')
            streak=0;tot+=trial;step+=1
        else:
'''+''.join('    '+x+'\n' for x in old.replace('r = data[perm[k * o.batch:(k + 1) * o.batch].long()]; ', '',1).rstrip('\n').splitlines())
rep(old,new)
rep("        if step % 500 == 0 or step == o.steps: print(f'step {step} loss {tot.item() / (step % 500 or 500):.6f} {step * o.batch / (time.time() - t0) / 1e3:.0f} kpos/s', flush=True); tot.zero_(); assert math.isfinite(l.item())", "        if step % 500 == 0 or step == o.steps: last_loss=tot.item()/(step%500 or 500); print(f'step {step} loss {last_loss:.6f} {step * o.batch / (time.time() - t0) / 1e3:.0f} kpos/s', flush=True); tot.zero_(); assert math.isfinite(l.item())")
rep("        if step % 1000 == 0 or step == o.steps: torch.save(dict(model=net.state_dict(), opt=opt.state_dict(), ema=ema, step=step, used=time.time() - t0), str(ck) + '.tmp'); os.replace(str(ck) + '.tmp', ck)",'''        if step % 1000 == 0 or step == o.steps:
            state=dict(model=net.state_dict(),opt=opt.state_dict(),ema=ema,step=step,used=time.time()-t0)
            if fp16:
                torch.cuda.synchronize();train_only+=time.perf_counter()-seg_t0;peak_alloc=max(peak_alloc,torch.cuda.max_memory_allocated());peak_res=max(peak_res,torch.cuda.max_memory_reserved())
                if attempted-skipped!=step or not all(torch.isfinite(v).all().item() and torch.isfinite(ema[k]).all().item() for k,v in net.state_dict().items()):raise RuntimeError('checkpoint numerical integrity')
                state['amp']=dict(precision='fp16',scaler=scaler.state_dict(),attempted=attempted,skipped=skipped,train_only=train_only,peak_alloc=peak_alloc,peak_reserved=peak_res,last_loss=last_loss,micro=o.micro,steps=o.steps,approval_sha=o.fp16_approval_sha)
            torch.save(state,str(ck)+'.tmp');os.replace(str(ck)+'.tmp',ck)
            if fp16:torch.cuda.synchronize();seg_t0=time.perf_counter()''')
rep("    for f in o.exam: r = rows(f); R['exam'][Path(f).stem] = score(predict(net, r), r, valued(f))",'''    if fp16:R['amp_measurements']=dict(load_seconds=load_seconds,load_rows_per_s=n/load_seconds,max_load_allocated_bytes=load_alloc,max_load_reserved_bytes=load_reserved,train_only_seconds=train_only,attempted_steps=attempted,skipped_steps=skipped,successful_steps=step,attempted_positions=attempted*o.batch,successful_positions=step*o.batch,success_pos_s=step*o.batch/train_only,attempted_pos_s=attempted*o.batch/train_only,max_train_allocated_bytes=peak_alloc,max_train_reserved_bytes=peak_res,initial_scale=65536.,final_scale=scaler.get_scale(),last_training_mse=last_loss,validation='OPUS_LOCAL_ONLY_PENDING')
    for f in o.exam: r = rows(f); R['exam'][Path(f).stem] = score(predict(net, r), r, valued(f))''')
rep("a('--seed', type=int, default=1); train(p.parse_args())","a('--seed', type=int, default=1); a('--precision', choices=('bf16','fp16'), default='bf16'); a('--fp16-approval-sha'); train(p.parse_args())")
ast.parse(s);assert s!=source;out.mkdir(exist_ok=True);p=out/'xl_fp16_REVIEW_ONLY.py';p.write_text(s);(out/'fp16_review.diff').write_text(''.join(difflib.unified_diff(source.splitlines(True),s.splitlines(True),fromfile='original/xl.py',tofile='review/xl.py')));print('SYNTAX PASS, REVIEW ONLY, no Torch execution',hashlib.sha256(p.read_bytes()).hexdigest())
