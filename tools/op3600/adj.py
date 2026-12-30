"""what the early decisions of the calibration were: adj.py games.pgn ; result, reason, pieces left, evals at the end"""
import re,sys,io,collections,statistics as st,chess.pgn
R=collections.Counter(); P=collections.defaultdict(list); O=collections.defaultdict(collections.Counter); f=open(sys.argv[1],encoding='utf-8')
while (g:=chess.pgn.read_game(f)):
    h=g.headers; a=h['White']=='G3'; s='D' if h['Result']=='1/2-1/2' else 'W' if (h['Result']=='1-0')==a else 'L'; t=h.get('Termination','?'); b=g.end().board(); k=(t,s); R[k]+=1; n=len(b.piece_map()); P[k].append((n,b.ply()))
    O[h['Black'] if a else h['White']][t[:3]+s]+=1
for k,v in sorted(R.items()): q=P[k]; print(k,v,'pieces left median',st.median(x[0] for x in q),'range',min(x[0] for x in q),max(x[0] for x in q),'| <=7 pieces',sum(x[0]<=7 for x in q),'| ply median',st.median(x[1] for x in q))
for k,v in O.items(): print(k,dict(v))
