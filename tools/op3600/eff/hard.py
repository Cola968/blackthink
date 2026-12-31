"""what are the 5 % rows with half of the error? eff/hard.py search NET TAG (engine: static value, 300 and 3,000 nodes) | eval      rows and deep labels from noise.py (2,000 rows never trained on)"""
import json,re,subprocess,sys,numpy as np,chess
from pathlib import Path
C=Path(__file__).resolve().parents[1]; F=[f'pack-g4/v{i}.btd' for i in (33,35,36,37,39,40,44,45,46,47)]; a=np.concatenate([np.fromfile(C/f,np.uint8).reshape(-1,32) for f in F]); a=a[np.random.default_rng(77).permutation(len(a))[:2000]]
def board(r):
    b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
    for j,s in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(s,chess.Piece(p%6+1,p<6))
    b.turn=bool(r[27]==0); return b
if sys.argv[1]=='search':
    e=subprocess.Popen([str(C/'engines/n13/blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); say=lambda x:(e.stdin.write(x+'\n'),e.stdin.flush()); say(f'setoption name EvalFile value {(C/sys.argv[2]).as_posix()}\nsetoption name Hash value 16'); O=[]
    for r in a:
        f=board(r).fen(); say(f'ucinewgame\nposition fen {f}\neval'); x=[]; bm=''
        for l in e.stdout:
            if m:=re.search(r'info string eval (-?\d+)',l): x.append(int(m[1])); break
        for n in (300,3000):
            say(f'ucinewgame\nposition fen {f}\ngo nodes {n}'); c=0
            for l in e.stdout:
                if (m:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: c=int(m[2]) if m[1]=='cp' else (3000 if int(m[2])>0 else -3000)
                if l.startswith('bestmove'): bm=l.split()[1]; break
            x.append(c)
        O.append(x+[bm])
    json.dump(O,open(C/f'eff/hard-{sys.argv[3]}.json','w')); say('quit'); print('done',sys.argv[3]); sys.exit()
W=lambda s:1/(1+np.exp(-np.clip(np.asarray(s,float),-3000,3000)/K)); sys.path.insert(0,str(C/'xl')); import torch,xl as X
r=torch.from_numpy(a.copy()); lab=a[:,24:26].copy().view('<i2')[:,0]; t=X.target(r)[0].float().numpy(); g=(abs(lab)>30)&(abs(lab)<600); K=float(np.median(lab[g]/np.log(t[g]/(1-t[g])))); print('scale',round(K,1),'check',float(np.abs(W(lab)-t).max()))
d=W([x[0] for k in (0,1) for x in json.load(open(C/f'eff/noise-{k}.json'))]); N={k:json.load(open(C/f'eff/hard-{k}.json')) for k in ('g3','g4a','g4d')}; ev={k:W([x[0] for x in v]) for k,v in N.items()}; B=[board(x) for x in a]; mv=[chess.Move.from_uci(x[3]) for x in N['g3']]
E={k:(v-d)**2 for k,v in ev.items()}; n5=len(a)//20
for k in E: print(k,'static net error x1000 against 40k',round(1e3*E[k].mean(),2),'| 300 nodes',round(1e3*((W([x[1] for x in N[k]])-d)**2).mean(),2),'| 3000 nodes',round(1e3*((W([x[2] for x in N[k]])-d)**2).mean(),2),'| worst 5 % hold',round(np.sort(E[k])[::-1][:n5].sum()/E[k].sum(),3))
top=np.argsort(-E['g3'])[:n5]; hard=np.zeros(len(a),bool); hard[top]=1; print('\nrows chosen by the error of G3 (worst 5 %); share of the total error of the OTHER nets they hold:',{k:round(E[k][hard].sum()/E[k].sum(),3) for k in E})
print('change G3 -> G4-D (same rows): chosen',round(E['g4d'][hard].mean()/E['g3'][hard].mean()-1,3),'others',round(E['g4d'][~hard].mean()/E['g3'][~hard].mean()-1,3),'all',round(E['g4d'].mean()/E['g3'].mean()-1,3)); top2=np.zeros(len(a),bool); top2[np.argsort(-E['g4a'])[:n5]]=1; print('control for falling back to the mean: chosen by G4-A error: G3',round(1e3*E['g3'][top2].mean(),1),'G4-D',round(1e3*E['g4d'][top2].mean(),1))
s3=(W([x[1] for x in N['g4d']])-d)**2; s30=(W([x[2] for x in N['g4d']])-d)**2; print('chosen rows: static',round(1e3*E['g4d'][hard].mean(),1),'after 300 nodes',round(1e3*s3[hard].mean(),1),'after 3,000',round(1e3*s30[hard].mean(),1),'| others',round(1e3*E['g4d'][~hard].mean(),2),round(1e3*s3[~hard].mean(),2),round(1e3*s30[~hard].mean(),2))
def hang(b): return any(b.is_capture(m) and (b.piece_type_at(m.to_square) or 1)>1 and not b.is_attacked_by(not b.turn,m.to_square) for m in b.legal_moves)
Q=dict(best_move_is_capture=[b.is_capture(m) for b,m in zip(B,mv)],best_gives_check=[b.gives_check(m) for b,m in zip(B,mv)],loose_piece_can_be_taken=[hang(b) for b in B],queens_on=[bool(b.queens) for b in B],men_15_21=[15<=len(b.piece_map())<=21 for b in B],label_over_300=list(abs(lab)>300),label_itself_off_010=list(abs(t-d)>.1))
for k,v in Q.items(): v=np.array(v); print(f'{k:28} chosen {v[hard].mean():.0%}  others {v[~hard].mean():.0%}')
sg=np.sign(ev['g3']-.5)*(d-ev['g3']); print('direction: net too careful (truth more extreme)',f'{(sg[hard]>0).mean():.0%} of the chosen, {(sg[~hard]>0).mean():.0%} of the others')
fix=(s3<.25*E['g3'])&hard; print('of the',n5,'chosen rows: 300 nodes remove 3/4 of the error in',int(fix.sum()),'| 3,000 nodes in',int(((s30<.25*E['g3'])&hard).sum()),'| still over 0.1 after 3,000 nodes',int(((s30>.01)&hard).sum()))
