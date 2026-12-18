#!/usr/bin/env python3
"""Prioritised morning test queue (search candidates, A8F net). Runs AFTER the Gen9 control chain (gen2-run/ctl9/ctl.log has 'control finished' and ctl9/RUNNING absent)
and after OWNER_QUIET is gone. Builds bt-s1 (branch claude/n6-search-candidates) once, runs the default-equality/smoke regression test (abort if it fails), then the SPRTs below
(candidate = options ON, baseline = same exe defaults = RC1 behaviour, A8F net on both sides, 3+0.03 unless stated). Writes results to gen2-run/queue/results.jsonl.
Never promotes anything: a result is only a measurement; adoption needs the owner-approved rules (SPRT H1 + 10+0.1 confirmation + external check).
Refuted/closed, NOT in the queue: TMStopPct/TMMtg, CorrHist, CaptHist. usage: n6_test_queue.py [--now] [--only NAME ...]"""
import json,subprocess,sys,time
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';Q=R/'queue';Q.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');CL=str(W/'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe');S1=W/'bt-s1';EXE=str(W/'s1-build/bt-s1-q.exe')
RC1=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe');NET=str(R/'champions/h512-a8f.bnn')
# (name, options ON, time control, max pairs, hypothesis)
QUEUE=[
 ('iir-confirm',['IIR=1'],'10+0.1',500,'IIR (internal iterative reduction) saves nodes in nodes without a TT move; +17 [+1.6,+33] at 3+0.03 (300 pairs, undecided)'),
 ('iir-3p03-more',['IIR=1'],'3+0.03',600,'same at 3+0.03 with more pairs to decide H1/H0'),
 ('ttev',['TTEval=1'],'3+0.03',300,'TT score (bound-checked) as a better static eval for pruning improves RFP/NMP decisions'),
 ('ttev2',['TTEval=2'],'3+0.03',300,'TTEval restricted to entries with depth >= node depth-2 (guards against shallow-score pollution); run in addition/instead of ttev depending on ttev result'),
 ('futlmr',['FutLmr=1'],'3+0.03',300,'futility on LMR-reduced depth prunes more late quiets (standard in stronger engines)'),
 ('histprune',['HistPrune=1'],'3+0.03',300,'prune quiets with very negative history at depth<=4'),
 ('rfpimp',['RFPImp=1'],'3+0.03',300,'RFP margin of depth-1 when improving'),
 ('nmpevalr',['NMPEvalR=200'],'3+0.03',300,'deeper null-move reduction when eval is far above beta'),
 ('impfallback',['ImprovingFallback=1','LmrAdapt=1'],'3+0.03',300,'ply-4 fallback for improving after in-check plies; needs LmrAdapt (baseline: LmrAdapt=1 only) -> set base_opts below'),
 ('singular',['Singular=1'],'10+0.1',300,'singular extensions find forced/best moves in quiet middlegames; gain grows with depth'),
 ('probcut',['ProbCut=1'],'3+0.03',300,'ProbCut prunes nodes with a strong capture refutation'),
 ('lmp',['LMP=1'],'3+0.03',300,'late move pruning'),
 ('lmrcut',['LmrCut=1'],'3+0.03',300,'extra reduction at cut nodes'),
 ('razor',['Razor=1'],'3+0.03',300,'razoring at shallow depth'),
 ('qdelta',['QDelta=1'],'3+0.03',300,'delta pruning in qsearch'),
 ('litelegal',['LiteLegal=1'],'3+0.03',300,'deferred legality check saves nps'),
 ('badcapt2',['BadCaptOrder=2'],'3+0.03',300,'bad captures ordered after quiets (mode 2)'),
 ('combo-iir-cont-lmr',['IIR=1','ContHist=1','LmrHist=1','LmrAdapt=1'],'3+0.03',500,'combination of the three weakly positive signals (only meaningful if single ones hold)'),
]
# dynamic policy: a combo runs only if >=2 of its single components finished with LLR>0 (H1 or positive inconclusive); ttev2 is skipped if ttev was H1 clean (no pollution evidence needed);
# risky-for-midgame options (futlmr, rfpimp, nmpevalr, impfallback, histprune) additionally require a 10+0.1 re-run before any adoption (documented in TEST-QUEUE).
def llr_pos(name):
    p=Q/(name+'.log')
    if not p.exists():return False
    t=p.read_text();return ('H1' in t[-600:]) or ('llr' in t[-600:].lower() and 'llr -' not in t[-600:].lower() and 'llr=-' not in t[-600:].lower())
COMBO_NEEDS={'combo-iir-cont-lmr':['iir-3p03-more','ttev','futlmr']}
BASE_OPTS={'impfallback':['LmrAdapt=1']}
def L(m):open(Q/'queue.log','a').write(time.strftime('%F %T ')+m+'\n');print(m,flush=True)
def main():
    only=sys.argv[sys.argv.index('--only')+1:] if '--only' in sys.argv else None
    if '--now' not in sys.argv:
        while (R/'auto/OWNER_QUIET').exists() or (R/'ctl9/RUNNING').exists() or 'control finished' not in ((R/'ctl9/ctl.log').read_text() if (R/'ctl9/ctl.log').exists() else ''):time.sleep(60)
    if not Path(EXE).exists():
        srcs=[str(S1/'src'/f) for f in ('position','movegen','eval','search','see','tt','uci','nnue','sha256','evaluator','main')]
        rc=subprocess.call([CL,'-std=c++20','-O3','-DNDEBUG','-static','-pthread','-I'+str(S1/'src'),*[s+'.cpp' for s in srcs],'-o',EXE]);L(f'build rc={rc}')
        if rc:return
    if not (Q/'regression.ok').exists():
        r=subprocess.run([py,str(S1/'tests/test_default_off_options.py'),RC1,EXE,NET],capture_output=True,text=True);(Q/'regression.log').write_text(r.stdout+r.stderr)
        if r.returncode:L('REGRESSION FAILED: queue stopped (see regression.log)');return
        (Q/'regression.ok').write_text('ok');L('regression ok')
    for name,opts,tc,pairs,hyp in QUEUE:
        if only and name not in only:continue
        if (Q/f'{name}.done').exists():continue
        if (R/'auto/OWNER_QUIET').exists():L('OWNER_QUIET reappeared: stop');return
        if name in COMBO_NEEDS and sum(llr_pos(n) for n in COMBO_NEEDS[name])<2:L(f'skip {name}: <2 positive singles');continue
        st=Q/name;cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',EXE,'--baseline',EXE,'--cand-opt',f'EvalFile={NET}','--base-opt',f'EvalFile={NET}','--cand-opt','Hash=64','--base-opt','Hash=64','--tc',tc,'--concurrency','14','--max-pairs',str(pairs),'--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
        for o in opts:cmd+=['--cand-opt',o]
        for o in BASE_OPTS.get(name,[]):cmd+=['--base-opt',o]
        L(f'start {name} {opts} {tc}');
        with open(str(st)+'.log','a') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT)
        v=[l for l in open(str(st)+'.log').read().splitlines() if l.startswith(('final','verdict'))]
        open(Q/'results.jsonl','a').write(json.dumps({'name':name,'opts':opts,'tc':tc,'hypothesis':hyp,'result':v})+'\n');(Q/f'{name}.done').write_text('x');L(f'done {name}: {v[-1] if v else "?"}')
    L('queue finished (measurements only; no promotion)')
main()
