"""Independent, fixed-node candidate reference on all nine common RC1 misses.
Not the official SF19 judge unless independently validated against exact baseline.
"""
import argparse,concurrent.futures,hashlib,json,pathlib,subprocess,re,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with open(p,"rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
class Engine:
 def __init__(self,path,hashmb):
  self.p=subprocess.Popen([path],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  self.send("uci");self.wait("uciok")
  self.send("setoption name Threads value 1")
  self.send("setoption name Hash value "+str(hashmb))
  self.send("isready");self.wait("readyok")
 def send(self,s):self.p.stdin.write(s+"\n");self.p.stdin.flush()
 def wait(self,end):
  lines=[]
  for l in self.p.stdout:
   l=l.rstrip();lines.append(l)
   if l==end or l.startswith(end+" "):return lines
  raise RuntimeError("engine ended before "+end+": "+str(lines[-5:]))
 def search(self,fen,move,nodes):
  self.send("ucinewgame");self.send("isready");self.wait("readyok")
  self.send("position fen "+fen)
  self.send("go nodes "+str(nodes)+(" searchmoves "+move if move else ""))
  lines=self.wait("bestmove");best=lines[-1].split()[1]
  if move and best!=move:raise RuntimeError("unexpected bestmove "+best+" for "+move)
  exact=[]
  for l in lines:
   if not l.startswith("info depth "):continue
   t=l.split()
   if "score" not in t or "pv" not in t or "lowerbound" in t or "upperbound" in t:continue
   s=t.index("score");pv=t[t.index("pv")+1:]
   if not pv or pv[0]!=best:continue
   exact.append({"depth":int(t[t.index("depth")+1]),"score_type":t[s+1],"score":int(t[s+2]),"nodes":int(t[t.index("nodes")+1]),"pv":pv,"info":l})
  if not exact:raise RuntimeError("no exact info for "+best)
  r=exact[-1];r.update({"bestmove":best,"forced":move,"requested_nodes":nodes})
  r["cp"]=r["score"] if r["score_type"]=="cp" else (10000 if r["score"]>0 else -10000)
  return r
 def close(self):
  if self.p.poll() is None:self.send("quit");self.p.wait(timeout=10)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--engine",required=True);ap.add_argument("--nodes",type=int,required=True)
 ap.add_argument("--workers",type=int,default=2);ap.add_argument("--hash",type=int,default=64)
 ap.add_argument("--out",required=True);ap.add_argument("--expected-sha")
 a=ap.parse_args();engine=str(pathlib.Path(a.engine).resolve());digest=sha(engine)
 if a.expected_sha and a.expected_sha!=digest:raise RuntimeError("engine hash mismatch")
 base=ROOT/"diagnostics/n6-eval-role"
 cases={}
 for line in (base/"suite.tsv").read_text().splitlines():
  idx,fen,A,B,gA,gB=line.split("\t")
  if gA==gB=="1":cases[int(idx)]={"idx":int(idx),"fen":fen,"old256":A,"old512":B,"moves":{A:"old256",B:"old512"}}
 for line in (base/"common-priority-pending.jsonl").read_text().splitlines():
  x=json.loads(line);c=cases[x["idx"]]
  assert x["fen"]==c["fen"]
  c["moves"][x["move"]]="candidate"
 def work(c):
  e=Engine(engine,a.hash)
  try:
   ref=e.search(c["fen"],None,a.nodes)
   moves=dict(c["moves"])
   moves.setdefault(ref["bestmove"],"reference")
   out={m:e.search(c["fen"],m,a.nodes) for m in moves}
   return {**c,"judge_sha256":digest,"hash_mb":a.hash,"reference":ref,"results":out}
  finally:e.close()
 with open(a.out,"w",encoding="utf-8") as f,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
  fs=[ex.submit(work,c) for c in cases.values()]
  for job in concurrent.futures.as_completed(fs):
   x=job.result();f.write(json.dumps(x)+"\n");f.flush()
   print("complete",x["idx"],len(x["results"]),flush=True)
if __name__=="__main__":main()
