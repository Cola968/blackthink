#!/usr/bin/env python3
"""Clean teacher-budget comparison: IDENTICAL FENs, IDENTICAL teacher (A8F net, RC1 engine, 1 thread, ucinewgame per position), only the node budget differs.
Takes every STRIDE-th row of a BTDATA1 train file (positions only; original labels are NOT used), relabels each with A8F at budgets B1 and B2 (fresh, same protocol),
keeps rows where both labels are non-mate and |cp|<=1000, splits by game_index (game_index % 20 == 0 -> validation; games never straddle the split) and writes two packs with identical
rows/order/splits (wdl byte = historical game result, unused at lambda 0).  Own selfplay positions only (gen9 train); no holdout/test positions.
usage: n6_budget_relabel.py SRC.btd OUT_DIR --stride 2 --max 1200000 --budgets 2500 10000 --workers 14"""
import argparse,hashlib,json,multiprocessing as mp,os,struct,sys,time
from pathlib import Path
import chess,chess.engine
sys.path.insert(0,str(Path(__file__).resolve().parent))
from nnue_pack import RECORD,unpack_record,pack_board
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
EXE=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe');NET=str(W/'gen2-run/champions/h512-a8f.bnn')
def board_of(rec):
    d=unpack_record(rec);b=chess.Board(None);b.set_piece_map(d['pieces']);b.turn=chess.WHITE if d['stm']==0 else chess.BLACK;b.castling_rights=0;return b,d
def work(a):
    idx,recs,budgets=a;e=chess.engine.SimpleEngine.popen_uci(EXE);e.configure({'EvalFile':NET,'Threads':1,'Hash':32,'Move Overhead':0});out=[]
    for r in recs:
        b,d=board_of(r);row=[]
        if not b.is_valid() or b.is_game_over(claim_draw=False):out.append(None);continue
        for n in budgets:
            e.protocol.send_line('ucinewgame');i=e.analyse(b,chess.engine.Limit(nodes=n));s=i['score'].pov(b.turn)
            row.append(None if s.is_mate() else int(s.score()))
        out.append(row)
    e.quit();return idx,out
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('src');ap.add_argument('out');ap.add_argument('--stride',type=int,default=2);ap.add_argument('--max',type=int,default=1200000)
    ap.add_argument('--budgets',type=int,nargs=2,default=[2500,10000]);ap.add_argument('--workers',type=int,default=14);ap.add_argument('--chunk',type=int,default=2000)
    a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    data=Path(a.src).read_bytes();n=len(data)//32;recs=[data[i*32:(i+1)*32] for i in range(0,n,a.stride)][:a.max]
    chunks=[(i,recs[i*a.chunk:(i+1)*a.chunk],a.budgets) for i in range((len(recs)+a.chunk-1)//a.chunk)]
    res={};t0=time.time()
    with mp.Pool(a.workers) as p:
        for k,(i,o) in enumerate(p.imap_unordered(work,chunks)):
            res[i]=o
            if k%20==0:print(f'{k}/{len(chunks)} {time.time()-t0:.0f}s',flush=True)
    files={}
    keep=0;drop=0;sets={0:{'train':open(out/'b0-train.btd','wb'),'val':open(out/'b0-validation.btd','wb')},1:{'train':open(out/'b1-train.btd','wb'),'val':open(out/'b1-validation.btd','wb')}}
    cnt={'train':0,'val':0};seen=set();diffs=[]
    for i in range(len(chunks)):
        for r,lab in zip(chunks[i][1],res[i]):
            if lab is None or lab[0] is None or lab[1] is None or abs(lab[0])>1000 or abs(lab[1])>1000:drop+=1;continue
            k=bytes(r[:24])+bytes(r[27:28])
            if k in seen:drop+=1;continue
            seen.add(k);b,d=board_of(r);sp='val' if d['game_index']%20==0 else 'train'
            for j in (0,1):sets[j][sp].write(pack_board(b,lab[j],d['wdl'],d['game_index']))
            cnt[sp]+=1;keep+=1;diffs.append(lab[1]-lab[0])
    for j in (0,1):
        for s in sets[j].values():s.close()
    import statistics as S
    for j,nb in ((0,a.budgets[0]),(1,a.budgets[1])):
        fl=[]
        for sp,fn in (('train','train'),('val','validation')):
            f=out/f'b{j}-{fn}.btd';h=hashlib.sha256(f.read_bytes()).hexdigest();fl.append({'file':f.name,'rows':cnt[sp],'sha256':h,'split':'train' if sp=='train' else 'validation'})
        (out/f'manifest-b{j}.json').write_text(json.dumps({'format':'BTDATA1','record_bytes':32,'files':fl,'budget_nodes':nb,'teacher_net':'h512-a8f','release_approved':False,'status':'quarantine-own-selfplay-budget-control'},indent=1))
    (out/'summary.json').write_text(json.dumps({'kept':keep,'dropped':drop,'rows':cnt,'budgets':a.budgets,'mean_label_diff_hi_minus_lo':round(S.mean(diffs),2),'mae_between_budgets':round(S.mean(abs(x) for x in diffs),1),'seconds':round(time.time()-t0)},indent=1))
    print(open(out/'summary.json').read())
