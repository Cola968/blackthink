"""is the four-copy bench slowed by shared cores? 1, 2, 4 copies free and 4 copies on four separate physical cores"""
import re,subprocess,threading,ctypes,statistics as st
from pathlib import Path
W=Path(__file__).resolve().parents[4]; S=W/'stockfish10/stockfish10-x64-popcnt.exe'; k=ctypes.windll.kernel32; k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
def b(o,i,m):
    p=subprocess.Popen([str(S),'bench'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,cwd=S.parent,creationflags=0x08000000|0x4000)
    if m: assert k.SetProcessAffinityMask(int(p._handle),m)
    o[i]=int(re.search(r'Nodes/second\s*:\s*(\d+)',p.communicate()[0])[1])
for name,n,mask in [('1 free',1,None),('2 free',2,None),('4 free',4,None),('4 separate cores',4,lambda i:3<<(4*i)),('4 on two cores',4,lambda i:1<<i)]*2:
    a=[]
    for r in range(2):
        o=[0]*n; t=[threading.Thread(target=b,args=(o,i,mask(i) if mask else 0)) for i in range(n)]; [x.start() for x in t]; [x.join() for x in t]; a+=o
    print(name,a,'factor',round(st.median(a)/1917886,3),flush=True)
