"""Paired timed held-out engine matches; actual clocks, legal outcomes, EVAL_ONLY.
Both roles from each identical start; no score adjudication or fabricated cap draws.
"""
import argparse,collections,hashlib,json,math,random,re,time,os
from pathlib import Path
import chess,chess.engine
from targeted import gate_read,GATE
from diagnose import NEW_OWNER,configure
from verify_night_selfplay import sha,require
from produce_night_selfplay import digest_hit
class Stats:
 def __init__(self):self.c=collections.Counter()

def position(s):
 if s['prefix']:
  b=chess.Board()
  for x in s['prefix']:b.push(b.parse_uci(x))
  require(b.fen()==s['fen'],'prefix/FEN mismatch')
 else:b=chess.Board(s['fen'])
 return b

def telemetry(info,best):
 m=re.fullmatch(r'ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)',info.get('string',''))
 require(m and m[5]==best.uci() and int(m[1])>0 and int(m[6])==768,'bad timed telemetry');return int(m[1]),int(m[2]),int(m[3]),m[4]==m[5]

def game(s,candidate,base,candwhite,deadline,base_s,inc):
 b=position(s);cl={True:base_s,False:base_s};moves=[];result=None;reason='PLY_CAP';uid=f'{s["id"]}-{int(candwhite)}';
 for ply in range(400):
  if time.monotonic()>deadline:reason='DEADLINE';break
  o=b.outcome(claim_draw=False)
  if o:result=o.result();reason=o.termination.name;break
  if b.can_claim_draw():result='1/2-1/2';reason='LEGAL_DRAW_CLAIM';break
  c=b.turn;e=candidate if c==candwhite else base;t=time.monotonic();r=e.play(b,chess.engine.Limit(white_clock=cl[True],black_clock=cl[False],white_inc=inc,black_inc=inc),game=uid,info=chess.engine.INFO_ALL);dt=time.monotonic()-t;require(r.move in b.legal_moves,'illegal move');n,cp,dep,al=telemetry(r.info,r.move);remaining=cl[c]-dt;row={'uci':r.move.uci(),'elapsed':dt,'before':cl[c],'after':remaining+inc if remaining>0 else remaining,'candidate':c==candwhite,'nodes':n,'score':cp,'depth':dep,'aligned':al,'flag':remaining<=0};moves.append(row)
  if remaining<=0:result='0-1' if c else '1-0';reason='TIME_FORFEIT';break
  cl[c]=remaining+inc;b.push(r.move)
 else:
  o=b.outcome(claim_draw=False)
  if o:result=o.result();reason=o.termination.name
 score=None if result is None else .5 if result=='1/2-1/2' else float(result==('1-0' if candwhite else '0-1'))
 return {'scope':'EVAL_ONLY','id':s['id'],'candidate_white':candwhite,'start':s['fen'],'moves':moves,'result':result,'termination':reason,'candidate_score':score}

def run(root,manifest,guide,out,seconds):
 exe,net,dig=gate_read(root/'quarantine-gate.json');m=json.loads(manifest.read_text());require(m['owner']==NEW_OWNER and m['gate']==GATE and m['tc']=='5+0.05','wrong manifest');out.mkdir(exist_ok=False);t=time.monotonic();deadline=t+seconds;counts=collections.Counter();base_s=5.;inc=.05
 with (out/'games.jsonl').open('x') as stream,chess.engine.SimpleEngine.popen_uci([str(guide)],timeout=30) as cand,chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=30) as base:
  configure(cand,net,'OFF');configure(base,net);cand.configure({'DiagKbnGuide':1,'DiagKbbGuide':1})
  for i,s in enumerate(m['starts']):
   if i<78:continue  # exact verified existing prefix; never replay completed pairs
   if time.monotonic()>deadline:break
   if (i-78) % 8 == 0:
    from run_targeted_extension import latest_general
    try:
     w,rate=latest_general(root)
     if rate<373821:counts['GENERAL_RATE_GUARD_STOP']+=1;break
    except (ValueError, KeyError, OSError):counts['GENERAL_PROGRESS_GUARD_STOP']+=1;break
   b=position(s);require(not digest_hit(b,dig),'known protected start');
   for cw in (True,False) if i%2==0 else (False,True):
    if time.monotonic()>deadline:break
    g=game(s,cand,base,cw,deadline,base_s,inc);stream.write(json.dumps(g,separators=(',',':'))+'\n');stream.flush();os.fsync(stream.fileno());counts['games']+=1;counts[g['termination']]+=1
 receipt={'status':'COMPLETE_MATRIX' if counts['games']==2*(len(m['starts'])-78) else 'PARTIAL_MATRIX','scope':'EVAL_ONLY','owner':NEW_OWNER,'kind':m['kind'],'manifest_sha':sha(manifest),'candidate_sha':sha(guide),'baseline_sha':sha(exe),'network_sha':sha(net),'tc':'5+0.05','counts':dict(counts),'expected':2*(len(m['starts'])-78),'start_index':78,'prior_prefix_sha':'150b152eb9fb387f6725959dc71cd31cb1e420174bf404c96a53b55b0b68dd60','wall_seconds':time.monotonic()-t,'ledger_sha':sha(out/'games.jsonl'),'source_sha':sha(__file__)};(out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt),flush=True)

def elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None

def audit(manifest,folder,out):
 m=json.loads(manifest.read_text());r=json.loads((folder/'receipt.json').read_text());ledger=folder/'games.jsonl';require(r['manifest_sha']==sha(manifest) and r['ledger_sha']==sha(ledger),'receipt changed');starts={s['id']:s for s in m['starts']};seen={};faults=collections.Counter();nodes=collections.Counter();elapsed=collections.Counter();plies=0
 for l in ledger.open():
  g=json.loads(l);s=starts[g['id']];key=(g['id'],g['candidate_white']);require(key not in seen and g['start']==s['fen'],'bad pairing');b=position(s);cl={True:5.,False:5.};flag=False
  for i,q in enumerate(g['moves']):
   require(b.outcome(claim_draw=False) is None and not b.can_claim_draw(),'move after termination');c=b.turn;mv=b.parse_uci(q['uci']);require(q['candidate']==(c==g['candidate_white']) and abs(q['before']-cl[c])<1e-6 and q['elapsed']>=0 and q['nodes']>0,'bad receipt');remaining=cl[c]-q['elapsed'];fl=remaining<=0;after=remaining if fl else remaining+.05;require(fl==q['flag'] and abs(after-q['after'])<1e-6,'clock mismatch');nodes[str(q['candidate'])]+=q['nodes'];elapsed[str(q['candidate'])]+=q['elapsed'];plies+=1
   if fl:require(i==len(g['moves'])-1 and g['termination']=='TIME_FORFEIT' and g['result']==('0-1' if c else '1-0'),'invalid flag');flag=True;break
   cl[c]=after;b.push(mv)
  o=b.outcome(claim_draw=False)
  if not flag:
   if o:require(g['result']==o.result() and g['termination']==o.termination.name,'natural result mismatch')
   elif g['termination']=='LEGAL_DRAW_CLAIM':require(b.can_claim_draw() and g['result']=='1/2-1/2','bad claim')
   else:require(g['result'] is None and g['termination'] in ('DEADLINE','PLY_CAP'),'cap incorrectly labeled')
  result=g['result'];score=None if result is None else .5 if result=='1/2-1/2' else float(result==('1-0' if g['candidate_white'] else '0-1'));require(score==g['candidate_score'],'score mismatch');seen[key]=score;faults[g['termination']]+=1
 require(len(seen)==r['counts']['games'],'count mismatch');pairs=collections.defaultdict(list);wdl=collections.defaultdict(collections.Counter);excluded=0
 for s in m['starts']:
  a=seen.get((s['id'],True));b=seen.get((s['id'],False))
  if a is None or b is None:excluded+=1;continue
  for k in ('ALL',s['name']):
   pairs[k].append((a+b)/2)
   for x in (a,b):wdl[k]['W' if x==1 else 'D' if x==.5 else 'L']+=1
 result={}
 for k,x in pairs.items():
  p=sum(x)/len(x);rng=random.Random(3701);bs=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(5000));result[k]={'pairs':len(x),'WDL':dict(wdl[k]),'score':p,'elo_equiv':elo(p),'score_ci95':[bs[125],bs[4874]],'elo_ci95':[elo(bs[125]),elo(bs[4874])],'note':'paired internal timed match, NOT official CCRL'}
 report={'status':'INDEPENDENT_EVAL_ONLY','manifest_sha':sha(manifest),'receipt_sha':sha(folder/'receipt.json'),'games':len(seen),'legal_or_flagged_plies':plies,'excluded_incomplete_pairs':excluded,'terminations':dict(faults),'paired':result,'combined_nps':{k:nodes[k]/elapsed[k] for k in nodes}};out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['run','audit']);p.add_argument('--root',required=True);p.add_argument('--manifest',required=True);p.add_argument('--guide');p.add_argument('--folder');p.add_argument('--out',required=True);p.add_argument('--seconds',type=int,default=2400);a=p.parse_args();m=Path(a.manifest)
 if a.mode=='run':run(Path(a.root).resolve(),m,Path(a.guide),Path(a.out),a.seconds)
 else:audit(m,Path(a.folder),Path(a.out))
