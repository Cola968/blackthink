#!/usr/bin/env python3
"""Exclusive bounded Codespaces research-only gate; not a match or benchmark.
Caller MUST verify account hard $0 blocked paid usage, free quota, existing host
access and exclusive lease. Invoke via GNU timeout 600s, then stop Codespace UI.
No network operations, no training or new data transfers inside this harness.
"""
import argparse, datetime, hashlib, json, os, pathlib, re, signal, socket, subprocess, sys, time, shutil
P=pathlib.Path
BASE='39f631be163c849088ffe4aa9b77fdf59b7fd0fe'
ART='0ee4063101b8b6ce84c08689e785ec529be32312'
NET='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
PATCH='7318c492df956bc8f5452d4e7c1ddba3487c48aee4c0c363bc4ed2f910aaa249'
ARTPATH='research/agent03-tt-upper-hint-20261225/'
FENS=[
'rnb2knr/ppq3pp/4p3/2P2p2/8/8/PPP1PPPP/RNB1KBNR w KQ - 0 6',
'rnbqkb1r/1pppnp2/8/7p/p2P4/2P2N2/PP2PPPP/RN1QKB1R w KQkq - 0 6',
'rnbqkb1r/pp1ppppp/2B5/8/P7/7n/1PPPP3/RNBQK1NR w KQkq - 0 6',
'rnbqk1nr/1p1ppp1p/p1p3p1/8/5P2/PP3N2/2PPP1PP/bNBQKBR1 w kq - 0 6',
'rnb1kbnr/ppp2pp1/4p2p/3p4/3P2Q1/4P2N/PPP2KPP/RNB2B1R w kq d6 0 6',
'rnb1kbnr/1ppp2pp/8/p4p2/3Q3q/1PN4N/P1P1PPPP/R1B1KB1R w KQkq - 1 6',
'3qk1n1/p1p2pp1/8/3p1p2/1r6/1P5P/P2PP3/R1BQKB2 w Q - 0 16',
'r1bk2n1/p1p3pn/1p2p3/8/4P1R1/1PP5/P2P1K2/RNB2B2 w - - 3 16',
'1n2kb1r/rp4pp/7n/p1p1p2P/P6R/6R1/2PPP3/1NBQKB2 w k c6 0 16',
'1nb1kb2/2qppp2/1pp5/8/2PPP2P/P6P/P1Q5/R3KBr1 w Q - 2 16',
'r2qk2r/p1pp4/6p1/4pp1p/8/NP3P1B/2QPb2R/2B1K1N1 b kq - 1 16',
'2n1k2r/3p1p1p/4p3/6p1/1Q6/2R2B1P/3PPP2/2B1K1NR w Kk g6 0 16',
'5k2/1p2ppp1/8/2P5/8/r7/4K3/8 b - - 1 26',
'8/8/6k1/7p/1p2P2P/3R4/1P6/2B2K1R w - - 5 26',
'4k3/7n/np4p1/8/8/b4NPB/1P2P3/4K3 w - - 3 26',
'1n4nr/5k2/8/7p/7p/2N5/2P3PR/6K1 w - - 0 26',
'8/4p1p1/5k2/3pN2p/5P1P/1N6/PP1P4/R3K3 w - - 0 26',
'6n1/8/4k3/7p/3P4/4P2N/2N3PP/6K1 w - - 1 26',
'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2',
'7k/R6p/1K3n2/8/7Q/6r1/8/B7 w - - 0 1',
'4k3/8/2p5/3p4/8/4N3/8/4K3 w - - 0 1',
'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
'4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1']
# These are frozen prior generic technical FENs (18 crossed + 6 technical).
# They are not train/holdout data and not a strength panel.
DIAG=r'''
struct AG03Tag { U64 key=0; std::uint16_t move=0; std::uint8_t hm=0; };
thread_local std::vector<AG03Tag> ag03_tags;
thread_local U64 ag03_trace=1469598103934665603ULL;
thread_local U64 ag03_visits=0,ag03_sent=0,ag03_stored=0,ag03_probed=0,ag03_legal=0,ag03_iir=0;
void ag03_reset(std::size_t n) {
  ag03_tags.assign(n,AG03Tag{}); ag03_trace=1469598103934665603ULL;
  ag03_visits=ag03_sent=ag03_stored=ag03_probed=ag03_legal=ag03_iir=0;
}
static void ag03_mix(U64 v) { ag03_trace=(ag03_trace^v)*1099511628211ULL; }
static void ag03_visit(U64 key,int depth,int ply,int a,int b) {
  ++ag03_visits; ag03_mix(key); ag03_mix(U64(depth)); ag03_mix(U64(ply)); ag03_mix(U64(a)); ag03_mix(U64(b));
}
static std::size_t ag03_index(U64 key) { return key & (ag03_tags.size()-1); }
static void ag03_invalidate(U64 key) {
  if (!ag03_tags.empty()) ag03_tags[ag03_index(key)]={};
}
static bool ag03_marked(U64 key,const TTEntry& e) {
  if (ag03_tags.empty()) return false;
  const auto&t=ag03_tags[ag03_index(key)];
  bool ok=t.move && t.key==key && t.move==e.move && t.hm==e.halfmove;
  if(ok) ++ag03_probed;
  return ok;
}
static void ag03_after_hint(TranspositionTable& tt, U64 key, std::uint8_t hm,
                            Move original, Move actual, int score, int depth, Bound b) {
  if (actual==original || actual==Move()) return;
  ++ag03_sent; TTEntry e;
  if(tt.probe(key,hm,e) && e.tt_move()==actual && e.score==score &&
     e.depth==std::min(depth,127) && e.bound==b) {
    ++ag03_stored; if(!ag03_tags.empty()) ag03_tags[ag03_index(key)]={key,e.move,e.halfmove};
  }
}
'''
DRIVER=r'''
#include "search.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <stdexcept>
using namespace bt;
namespace bt {
struct SearchTestAccess { static void set(Search&s,const std::shared_ptr<const nnue::Network>&n){s.ev_.set_network(n);} };
extern thread_local U64 ag03_trace,ag03_visits,ag03_sent,ag03_stored,ag03_probed,ag03_legal,ag03_iir;
void ag03_reset(std::size_t n);
}
int main(int argc,char**argv){
  if(argc!=5) return 2;
  std::string err; auto n=nnue::load_file(argv[1],err);
  if(!n||n->hidden!=512||n->arch!=2||n->bucket_scheme!=1) throw std::runtime_error("network "+err);
  Position p; if(!p.set_fen(argv[4])) throw std::runtime_error("fen");
  MoveList legal; generate_legal(p,legal); if(!legal.n) throw std::runtime_error("terminal");
  auto ptr=std::make_unique<Search>(64); Search&s=*ptr;
  s.params.pawn_hist=1;s.params.cont_hist=1;s.params.capt_hist=1;s.params.bad_capt_order=2;
  s.params.iir=1;s.params.tt_eval=2;s.params.razor=1;s.params.lmr_adapt=1;s.params.lmr_hist=1;
  s.params.hist_prune=1;s.params.fut_lmr=1;s.params.singular=1;s.params.node_tm=0;
#ifdef AG03_CANDIDATE
  s.params.tt_upper_hint=std::stoi(argv[3]);
#else
  if(std::stoi(argv[3])) return 2;
#endif
  s.apply_params(); SearchTestAccess::set(s,n); ag03_reset(s.tt.entries());
  Limits lim; lim.nodes=std::stoull(argv[2]); auto r=s.run(p,{},lim);
  if(std::find(legal.begin(),legal.end(),r.best)==legal.end()) throw std::runtime_error("illegal bestmove");
  Position replay=p;
  for(Move m:r.pv){MoveList l;generate_legal(replay,l);if(std::find(l.begin(),l.end(),m)==l.end())throw std::runtime_error("illegal PV"); Undo u;replay.make(m,u);}
  if(r.nodes>lim.nodes) throw std::runtime_error("node cap overrun");
  std::cout<<"RESULT\t"<<r.nodes<<'\t'<<r.depth<<'\t'<<r.score<<'\t'<<r.best.str()<<'\t'<<ag03_trace<<'\t'<<ag03_visits;
  for(auto m:r.pv)std::cout<<'\t'<<m.str();std::cout<<'\n';
  std::cout<<"COUNTS\t"<<ag03_sent<<'\t'<<ag03_stored<<'\t'<<ag03_probed<<'\t'<<ag03_legal<<'\t'<<ag03_iir<<'\n';
}
'''
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def need(x,msg):
    if not x: raise RuntimeError(msg)
def replace_once(s,a,b):
    need(s.count(a)==1,'nonunique/missing anchor '+a[:120]);return s.replace(a,b)
def instrument(src,cand):
    s=src.read_text()
    s=replace_once(s,'namespace bt {\n','namespace bt {\n'+DIAG)
    for signature,depth in [('int Search::qsearch(int alpha, int beta, int ply, int known_check) {','-777'),
                             ('int Search::negamax(int depth, int alpha, int beta, int ply, int known_check, bool excluded_line) {','depth')]:
        s=replace_once(s,signature,signature+'\n  ag03_visit(pos_.key(),'+depth+',ply,alpha,beta);')
    q='  tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), 0, b);'
    s=replace_once(s,q,'  ag03_invalidate(pos_.key());\n'+q)
    s=replace_once(s,'  bool tt_hit = false;','  bool ag03_hint_hit=false;\n  bool tt_hit = false;')
    s=replace_once(s,'    tt_hit = true;\n    tt_move = e.tt_move();','    tt_hit = true;\n    ag03_hint_hit=ag03_marked(pos_.key(),e);\n    tt_move = e.tt_move();')
    s=replace_once(s,'  if (params.iir && depth >= 4 && tt_move == Move()) --depth;',
      '  if(ag03_hint_hit && params.iir && depth>=4) ++ag03_iir;\n  if (params.iir && depth >= 4 && tt_move == Move()) --depth;')
    a='  Move first = !(tt_move == Move()) ? tt_move : ply == 0 ? root_pv_move_ : Move();'
    s=replace_once(s,a,a+'\n  if(ag03_hint_hit && std::find(l.begin(),l.end(),first)!=l.end()) ++ag03_legal;')
    if cand:
        a='    tt.store(pos_.key(), std::uint8_t(pos_.halfmove), stored_move, score_to_tt(best, ply), depth, b);'
        s=replace_once(s,a,'    ag03_invalidate(pos_.key());\n'+a+'\n    ag03_after_hint(tt,pos_.key(),std::uint8_t(pos_.halfmove),best_move,stored_move,score_to_tt(best,ply),depth,b);')
    else:
        a='  if (!has_excl && !root_restricted) tt.store(pos_.key(), std::uint8_t(pos_.halfmove), best_move, score_to_tt(best, ply), depth, b);'
        s=replace_once(s,a,'  if (!has_excl && !root_restricted) { ag03_invalidate(pos_.key()); tt.store(pos_.key(),std::uint8_t(pos_.halfmove),best_move,score_to_tt(best,ply),depth,b); }')
    return s

TESTS=('perft','search','parse_root_trace','search_trace_compare','futility_check','uci','see','nnue','nnue_kb','nnue_mirror','tt_halfmove','n6_correctness')
NORMAL=tuple(t for t in TESTS if t!='nnue')
NNUE_TIMEOUT=300
CTEST_ROW=re.compile(r'^\s*(\d+)/(\d+)\s+Test\s+#\s*(\d+):\s+(\S+)\s+\.+\s*(.*?)\s+(\d+(?:\.\d+)?)\s+sec\s*$')
CTEST_SUMMARY=re.compile(r'^\s*\d+%\s+tests passed,\s+(\d+) tests failed out of (\d+)\s*$',re.M)

def parse_ctest(txt,rc,expected):
    """Read every CTest result, including starred failures; fail closed on omissions/dupes/summary mismatch."""
    rows={};ords=set();numbers=set();expected=set(expected)
    for line in txt.splitlines():
        if not re.match(r'\s*\d+/\d+\s+Test\s+#',line):continue
        m=CTEST_ROW.fullmatch(line)
        need(m is not None,'malformed CTest result row: '+line)
        i,total,j,name,status,seconds=m.groups();i,total,j=int(i),int(total),int(j)
        status=status.strip()
        if status.startswith('***'):status=status[3:].strip()
        need(bool(status) and float(seconds)>=0,'empty/bad CTest status')
        need(total==len(expected) and 1<=i<=total,'bad test count/ordinal')
        need(name not in rows and i not in ords and j not in numbers,'duplicate CTest row')
        rows[name]={'status':status,'seconds':float(seconds),'ctest_number':j};ords.add(i);numbers.add(j)
    need(set(rows)==expected and ords==set(range(1,len(expected)+1)),'CTest coverage mismatch '+str(rows))
    sums=CTEST_SUMMARY.findall(txt)
    need(len(sums)==1,'missing or duplicate CTest summary')
    reported_failed,reported_total=map(int,sums[0])
    failed=sum(r['status']!='Passed' for r in rows.values())
    need((reported_failed,reported_total)==(failed,len(expected)),'CTest summary/result mismatch')
    need((rc==0)==(failed==0),'CTest return/status mismatch')
    return rows

def classify_build_futility(rc,txt):
    # This one known untouched GCC13 stdlib/private-macro fixture blocker is narrow.
    if rc==0:return 'PASS'
    if '/c++/13/sstream:' in txt and 'redeclared with different access' in txt and '__xfer_bufptrs' in txt and 'test_futility_check.cpp' in txt:
        return 'IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK'
    return 'UNKNOWN_BUILD_FAILURE'

def regress_gate(futility,normal,nnue):
    statuses={name:row['status'] for name,row in {**normal,**nnue}.items()}
    need(set(statuses)==set(TESTS),'all 12 normal registered tests required')
    need(futility in ('PASS','IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK'),'unknown futility build failure')
    for name,status in statuses.items():
        if status=='Passed':continue
        if name=='futility_check' and status=='Not Run' and futility=='IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK':continue
        raise RuntimeError('unaccepted normal regression blocker '+name+': '+status)
    need((statuses['futility_check']=='Passed')==(futility=='PASS'),'futility outcome incoherent')
    need(statuses['nnue']=='Passed','full untouched NNUE test must pass')
    need(statuses['see']=='Passed','SEE reference test must pass with deterministic dependency')
    return {'futility':futility,'statuses':statuses}

DEP_CHECK=r'''
import hashlib,json,pathlib,sys,chess
p=pathlib.Path(chess.__file__).resolve(strict=True)
root=p.parent
files={}
for f in sorted(root.rglob('*.py')):
    if f.is_symlink():raise RuntimeError('symlinked dependency source')
    files[str(f.relative_to(root))]=hashlib.sha256(f.read_bytes()).hexdigest()
if '__init__.py' not in files:raise RuntimeError('chess package files missing')
print(json.dumps({'python':sys.executable,'python_version':sys.version,'python_binary_sha256':hashlib.sha256(pathlib.Path(sys.executable).read_bytes()).hexdigest(),
 'chess_module':str(p),'chess_version':str(chess.__version__),'chess_files':files},sort_keys=True))
'''
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--repo',type=P,required=True);a.add_argument('--net',type=P,required=True)
    a.add_argument('--out',type=P,required=True);a.add_argument('--lease',required=True)
    a.add_argument('--stage',choices=('baseline','candidate'),required=True)
    a.add_argument('--baseline-receipt',type=P)
    a.add_argument('--python',type=P,default=P(sys.executable))
    a.add_argument('--dependency-path',type=P,help='existing authorized local path with cached installed chess package; no installation/download')
    z=a.parse_args();repo=z.repo.resolve(strict=True);net=z.net.resolve(strict=True);out=z.out.absolute()
    need(bool(re.fullmatch(r'CS-AG03-UPPER-[A-Za-z0-9-]+',z.lease)),'lease format')
    need(os.environ.get('CODESPACES')=='true' and os.environ.get('CODESPACE_NAME'),'must be Codespace')
    need(not out.exists() and not out.is_symlink(),'new scratch only')
    need(out.parent.is_dir() and shutil.disk_usage(out.parent).free>=2*1024**3,'remote free disk floor 2GiB')
    need(sha(net)==NET,'exact own Gen13 SHA mismatch');need(len(FENS)==24 and len(set(FENS))==24,'FEN panel')
    need((z.stage=='candidate')==bool(z.baseline_receipt),'candidate needs verified baseline receipt, baseline must not accept one')
    # Deterministic existing dependency; do not activate venv, install anything, fetch, or probe other machines.
    python=z.python.absolute();need(python.is_file() and os.access(python,os.X_OK),'existing Python interpreter missing')
    os.environ['PYTHONNOUSERSITE']='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    os.environ.pop('PYTHONPATH',None)
    if z.dependency_path:
        dp=z.dependency_path.resolve(strict=True);need(dp.is_dir(),'existing dependency path missing');os.environ['PYTHONPATH']=str(dp)
    start=time.monotonic(); deadline=start+570
    out.mkdir(mode=0o700,parents=False)
    active_pg=None
    def kill_local_group(pg,sig):
        if pg is None:return
        try:os.killpg(pg,sig)
        except ProcessLookupError:pass
    def term_handler(sig,frame):
        kill_local_group(active_pg,signal.SIGKILL)
        raise SystemExit(124)
    signal.signal(signal.SIGTERM,term_handler)
    signal.signal(signal.SIGINT,term_handler)
    def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
    def remaining():return max(1,int(deadline-time.monotonic()))
    def run(name,cmd,cwd=None,allowed=False,inp=None,cap=None):
        nonlocal active_pg
        log=out/(name+'.log')
        need(not log.exists(),'log not new '+name);need(time.monotonic()<deadline,'total wall deadline')
        with log.open('xb') as f:
            p=subprocess.Popen([str(x) for x in cmd],cwd=cwd,stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
            active_pg=p.pid
            try:p.communicate(inp,timeout=min(remaining(),cap or 99999))
            except subprocess.TimeoutExpired:
                kill_local_group(active_pg,signal.SIGTERM)
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:kill_local_group(active_pg,signal.SIGKILL);p.wait()
                f.write(b'\nTIMEOUT\n');rc=124
            else:rc=p.returncode
            finally:
                kill_local_group(active_pg,signal.SIGKILL)
                active_pg=None
        print(name,rc,sha(log),flush=True)
        if not allowed:need(rc==0,name+' failed')
        return rc,log.read_text(errors='replace')
    meta={'lease':z.lease,'utc':utc(),'host':socket.gethostname(),'pid':os.getpid(),'codespace':os.environ['CODESPACE_NAME'],'base':BASE,'net_sha':NET,'patch_sha':PATCH,'args':{k:str(v) for k,v in vars(z).items()},'fen_panel':FENS,'process_budget_s':570,'workers_build':2,'threads_search':1,'stage':z.stage,'runner_sha':sha(P(__file__)),'nnue_ctest_timeout_s':NNUE_TIMEOUT}
    (out/'START.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n');print('ACTUAL_START',json.dumps(meta),flush=True)
    # No git fetch in script: existing local access must already contain exact refs.
    def git_bytes(*args):return subprocess.check_output(['git','-C',str(repo),*args],timeout=remaining())
    for ref in (BASE,ART):need(git_bytes('rev-parse',ref).decode().strip()==ref,'missing exact ref')
    patch=git_bytes('show',ART+':'+ARTPATH+'TT-UPPER-HINT.patch')
    need(hashlib.sha256(patch).hexdigest()==PATCH,'patch digest mismatch')
    receipt=json.loads(git_bytes('show',ART+':'+ARTPATH+'RECEIPT.json'))
    (out/'candidate.patch').write_bytes(patch)
    tracked=[f for f in git_bytes('ls-tree','-r','--name-only',BASE).decode().splitlines()
             if f=='CMakeLists.txt' or f.startswith(('src/','tests/','tools/','scripts/'))]
    need('tests/test_nnue.cpp' in tracked and 'tests/test_see.py' in tracked and 'CMakeLists.txt' in tracked,'source input manifest coverage')
    def source_manifest(src):
        outmap={}
        for f in tracked:
            p=src/f;need(p.is_file() and not p.is_symlink(),'source manifest missing/symlink '+f)
            outmap[f]=sha(p)
        return outmap
    # Preflight before any compilation. Missing chess is a BLOCK, not a passed or tolerated SEE test.
    rc,txt=run('dependency-preflight',[python,'-B','-c',DEP_CHECK],allowed=True,cap=15)
    need(rc==0,'DEPENDENCY_BLOCK: approved existing chess package required before build; no install or transfer')
    dep=json.loads(txt);need(dep['chess_files'] and dep['chess_version'],'dependency receipt incomplete')
    dep['path_override']=os.environ.get('PYTHONPATH')
    dep['python_invoked']=str(python)
    (out/'dependency.json').write_text(json.dumps(dep,sort_keys=True,indent=2)+'\n')
    print('DEPENDENCY',json.dumps(dep,sort_keys=True),flush=True)
    build_targets=['blackthink','test_perft','test_search','test_uci','test_nnue','test_nnue_kb','test_nnue_mirror','test_tt_halfmove','test_n6_correctness']
    sources={};builds={};regress={};manifests={}
    def classify_ctest(folder,arm,futility,normal_rc,nnue_rc):
        normal=parse_ctest((folder/(arm+'-ctest-normal.log')).read_text(),normal_rc,NORMAL)
        nnue=parse_ctest((folder/(arm+'-ctest-nnue.log')).read_text(),nnue_rc,('nnue',))
        print(arm+'-CTEST-STATUS',json.dumps({**normal,**nnue},sort_keys=True),flush=True)
        return regress_gate(futility,normal,nnue)
    def prepare_arm(arm):
        src=out/arm;src.mkdir(mode=0o700);base_tar=out/'base.tar'
        with base_tar.open('xb') as f:
            subprocess.run(['git','-C',str(repo),'archive','--format=tar',BASE],stdout=f,check=True,timeout=remaining())
        run(arm+'-extract',['tar','-xf',str(base_tar),'-C',str(src)])
        for f,w in receipt['base_source_sha256'].items():need(sha(src/'src'/f)==w,'base source mismatch '+f)
        if arm=='candidate':
            run(arm+'-apply',['patch','--batch','--forward','-p1','-i',str(out/'candidate.patch')],src)
            for f,w in receipt['candidate_changed_sha256'].items():need(sha(src/'src'/f)==w,'candidate source mismatch '+f)
        manifests[arm]=source_manifest(src)
        b=out/(arm+'-build');sources[arm]=src;builds[arm]=b
        run(arm+'-cmake',['cmake','-S',src,'-B',b,'-DCMAKE_BUILD_TYPE=Release','-DBT_ENABLE_RESOURCE_TESTS=OFF','-DCMAKE_CXX_FLAGS=-mavx2 -mbmi2','-DPython3_EXECUTABLE='+str(python),'-DBT_PYTHON='+str(python)])
        run(arm+'-build',['cmake','--build',b,'-j2','--target',*build_targets])
        rc,txt=run(arm+'-futility-build',['cmake','--build',b,'-j2','--target','test_futility_check'],allowed=True)
        futility=classify_build_futility(rc,txt);need(futility!='UNKNOWN_BUILD_FAILURE',arm+' unexpected futility compile failure')
        normal_rc,txt=run(arm+'-ctest-normal',['ctest','--test-dir',b,'--output-on-failure','--timeout','30','-E','^nnue$'],allowed=True,cap=150)
        normal=parse_ctest(txt,normal_rc,NORMAL)
        print(arm+'-NORMAL-STATUS',json.dumps(normal,sort_keys=True),flush=True)
        # Fail before expensive NNUE test on unexpected ordinary failure, including missing SEE dependency.
        for name,row in normal.items():
            status=row['status']
            if status=='Passed':continue
            if name=='futility_check' and status=='Not Run' and futility=='IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK':continue
            raise RuntimeError('unaccepted normal regression blocker '+name+': '+status)
        need(remaining()>=NNUE_TIMEOUT+10,'insufficient remaining time for preregistered full NNUE test')
        # Entire original test binary, all 48 checked searches and all other cases unchanged. No shorter variant.
        nnue_rc,txt=run(arm+'-ctest-nnue',['ctest','--test-dir',b,'--output-on-failure','--timeout',str(NNUE_TIMEOUT),'-R','^nnue$'],allowed=True,cap=NNUE_TIMEOUT+8)
        regress[arm]=classify_ctest(out,arm,futility,normal_rc,nnue_rc)
        uci=('uci\nsetoption name EvalFile value '+str(net)+'\nsetoption name Threads value 1\nisready\nquit\n').encode()
        _,txt=run(arm+'-uci',[b/'blackthink'],inp=uci,cap=10)
        need('EvalFile loaded: hidden 512' in txt and 'readyok' in txt,arm+' UCI own net check')
        if arm=='candidate':need('option name TTUpperHint type spin default 0 min 0 max 1' in txt,'candidate option contract')
        need(source_manifest(src)==manifests[arm],arm+' tracked build/test source inputs changed')
        return {'futility_build_rc':rc,'ctest_normal_rc':normal_rc,'ctest_nnue_rc':nnue_rc}
    if z.stage=='baseline':
        rcs=prepare_arm('base')
        lognames=('base-extract','base-cmake','base-build','base-futility-build','base-ctest-normal','base-ctest-nnue','base-uci','dependency-preflight')
        b=builds['base']; src=sources['base']
        filelist=[b/'libbt_core.a',b/'CMakeCache.txt',*[b/x for x in build_targets]]
        if regress['base']['futility']=='PASS':filelist.append(b/'test_futility_check')
        gate={'schema':'AG03_UPPER_BASELINE_GATE_V2','status':'BASELINE_TECHNICAL_GATE_PASS','start_sha256':sha(out/'START.json'),
             'meta':meta,'dep':dep,'rcs':rcs,'regress':regress['base'],'source_files':receipt['base_source_sha256'],'tracked_source_sha256':manifests['base'],
             'build_sha256':{str(p.relative_to(out)):sha(p) for p in filelist},
             'logs_sha256':{name+'.log':sha(out/(name+'.log')) for name in lognames},
             'nnue_timeout_s':NNUE_TIMEOUT,'elapsed_s':time.monotonic()-start,'utc':utc(),
             'games':0,'elo':None,'candidate_started':False}
        (out/'BASELINE-GATE.json').write_text(json.dumps(gate,indent=2,sort_keys=True)+'\n')
        print('BASELINE-GATE',json.dumps(gate,sort_keys=True),flush=True);return
    # Candidate must use the exact prior passed baseline artifacts and raw logs from the same existing host.
    recp=z.baseline_receipt.absolute();need(recp.is_file() and not recp.is_symlink(),'baseline receipt absent')
    old=recp.parent;gate=json.loads(recp.read_text())
    need(gate['schema']=='AG03_UPPER_BASELINE_GATE_V2' and gate['status']=='BASELINE_TECHNICAL_GATE_PASS','baseline gate not passed')
    need(gate['meta']['runner_sha']==meta['runner_sha'] and gate['meta']['base']==BASE and gate['meta']['net_sha']==NET and gate['meta']['patch_sha']==PATCH,'baseline runner/source/net identity mismatch')
    need(gate['meta']['host']==meta['host'] and gate['meta']['codespace']==meta['codespace'] and gate['dep']==dep,'baseline host/dependency identity mismatch')
    need(gate['nnue_timeout_s']==NNUE_TIMEOUT and gate['candidate_started'] is False,'baseline test contract mismatch')
    need(sha(old/'START.json')==gate['start_sha256'],'baseline START digest mismatch')
    expected_logs={'base-extract.log','base-cmake.log','base-build.log','base-futility-build.log','base-ctest-normal.log','base-ctest-nnue.log','base-uci.log','dependency-preflight.log'}
    need(set(gate['logs_sha256'])==expected_logs,'baseline log coverage')
    expected_build={'base-build/'+x for x in [*build_targets,'libbt_core.a','CMakeCache.txt']}
    if gate['regress']['futility']=='PASS':expected_build.add('base-build/test_futility_check')
    need(set(gate['build_sha256'])==expected_build,'baseline build coverage')
    for f,w in {**gate['logs_sha256'],**gate['build_sha256']}.items():
        p=old/f;need(p.is_file() and not p.is_symlink() and sha(p)==w,'baseline artifact mismatch '+f)
    src=old/'base';b=old/'base-build'
    need(gate['source_files']==receipt['base_source_sha256'],'baseline source receipt mismatch')
    for f,w in receipt['base_source_sha256'].items():need(sha(src/'src'/f)==w,'baseline source digest mismatch '+f)
    need(source_manifest(src)==gate['tracked_source_sha256'],'baseline full tracked build and test source manifest mismatch')
    # Reparse all 12 old original raw test statuses; a timeout can never be promoted from a receipt.
    rcs=gate['rcs'];fut=classify_build_futility(rcs['futility_build_rc'],(old/'base-futility-build.log').read_text())
    regress['base']=classify_ctest(old,'base',fut,rcs['ctest_normal_rc'],rcs['ctest_nnue_rc'])
    need(regress['base']==gate['regress'],'baseline regression receipt mismatch')
    sources['base']=src;builds['base']=b
    print('BASELINE-RECHECK',sha(recp),json.dumps(regress['base'],sort_keys=True),flush=True)
    prepare_arm('candidate')
    expected_candidate=dict(gate['tracked_source_sha256'])
    for f,w in receipt['candidate_changed_sha256'].items():expected_candidate['src/'+f]=w
    need(manifests['candidate']==expected_candidate,'candidate build/test source changed outside exact patch')
    need(regress['base']==regress['candidate'],'regression divergence '+str(regress))
    # Separate diagnostic relink of search.cpp onto the arm's own exact CMake library.
    drivers={}
    for arm,src in sources.items():
        b=builds[arm];diag=out/(arm+'-diag.cpp');diag.write_text(instrument(src/'src/search.cpp',arm=='candidate'))
        drv=out/(arm+'-driver.cpp');drv.write_text(DRIVER)
        exe=out/(arm+'-diag')
        flags=['g++','-std=c++20','-O2','-DNDEBUG','-mavx2','-mbmi2','-pthread','-I'+str(src/'src')]
        if arm=='candidate':flags+=['-DAG03_CANDIDATE']
        run(arm+'-diag-link',[*flags,diag,drv,b/'libbt_core.a','-o',exe])
        drivers[arm]=exe
    rows=[]
    def lookup(arm,mode,n,i):
        _,txt=run(f'search-{n}-{i:02d}-{arm}-{mode}',[drivers[arm],net,n,mode,FENS[i]],cap=12)
        lines=txt.splitlines();rs=[s for s in lines if s.startswith('RESULT\t')];cs=[s for s in lines if s.startswith('COUNTS\t')]
        need(len(rs)==len(cs)==1,'bad diagnostic output')
        r=rs[0].split('\t')[1:];c=list(map(int,cs[0].split('\t')[1:]));need(len(c)==5,'bad counters')
        need(int(r[0])<=n,'node overrun')
        row={'arm':arm,'mode':mode,'nodes_limit':n,'fen_id':i,'result':r,'counts':c};rows.append(row)
        with (out/'rows.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
        if mode==0:need(not any(c),'OFF activation leak')
        return r,c
    for i in range(24):
        r0,_=lookup('base',0,50000,i);r1,_=lookup('candidate',0,50000,i)
        need(r0==r1,'OFF parity drift '+str(i))
    print('OFF_PARITY 24/24 includes node/depth/score/best/PV/entry-tree digest',flush=True)
    diffs=0;tot=[0]*5
    for i in range(24):
        r0,_=lookup('candidate',0,200000,i);r1,c=lookup('candidate',1,200000,i)
        diffs+=r0!=r1;tot=[x+y for x,y in zip(tot,c)]
    verdict={'status':'TECHNICAL_ACTIVATION_GATE_PASS' if tot[1]>=100 and diffs>=6 else 'TECHNICAL_ACTIVATION_GATE_FAIL',
      'off_parity':24,'actual_technical_searches':len(rows),'visited_nodes':sum(int(row['result'][0])for row in rows),
      'natural_accepted_hints':tot[1],'natural_passed_hints':tot[0],'natural_conservative_probed_hints':tot[2],
      'natural_legal_order_hints':tot[3],'natural_iir_bypass_hints':tot[4],'tree_or_output_differences':diffs,
      'regressions':regress,'full_normal_regression_pass':all(x=='Passed' for x in regress['base']['statuses'].values()),'baseline_gate_sha256':sha(z.baseline_receipt), 'dependency_identity':dep,
      'exact_base_engine_sha':sha(builds['base']/'blackthink'),'candidate_engine_sha':sha(builds['candidate']/'blackthink'),
      'rows_sha':sha(out/'rows.jsonl'),'elapsed_s':time.monotonic()-start,'utc':utc(),'games':0,'elo':None}
    (out/'TERMINAL.json').write_text(json.dumps(verdict,indent=2,sort_keys=True)+'\n')
    print('TERMINAL',json.dumps(verdict,sort_keys=True),flush=True)
if __name__=='__main__':main()
