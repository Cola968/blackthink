#!/usr/bin/env python3
"""Independent forward evaluation of actual H512 output heads and cutoff counterfactuals."""
import argparse,csv,hashlib,json,statistics,struct
from pathlib import Path
import chess,numpy as np
class Heads:
 def __init__(self,path):
  raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()=='38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9';nf,h,b=struct.unpack_from('<III',raw,16);assert (nf,h,b)==(6144,512,8);q=128;self.w=np.frombuffer(raw,dtype='<i2',offset=q,count=nf*h).reshape(nf,h);q+=nf*h*2;self.bias=np.frombuffer(raw,dtype='<i2',offset=q,count=h).astype(np.int64);q+=h*2;self.out=np.frombuffer(raw,dtype='<i2',offset=q,count=b*2*h).astype(np.int64).reshape(b,2*h);q+=b*2*h*2;self.ob=np.frombuffer(raw,dtype='<i4',offset=q,count=b).astype(np.int64)
 @staticmethod
 def npm(board):return sum({2:3,3:3,4:5,5:9}.get(x.piece_type,0) for x in board.piece_map().values())
 def evals(self,board):
  acc=[]
  for persp in [board.turn,not board.turn]:
   k=board.king(persp);k=k if persp else k^56;bucket=(k>>4)*2+((k&7)>>2)
   inds=[bucket*768+(0 if x.color==persp else 384)+(x.piece_type-1)*64+(sq if persp else sq^56) for sq,x in board.piece_map().items()]
   acc.append(np.clip(self.bias+self.w[inds].sum(axis=0,dtype=np.int64),0,255))
  vals=np.trunc((self.out@(np.concatenate(acc)**2)+self.ob)*400/(255**2*64)).astype(int);return [int(x) for x in vals]
 def stats(self,board):
  n=self.npm(board);j=min(7,n//8);v=self.evals(board);near=min((abs(n-t),t) for t in range(8,57,8));i=near[1]//8;return {'npm':n,'bucket':j,'all':v,'raw':v[j],'boundary':near[1],'distance':near[0],'gap':v[i]-v[i-1]}
def write(path,rows):Path(path).write_text(''.join(json.dumps(r)+'\n' for r in rows))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--network',required=True);p.add_argument('--suite',required=True);p.add_argument('--practical',required=True);p.add_argument('--cutoffs',required=True);p.add_argument('--output-dir',required=True);a=p.parse_args();h=Heads(a.network);d=Path(a.output_dir);d.mkdir(parents=True,exist_ok=True);rows=[]
 for src,path in [('suite',a.suite),('practical',a.practical)]:
  for x in map(json.loads,open(path)):
   board=chess.Board(x['fen']);r={'src':src,'id':x.get('idx',x.get('id')),'fen':x['fen'],'role':x.get('role',x.get('category')),'root':h.stats(board)}
   moves={'played':x['base']['move'],'known':x['known']['move']} if src=='suite' else {'played':x['played'],'known':x['ref']}
   if src=='suite':r['gross']=x['base']['gross'];r['loss']=x['base']['loss_cp']
   for k,m in moves.items():board.push_uci(m);r[k]={'move':m,**h.stats(board)};board.pop()
   rows.append(r)
 write(d/'buckets.jsonl',rows);seen=set();cr=[]
 for r in csv.DictReader(open(a.cutoffs)):
  k=(r['id'],r['budget'],r['skip']);
  if k in seen:continue
  seen.add(k);board=chess.Board(r['fen']);v=h.stats(board);assert v['raw']==int(r['raw']),(v,r);n=v['npm'];t=v['boundary'];i=t//8;field={**r,**v}
  for width in [1,2,3,4]:
   x=min(2*width,max(0,n-(t-width)));s=int((v['all'][i-1]*(2*width-x)+v['all'][i]*x)/(2*width));field['blend'+str(width)]=s;field['prevent'+str(width)]=s-v['raw'] < -int(r['slack'])
  board.turn=not board.turn;opp=h.evals(board)[v['bucket']];field['reverse']=opp;field['tempo']=v['raw']+opp;cr.append(field)
 write(d/'cutoff-tempo.jsonl',cr)
 print('root/child positions',len(rows),'unique cutoff raw-eval parity',len(cr));
 for name,group in [('false',[x for x in cr if x['local_false']=='True']),('other',[x for x in cr if x['local_false']!='True'])]:
  print(name,'n',len(group),'near2',sum(x['distance']<=2 for x in group),'median gap',statistics.median(abs(x['gap']) for x in group),'prevented',[(w,sum(x['prevent'+str(w)] for x in group)) for w in [1,2,3,4]])
if __name__=='__main__':main()
