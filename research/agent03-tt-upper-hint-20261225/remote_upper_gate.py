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
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--repo',type=P,required=True);a.add_argument('--net',type=P,required=True)
    a.add_argument('--out',type=P,required=True);a.add_argument('--lease',required=True)
    z=a.parse_args(); repo=z.repo.resolve(strict=True);net=z.net.resolve(strict=True);out=z.out.absolute()
    need(bool(re.fullmatch(r'CS-AG03-UPPER-[A-Za-z0-9-]+',z.lease)),'lease format')
    need(os.environ.get('CODESPACES')=='true' and os.environ.get('CODESPACE_NAME'),'must be Codespace')
    need(not out.exists() and not out.is_symlink(),'new scratch only')
    need(out.parent.is_dir() and shutil.disk_usage(out.parent).free>=2*1024**3,'remote free disk floor 2GiB')
    need(sha(net)==NET,'exact own Gen13 SHA mismatch');need(len(FENS)==24 and len(set(FENS))==24,'FEN panel')
    start=time.monotonic(); deadline=start+570
    out.mkdir(mode=0o700,parents=False)
    def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
    def remaining():return max(1,int(deadline-time.monotonic()))
    def run(name,cmd,cwd=None,allowed=False,inp=None,cap=None):
        log=out/(name+'.log')
        need(not log.exists(),'log not new '+name);need(time.monotonic()<deadline,'total wall deadline')
        with log.open('xb') as f:
            p=subprocess.Popen([str(x) for x in cmd],cwd=cwd,stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
            try:p.communicate(inp,timeout=min(remaining(),cap or 99999))
            except subprocess.TimeoutExpired:
                p.kill();p.wait();f.write(b'\nTIMEOUT\n');rc=124
            else:rc=p.returncode
        print(name,rc,sha(log),flush=True)
        if not allowed:need(rc==0,name+' failed')
        return rc,log.read_text(errors='replace')
    meta={'lease':z.lease,'utc':utc(),'host':socket.gethostname(),'pid':os.getpid(),'codespace':os.environ['CODESPACE_NAME'],'base':BASE,'net_sha':NET,'patch_sha':PATCH,'args':{k:str(v) for k,v in vars(z).items()},'fen_panel':FENS,'process_budget_s':570,'workers_build':2,'threads_search':1}
    (out/'START.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n');print('ACTUAL_START',json.dumps(meta),flush=True)
    # No git fetch in script: existing local access must already contain exact refs.
    def git_bytes(*args):return subprocess.check_output(['git','-C',str(repo),*args],timeout=remaining())
    for ref in (BASE,ART):need(git_bytes('rev-parse',ref).decode().strip()==ref,'missing exact ref')
    patch=git_bytes('show',ART+':'+ARTPATH+'TT-UPPER-HINT.patch')
    need(hashlib.sha256(patch).hexdigest()==PATCH,'patch digest mismatch')
    receipt=json.loads(git_bytes('show',ART+':'+ARTPATH+'RECEIPT.json'))
    (out/'candidate.patch').write_bytes(patch)
    base_tar=out/'base.tar'
    with base_tar.open('xb') as f:
        subprocess.run(['git','-C',str(repo),'archive','--format=tar',BASE],stdout=f,check=True,timeout=remaining())
    sources={}
    for arm in ('base','candidate'):
        src=out/arm;src.mkdir(mode=0o700)
        run(arm+'-extract',['tar','-xf',str(base_tar),'-C',str(src)])
        for f,w in receipt['base_source_sha256'].items():need(sha(src/'src'/f)==w,'base source mismatch '+f)
        if arm=='candidate':
            run(arm+'-apply',['patch','--batch','--forward','-p1','-i',str(out/'candidate.patch')],src)
            for f,w in receipt['candidate_changed_sha256'].items():need(sha(src/'src'/f)==w,'candidate source mismatch '+f)
        sources[arm]=src
    build_targets=['blackthink','test_perft','test_search','test_uci','test_nnue','test_nnue_kb','test_nnue_mirror','test_tt_halfmove','test_n6_correctness']
    regress={}
    for arm,src in sources.items():
        b=out/(arm+'-build')
        run(arm+'-cmake',['cmake','-S',src,'-B',b,'-DCMAKE_BUILD_TYPE=Release','-DBT_ENABLE_RESOURCE_TESTS=OFF','-DCMAKE_CXX_FLAGS=-mavx2 -mbmi2'])
        run(arm+'-build',['cmake','--build',b,'-j2','--target',*build_targets])
        rc,txt=run(arm+'-futility-build',['cmake','--build',b,'-j2','--target','test_futility_check'],allowed=True)
        futility='PASS' if rc==0 else 'IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK' if 'redeclared with different access' in txt and 'sstream' in txt else 'UNKNOWN_BUILD_FAILURE'
        need(futility!='UNKNOWN_BUILD_FAILURE',arm+' unexpected futility compile failure')
        rc,txt=run(arm+'-ctest',['ctest','--test-dir',b,'--output-on-failure','--timeout','20'],allowed=True,cap=90)
        # Parse each registered test status; transparency even when resource/dependency blockers occur.
        statuses={}
        for line in txt.splitlines():
            m=re.match(r'\s*\d+/\d+\s+Test\s+#\d+:\s+(\S+)\s+\.+\s+(.+?)\s+\d+(?:\.\d+)? sec',line)
            if m:statuses[m.group(1)]=m.group(2).strip()
        need(len(statuses)==12,arm+' normal CTest coverage incomplete: '+str(statuses))
        regress[arm]={'futility':futility,'ctest_exit':rc,'statuses':statuses}
        uci=('uci\nsetoption name EvalFile value '+str(net)+'\nsetoption name Threads value 1\nisready\nquit\n').encode()
        _,txt=run(arm+'-uci',[b/'blackthink'],inp=uci,cap=10)
        need('EvalFile loaded: hidden 512' in txt and 'readyok' in txt,arm+' UCI own net check')
        if arm=='candidate':need('option name TTUpperHint type spin default 0 min 0 max 1' in txt,'candidate option contract')
    need(regress['base']==regress['candidate'],'regression divergence '+str(regress))
    # Known identical futility compile/dependency block may be tolerated for TECHNICAL screen;
    # all other failing tests deny natural activation screen. Never call overall regression PASS on a blocker.
    for name,status in regress['base']['statuses'].items():
        if status=='Passed': continue
        if name=='futility_check' and regress['base']['futility']=='IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK' and 'Not Run' in status:continue
        if name=='see':
            text0=(out/'base-ctest.log').read_text();text1=(out/'candidate-ctest.log').read_text()
            if all('ModuleNotFoundError' in t and ("'chess'" in t or '"chess"' in t) for t in (text0,text1)):continue
        raise RuntimeError('unaccepted normal regression blocker '+name+': '+status)
    print('REGRESSIONS',json.dumps(regress,sort_keys=True),flush=True)
    # Separate diagnostic relink of search.cpp onto the arm's own exact CMake library.
    drivers={}
    for arm,src in sources.items():
        b=out/(arm+'-build');diag=out/(arm+'-diag.cpp');diag.write_text(instrument(src/'src/search.cpp',arm=='candidate'))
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
      'regressions':regress,'full_normal_regression_pass':all(x=='Passed' for x in regress['base']['statuses'].values()),
      'exact_base_engine_sha':sha(out/'base-build'/'blackthink'),'candidate_engine_sha':sha(out/'candidate-build'/'blackthink'),
      'rows_sha':sha(out/'rows.jsonl'),'elapsed_s':time.monotonic()-start,'utc':utc(),'games':0,'elo':None}
    (out/'TERMINAL.json').write_text(json.dumps(verdict,indent=2,sort_keys=True)+'\n')
    print('TERMINAL',json.dumps(verdict,sort_keys=True),flush=True)
if __name__=='__main__':main()
