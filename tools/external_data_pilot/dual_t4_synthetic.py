# Synthetic-only benchmark: no source/data/checkpoints, one timed session.
import os,time,shutil,subprocess,concurrent.futures,torch,psutil
import torch.nn as nn
import torch.nn.functional as F
print('CPU logical/affinity',os.cpu_count(),len(os.sched_getaffinity(0)),'RAM GiB',psutil.virtual_memory().total/2**30,'disk GiB',tuple(round(x/2**30,2) for x in shutil.disk_usage('/kaggle/working')),flush=True)
print(subprocess.check_output(['nvidia-smi','--query-gpu=index,name,memory.total,driver_version','--format=csv']).decode(),flush=True)
assert torch.cuda.device_count()==2
print('torch',torch.__version__, 'cuda',torch.version.cuda,flush=True)
B=2048; K=24; N=4096; steps=20
def worker(d,h):
    with torch.cuda.device(d):
        dev=torch.device('cuda',d)
        g=torch.Generator(device=dev).manual_seed(7)
        x=torch.randint(N,(B,K),device=dev,generator=g)
        y=torch.rand(B,1,device=dev,generator=g)
        emb=nn.EmbeddingBag(N,h,mode='sum').to(dev)
        head=nn.Sequential(nn.Linear(h,32),nn.ReLU(),nn.Linear(32,1)).to(dev)
        opt=torch.optim.AdamW(list(emb.parameters())+list(head.parameters()),lr=2e-5)
        def step():
            opt.zero_grad(set_to_none=True)
            q=head(emb(x).clamp(0,1)); loss=F.mse_loss(q.sigmoid(),y);loss.backward();opt.step()
        for _ in range(3): step()
        torch.cuda.synchronize(d); t=time.monotonic()
        for _ in range(steps): step()
        torch.cuda.synchronize(d); elapsed=time.monotonic()-t
        return (d,h,round(elapsed,4),round(steps/elapsed,3),round(B*steps/elapsed,1),torch.cuda.max_memory_allocated(d))
for h in (512,768):
    one=worker(0,h);print('single gpu,H,seconds,steps/s,rows/s,allocated bytes',one,flush=True)
    t=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        dual=list(pool.map(lambda d:worker(d,h),(0,1)))
    elapsed=time.monotonic()-t
    print('dual independent',dual,'aggregate wall rows/s incl init',round(2*B*steps/elapsed,1),'wall_sec',round(elapsed,3),flush=True)
print('DONE SYNTHETIC ONLY',flush=True)
