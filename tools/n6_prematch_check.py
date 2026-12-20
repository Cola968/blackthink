"""Pre-match package check for the frozen combination (exe af5fc64c + A11W + defaults): identity, autoload, missing/corrupt-net warning, perft/UCI/options QA."""
import hashlib, json, os, re, subprocess, sys, time, shutil
W=r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'; R=W+r'\gen2-run'; P=R+r'\release-test'
sys.path.insert(0, W+r'\bt-nr\tools')
from n6_leases import Lease
PK=P+'\\'+os.environ.get('BT_PKG','pkg-a11w'); EXE=PK+r'\blackthink.exe'; NET=PK+r'\blackthink.bnn'
_F=json.load(open(P+'\\'+os.environ.get('BT_FROZEN','frozen.json'))); EXPECT={'exe':_F['exe_sha256'],'net':_F['net_sha256']}
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
res={'time':time.strftime('%F %T')}
res['identity']={'exe':sha(EXE)==EXPECT['exe'],'net':sha(NET)==EXPECT['net'],'net_equals_champion_a11w':sha(NET)==sha(R+'\\champions\\'+os.environ.get('BT_CHAMP','h512-a11w.bnn')),'exe_sha':sha(EXE),'net_sha':sha(NET)}
def uci(exe,cmds,opts=(),cwd=None):
    p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,cwd=cwd,bufsize=1); out=[]
    def w(x): p.stdin.write(x+'\n'); p.stdin.flush()
    def until(tag):
        for l in p.stdout:
            out.append(l)
            if l.strip()==tag or l.startswith(tag): return
    w('uci'); until('uciok')
    for o in opts: k,v=o.split('=',1); w(f'setoption name {k} value {v}')
    for c in cmds:
        w(c)
        if c=='isready': until('readyok')
        if c.startswith('go'): until('bestmove')
    w('quit'); p.wait(30); return ''.join(out)
FENS=['rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1','r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1','8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1','r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10','6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1','r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4','4k3/8/8/8/8/8/4P3/4K3 w - - 0 1','r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1']
def sig(out):
    r=[]; cur=None
    for l in out.splitlines():
        if l.startswith('info') and ' score ' in l and ' nodes ' in l: cur=re.search(r'score (\w+ -?\d+).* nodes (\d+)',l).groups()
        if l.startswith('bestmove'): r.append((l.split()[1],)+cur)
    return r
def run_fens(opts,cwd=None):
    cmds=[]; 
    for f in FENS: cmds+=['ucinewgame','position fen '+f,'isready','go depth 9']
    return sig(uci(EXE,cmds,['Hash=16','Threads=1']+list(opts),cwd))
with Lease(R,'cpu_fixed',units=1,owner='prematch_check',note='package identity/autoload/QA before R0/R3',max_hold=3600,timeout=1800):
    a=run_fens([]); b=run_fens(['EvalFile='+NET])
    res['autoload_vs_evalfile']={'positions':len(a),'differences':sum(1 for x,y in zip(a,b) if x!=y)}
    cl=run_fens(['EvalFile=<empty>']); res['autoload_is_nnue_not_classical']=sum(1 for x,y in zip(a,cl) if x!=y)
    T=P+r'\nonet3'; shutil.rmtree(T,ignore_errors=True); os.makedirs(T); shutil.copy(EXE,T)
    q='position startpos\nisready\ngo depth 5'
    res['missing_net_warning']='WARNING: no blackthink.bnn' in uci(T+r'\blackthink.exe',['isready','position startpos','go depth 5'])
    open(T+r'\blackthink.bnn','wb').write(open(NET,'rb').read()[:4000]); res['corrupt_net_warning']='WARNING: blackthink.bnn next to the executable is invalid' in uci(T+r'\blackthink.exe',['isready','position startpos','go depth 5'])
    res['valid_net_silent']='WARNING' not in uci(EXE,['isready','position startpos','go depth 5'])
    shutil.rmtree(T,ignore_errors=True)
    r=subprocess.run([W+r'\pytorch-v05-cu132\Scripts\python.exe',W+r'\bt-qa\tools\n6_qa.py','--a',W+r'\release-candidate-v06\package\blackthink.exe','--b',EXE,'--net',NET,'--only','perft,proto,options'],capture_output=True,text=True,timeout=3000)
    open(P+'\\'+os.environ.get('BT_OUT','prematch-check.json')+'.qa.txt','w').write(r.stdout+r.stderr); res['qa_exit']=r.returncode; res['qa_tail']=[l[:160] for l in r.stdout.splitlines()[-8:]]
res['id_name_ok']=('id name '+_F.get('id_name','Blackthink 0.6.0')) in uci(EXE,[]); res['all_ok']=all([res['id_name_ok'],res['identity']['exe'],res['identity']['net'],res['identity']['net_equals_champion_a11w'],res['autoload_vs_evalfile']['differences']==0,res['autoload_is_nnue_not_classical']>0,res['missing_net_warning'],res['corrupt_net_warning'],res['valid_net_silent'],res['qa_exit']==0])
json.dump(res,open(P+'\\'+os.environ.get('BT_OUT','prematch-check.json'),'w'),indent=1); print(json.dumps(res,indent=1))
