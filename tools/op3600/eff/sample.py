"""where does the engine spend its time? samples the instruction pointer of our own process: sample.py EXE NET SECONDS"""
import ctypes as T,ctypes.wintypes as w,subprocess,sys,time,collections,re
k=T.WinDLL('kernel32',use_last_error=True); ps=T.WinDLL('psapi'); exe,net,sec=sys.argv[1],sys.argv[2],float(sys.argv[3])
class TE(T.Structure): _fields_=[('s',w.DWORD),('u',w.DWORD),('tid',w.DWORD),('pid',w.DWORD),('b',w.LONG),('d',w.LONG),('f',w.DWORD)]
p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,text=True)
FEN=['r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10','r1bq1rk1/pp2bppp/2n1pn2/3p4/3P1B2/2NBPN2/PP3PPP/R2QK2R w KQ - 0 9','2r3k1/pp3ppp/4p3/3pP3/1P1P4/P4N2/5PPP/2R3K1 w - - 0 25','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1']
p.stdin.write(f'setoption name EvalFile value {net}\nsetoption name Hash value 16\n'+''.join(f'position fen {f}\ngo movetime {int(sec*250)}\n' if 0 else '' for f in FEN)); p.stdin.flush()
k.OpenProcess.restype=k.OpenThread.restype=k.CreateToolhelp32Snapshot.restype=w.HANDLE; k.SuspendThread.argtypes=k.ResumeThread.argtypes=[w.HANDLE]; k.GetThreadContext.argtypes=[w.HANDLE,T.c_void_p]; k.CloseHandle.argtypes=[w.HANDLE]; ps.EnumProcessModules.argtypes=[w.HANDLE,T.c_void_p,w.DWORD,T.c_void_p]; k.Thread32First.argtypes=k.Thread32Next.argtypes=[w.HANDLE,T.c_void_p]
h=k.OpenProcess(0x410,0,p.pid); time.sleep(.4); m=(T.c_void_p*64)(); n=w.DWORD(); assert ps.EnumProcessModules(h,m,T.sizeof(m),T.byref(n)); base=m[0]; R=collections.Counter(); buf=T.create_string_buffer(1232+16); ad=(T.addressof(buf)+15)&~15; H={}
def threads():
    s=k.CreateToolhelp32Snapshot(4,0); e=TE(); e.s=T.sizeof(e); ok=k.Thread32First(s,T.byref(e))
    while ok:
        if e.pid==p.pid and e.tid not in H: H[e.tid]=k.OpenThread(0x4A,0,e.tid)
        ok=k.Thread32Next(s,T.byref(e))
    k.CloseHandle(s)
for f in FEN:
    p.stdin.write(f'position fen {f}\ngo movetime {int(sec*250)}\n'); p.stdin.flush(); time.sleep(.05); threads(); t=time.time()
    while time.time()-t<sec/4-.1:
        for x in H.values():
            if k.SuspendThread(x)==0xffffffff: continue
            T.c_uint32.from_address(ad+48).value=0x100001
            if k.GetThreadContext(x,ad): R[T.c_uint64.from_address(ad+248).value-base]+=1
            k.ResumeThread(x)
        time.sleep(.0008)
p.stdin.write('quit\n'); p.stdin.flush(); p.wait(5); R={a:c for a,c in R.items() if 0<=a<0x400000}; N=sum(R.values()); print('samples in the engine',N)
o=subprocess.run(['llvm-symbolizer','--obj='+exe,'--output-style=JSON','--relative-address','-i'],input='\n'.join(hex(a) for a in R),capture_output=True,text=True).stdout; import json; I,O,L=collections.Counter(),collections.Counter(),collections.Counter()
for (a,c),l in zip(R.items(),o.splitlines()):
    s=json.loads(l).get('Symbol') or [{'FunctionName':'?'}]; g=lambda z:re.sub(r'\(.*','',z.get('FunctionName') or '?').replace('bt::',''); I[g(s[0])]+=c; L[f"{(s[0].get('FileName') or '?').replace(chr(92),'/').split('/')[-1]}:{s[0].get('Line')}"]+=c
    for z in {g(z) for z in s}: O[z]+=c
print('innermost'); [print(f'  {100*c/N:5.1f} %  {f}') for f,c in I.most_common(26)]; print('including inlined callees'); [print(f'  {100*c/N:5.1f} %  {f}') for f,c in O.most_common(18)]; print('lines',[(f,round(100*c/N,1)) for f,c in L.most_common(22)])
