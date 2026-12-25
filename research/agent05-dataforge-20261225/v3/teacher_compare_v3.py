#!/usr/bin/env python3
"""Development-only matched teacher comparison on already admitted V3 dev IDs.
20k rows are never recomputed. 40k first; optional separately reviewed 80k targeted/control.
No pack, training, calibration, or promotion; 200k own reference is correlated, not truth.
"""
import argparse,collections,csv,io,json,math,os,random,subprocess,time
from pathlib import Path
import label_v3 as l
RUN='AG05-V3-MATCHED-TEACHER-DEV-20261225';BATCH=32;MIN_MATCHED=256

def metric(rows,arm):
 c=lambda x:max(-1000,min(1000,x));e0=[abs(q['cp20']-q['ref200'])for q in rows];e1=[abs(q[arm]-q['ref200'])for q in rows];d=[y-x for x,y in zip(e0,e1)];dclip=[abs(c(q[arm])-c(q['ref200']))-abs(c(q['cp20'])-c(q['ref200']))for q in rows];n=len(rows)
 l.need(n>0 and len({q['game_id']for q in rows})==n,'one reference row per game required')
 rng=random.Random(260125730);boots=sorted(sum(d[rng.randrange(n)]for _ in range(n))/n for _ in range(2000));sgn=lambda x:(x>0)-(x<0)
 prob=lambda x:1/(1+math.exp(-c(x)/400))
 return dict(rows=n,soft_target_scale_cp=400,soft_target_scope='trainer fixed sigmoid clipped score; not empirical WDL probability',soft_mse20=sum((prob(q['cp20'])-prob(q['ref200']))**2 for q in rows)/n,soft_mse_candidate=sum((prob(q[arm])-prob(q['ref200']))**2 for q in rows)/n,bestmove_candidate_agrees20=sum(q['bestmove']==q['bestmove20']for q in rows)/n,mae20_raw=sum(e0)/n,mae_candidate_raw=sum(e1)/n,delta_raw=sum(d)/n,game_bootstrap95=[boots[49],boots[1949]],delta_clipped=sum(dclip)/n,sign20=sum(sgn(q['cp20'])==sgn(q['ref200'])for q in rows)/n,sign_candidate=sum(sgn(q[arm])==sgn(q['ref200'])for q in rows)/n,changed_scores=sum(q[arm]!=q['cp20']for q in rows),mean_abs_candidate_delta=sum(abs(q[arm]-q['cp20'])for q in rows)/n)

def target_plan(rows):
 # Frozen 20k/40k disagreement only, never inspect ref200 (including error) for selection.
 high=[];stable=[]
 for q in sorted(rows,key=lambda q:l.h(l.canon(['V3-80K-TARGET',q['id']]))):
  d=abs(max(-1000,min(1000,q['cp40']))-max(-1000,min(1000,q['cp20'])))
  z={'id':q['id'],'group':'high_disagreement'if d>=100 else 'stable_control'if d<=30 else 'middle','abs_clipped_disagreement':d}
  if z['group']=='high_disagreement'and len(high)<128:high.append(z)
  elif z['group']=='stable_control'and len(stable)<128:stable.append(z)
 n=min(len(high),len(stable));return high[:n]+stable[:n] if n>=32 else []

def precheck(root,admitted,gate_sha,lv_path,dv_path):
 import chess
 from sys import path;path.insert(0,str(root/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
 src=root/'day25-expansion/agent05-v3-normal-20k';dev=root/'day25-expansion/agent05-v3-normal-devref200k';gfile=admitted/'H512-INPUT-GATE.json';l.need(l.sha(gfile)==gate_sha,'admitted gate SHA');g=json.loads(gfile.read_text());lv=json.loads(lv_path.read_text());dv=json.loads(dv_path.read_text())
 l.need(g.get('schema')=='BT-NIGHT-H512-INPUT-v1'and g.get('source_scope')=='V3_NORMAL'and g.get('source_run')==l.SOURCE and g.get('teacher_nodes')==20000 and g.get('teacher_gen13_sha256')==l.GEN13,'admitted V3 normal exact own20k gate required')
 for k in ('independent_source_release','full_history_replay_pass','labels_quality_pass','research_training_authorized','new_dev_frozen','new_test_frozen','new_independent_dev_reference_frozen','exclusions_checked_for_research_scope'): l.need(g.get(k)is True,'incomplete gate '+k)
 for k in ('synthetic_only','production_approved','champion_approved','global_historical_clearance','protected_test_used'):l.need(g.get(k)is False,'forbidden scope '+k)
 l.need(l.sha(admitted/'ROWS.jsonl')==g['rows_sha256'] and l.sha(lv_path)==g['label_gate_sha256'] and l.sha(dv_path)==g['new_dev_reference_receipt_sha256'],'independent receipt binding');l.need(lv['independent_replay']is True and lv['status']=='LABEL_PACK_REVIEW_PENDING'and dv['independent_replay']is True and dv['status']=='DEV_REFERENCE_REVIEW_PENDING' and dv['whole_game_disjoint']is True and dv['teacher_nodes']==200000 and dv['teacher_gen13_sha256']==l.GEN13,'actual independent dev reference and 20k labels required')
 for name,key in [('FULL-HISTORY.jsonl','full_history_sha256'),('DEV-REFERENCE-PLAN.jsonl','new_dev_reference_plan_sha256'),('TEST-METADATA.jsonl','test_receipt_sha256')]:l.need(l.sha(src/name)==lv[key],'label artifact mismatch')
 l.need(l.sha(dev/'DEV-REFERENCE.jsonl')==dv['data_sha256'],'actual reference SHA');bindings=l.readj(admitted/'ROWS.jsonl');bmap={q['id']:q for q in bindings};l.need(len(bmap)==len(bindings),'duplicate admitted ID')
 train={q['game_id']for q in bindings if q['split']=='train'};test={q['game_id']for q in bindings if q['split']=='test'};testkeys={q['canonical_id']for q in bindings if q['split']=='test'};histories={q['id']:q for q in l.readj(src/'FULL-HISTORY.jsonl')};refs={q['id']:q for q in l.readj(dev/'DEV-REFERENCE.jsonl')};plan=l.readj(src/'DEV-REFERENCE-PLAN.jsonl');rows=[];games=set();keys=set()
 for q in plan:
  i=q['id']
  if i not in refs or i not in histories:continue # fixed plan only; exact validity intersection, no replacement
  z=refs[i];a=histories[i];b=bmap[i];l.need(b['split']==a['split']=='validation' and b['game_id']==a['game_sha256']==z['game_id']==q['game_id'] and a['history_sha256']==q['history_sha256'] and b['game_id']not in train|test|games and b['canonical_id']not in testkeys|keys,'dev game/position overlap')
  l.need(b['independently_released'] is True and b['fresh'] is True and b['protected'] is False and b['actual_nodes']==a['actual_nodes']==20000 and b['label_exact']is True and z['actual_nodes']==200000 and z['label_exact']is True and z['fen']==a['true_fen'],'exact source label/reference binding')
  board=chess.Board()
  for u in a['history_moves']:board.push_uci(u)
  l.need(board.fen(en_passant='fen')==a['true_fen'] and digest(board)==a['canonical_sha256']==b['canonical_id'] and l.h(l.canon(a['history_moves']))==a['history_sha256']==b['state_id'] and chess.Move.from_uci(a['bestmove'])in board.legal_moves,'true full history failed')
  games.add(b['game_id']);keys.add(b['canonical_id']);rows.append(dict(id=i,game_id=b['game_id'],canonical_id=b['canonical_id'],history_moves=a['history_moves'],true_fen=a['true_fen'],cp20=a['raw_cp'],ref200=z['cp'],bestmove20=a['bestmove'],phase='endgame'if len(board.piece_map())<=12 else 'middlegame'if len(board.piece_map())<=24 else 'opening',stm='white'if board.turn else 'black',eval_margin20='near_equal'if abs(a['raw_cp'])<100 else 'moderate'if abs(a['raw_cp'])<300 else 'decisive'))
 l.need(MIN_MATCHED<=len(rows)<=768,'fixed independent matched dev sample count');l.need({q['id']for q in rows}==set(refs),'reference sample contains ID outside fixed plan/valid source');return rows,dict(admission_gate_sha256=gate_sha,label_verify_sha256=l.sha(lv_path),devref_verify_sha256=l.sha(dv_path),plan_sha256=lv['new_dev_reference_plan_sha256'],reference_data_sha256=dv['data_sha256'])

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=('execute','verify','plan','preflight'),default='preflight');p.add_argument('--depth',type=int,choices=(40000,80000),default=40000);p.add_argument('--admitted-gate-sha');p.add_argument('--label-verify',type=Path);p.add_argument('--devref-verify',type=Path);p.add_argument('--review',type=Path);p.add_argument('--prior40-verify',type=Path);p.add_argument('--lease');a=p.parse_args();root=a.root.resolve(strict=True);admitted=root/'day25-expansion/agent05-v3-normal-admitted';out=root/f'day25-expansion/agent05-v3-compare-{a.depth}'
 if a.mode=='preflight':print(json.dumps(l.preflight(root)));return
 l.need(a.mode in ('verify','plan') or bool(a.lease),'separate teacher-only lease required');l.need(a.admitted_gate_sha and a.label_verify and a.devref_verify and (a.review or a.mode=='plan'),'exact comparison inputs required')
 for name,d in l.PINS.items():l.need(l.sha(root/name)==d,'pin mismatch '+name)
 rows,pins=precheck(root,admitted,a.admitted_gate_sha,a.label_verify,a.devref_verify);prior_sha=None;groups={}
 if a.depth==80000:
  d=root/'day25-expansion/agent05-v3-compare-40000';l.need(a.prior40_verify is not None,'optional 80k separate prior 40k verify required');vr=json.loads(a.prior40_verify.read_text());prior_sha=l.sha(a.prior40_verify);l.need(vr.get('independent_replay')is True and vr.get('status')=='MATCHED_PROXY_REVIEW_PENDING'and vr.get('candidate_nodes')==40000 and vr['pins']==pins,'actual 40k independent matched comparison missing');l.need(l.sha(d/'MATCHED-RESULTS.jsonl')==vr['matched_sha256'] and l.sha(d/'OPTIONAL-80K-PLAN.jsonl')==vr['optional80_plan_sha256'],'40k exact output artifact mismatch');old=l.readj(d/'MATCHED-RESULTS.jsonl');plan=l.readj(d/'OPTIONAL-80K-PLAN.jsonl');l.need(plan==target_plan(old) and len(plan)>=64,'fixed high-disagreement/control sample unavailable');groups={q['id']:q['group']for q in plan};lookup={q['id']:q for q in old};rows=[dict(q,cp40=lookup[q['id']]['cp40'])for q in rows if q['id']in groups];l.need(len(rows)==len(groups),'optional matched cohort mismatch')
 # Freeze selection identities (without reference values) before teacher launch; no ref-guided targeting.
 cohort=[dict(id=q['id'],game_id=q['game_id'],canonical_id=q['canonical_id'],history_sha256=l.h(l.canon(q['history_moves'])),group=groups.get(q['id'],'uniform_dev'))for q in rows];cohort_sha=l.h(l.jl(cohort))
 expected=dict(schema='AG05_AG07_V3_MATCHED_TEACHER_REVIEW_V1',run=RUN,candidate_nodes=a.depth,driver_sha256=l.sha(Path(__file__)),pins=pins,cohort_sha256=cohort_sha,prior40_verify_sha256=prior_sha,teacher_gen13_sha256=l.GEN13,dev_only=True,comparison_labels_authorized=True,training_authorized=False)
 if a.mode=='plan':print(json.dumps(dict(expected,comparison_labels_authorized=False),sort_keys=True));return
 l.need(json.loads(a.review.read_text())==expected,'separate exact comparison review required');l.need(a.mode=='verify' or l.preflight(root)['ok'],'safe storage')
 if a.mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 l.need(out.is_dir()and not out.is_symlink()and not any(f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no partial path')
 def immutable(name,buf):
  f=out/name;l.need(not f.is_symlink(),'symlink')
  if f.exists():l.need(f.read_bytes()==buf,'immutable mismatch '+name);return
  l.need(a.mode=='execute'and l.preflight(out,sum(p.stat().st_size for p in out.iterdir()if p.is_file()),len(buf))['ok'],'storage/write mode');tmp=out/('.pending-'+name)
  with tmp.open('xb')as z:z.write(buf);z.flush();os.fsync(z.fileno())
  l.need(tmp.read_bytes()==buf,'write readback');os.link(tmp,f);tmp.unlink();fd=os.open(out,os.O_RDONLY);os.fsync(fd);os.close(fd)
 immutable('COHORT.jsonl',l.jl(cohort));immutable('CONTRACT.json',l.canon(dict(expected,review_sha256=l.sha(a.review),scope='matched same-engine own teacher 20k vs candidate on frozen dev-only exact 200k correlated reference; proxy not Elo; no training pack',wdl=255,raw_cp_same_stm=True,clip=1000))+b'\n')
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(a.depth)];expect={f'RAW-{b:06d}.json'for b in range(0,len(rows),BATCH)};l.need(all(p.name in expect for p in out.glob('RAW-*.json')),'unexpected raw batch');outputs=[];reject=collections.Counter();nodes=0;missing=False;t=time.monotonic();arm='cp40'if a.depth==40000 else 'cp80'
 import chess
 for b in range(0,len(rows),BATCH):
  sub=list(enumerate(rows[b:b+BATCH],b));inp=''.join(str(i)+' '+' '.join(q['history_moves'])+'\n'for i,q in sub).encode();name=f'RAW-{b:06d}.json';f=out/name
  if f.exists():
   l.need(not missing,'noncontiguous raw batch');rec=json.loads(f.read_text());raw=rec['stdout_utf8'].encode();err=rec['stderr_utf8'].encode();l.need(rec['batch']==b and rec['cmd']==cmd and rec['input_sha256']==l.h(inp) and rec['raw_sha256']==l.h(raw) and rec['stderr_sha256']==l.h(err)and rec['exit']==0,'raw receipt mismatch')
  else:
   missing=True;l.need(a.mode=='execute'and time.monotonic()-t<3600 and l.preflight(out,sum(p.stat().st_size for p in out.iterdir()if p.is_file()),2**20)['ok'],'lease/wall/storage');s=subprocess.run(cmd,input=inp,capture_output=True,timeout=240,env={**os.environ,'OMP_NUM_THREADS':'1'});l.need(s.returncode==0 and len(s.stdout)<=2**20 and len(s.stderr)<=65536,'systemic teacher failure');raw=s.stdout;err=s.stderr;rec=dict(batch=b,cmd=cmd,input_sha256=l.h(inp),raw_sha256=l.h(raw),stderr_sha256=l.h(err),stdout_utf8=raw.decode(),stderr_utf8=err.decode(),exit=s.returncode)
  actual=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));l.need(len(actual)==len(sub),'teacher output count')
  for (i,q),z in zip(sub,actual):
   n=int(z['actual_nodes']);d=int(z['depth']);cp=int(z['score']);l.need(int(z['position'])==i and 0<n<=a.depth and d>=0 and int(z['search_ns'])>=0 and chess.Move.from_uci(z['bestmove'])in chess.Board(q['true_fen']).legal_moves,'teacher telemetry/move');nodes+=n
   if n!=a.depth or d<2:reject['nonexact_or_depth']+=1;continue
   if abs(cp)>=31872:reject['mate']+=1;continue
   outputs.append(dict(id=q['id'],game_id=q['game_id'],cp20=q['cp20'],ref200=q['ref200'],**({'cp40':q['cp40']}if a.depth==80000 else {}),**{arm:cp},candidate_nodes=n,bestmove=z['bestmove'],bestmove20=q['bestmove20'],phase=q['phase'],stm=q['stm'],eval_margin20=q['eval_margin20'],depth=d,group=groups.get(q['id'],'uniform_dev')))
  immutable(name,l.canon(rec)+b'\n')
 l.need(nodes<=len(rows)*a.depth and len(outputs)+sum(reject.values())==len(rows),'node/rejection accounting');immutable('MATCHED-RESULTS.jsonl',l.jl(outputs));opt=target_plan(outputs)if a.depth==40000 else [];immutable('OPTIONAL-80K-PLAN.jsonl',l.jl(opt));stats=metric(outputs,arm)if outputs else {};groupstats={k:metric([q for q in outputs if q['group']==k],arm)for k in sorted({q['group']for q in outputs})};pass_count=len(outputs)>=MIN_MATCHED if a.depth==40000 else all(sum(q['group']==k for q in outputs)>=32 for k in ('high_disagreement','stable_control'))
 strata={}
 for field in ('phase','stm','eval_margin20'):
  for val in sorted({q[field]for q in outputs}):
   subset=[q for q in outputs if q[field]==val];strata[field+':'+val]={'rows':len(subset),'raw_mae_delta':sum(abs(q[arm]-q['ref200'])-abs(q['cp20']-q['ref200'])for q in subset)/len(subset)}
 report=dict(strata=strata,reference_bestmove_available=False,matched_source20_nodes=len(outputs)*20000,matched_reference200_nodes=len(outputs)*200000,run=RUN,status='MATCHED_PROXY_REVIEW_PENDING'if pass_count else 'MATCHED_PROXY_BLOCK',pins=pins,candidate_nodes=a.depth,actual_nodes=nodes,attempts=len(rows),matched=len(outputs),excluded=dict(reject),matched_sha256=l.sha(out/'MATCHED-RESULTS.jsonl'),optional80_plan_sha256=l.sha(out/'OPTIONAL-80K-PLAN.jsonl'),stats=stats,group_stats=groupstats,training_authorized=False,production_approved=False,champion_approved=False,scope='correlated own Gen13 reference proxy; no Elo or training release');immutable('REPORT.json',l.canon(report)+b'\n');print(json.dumps(dict(report,independent_replay=a.mode=='verify'),sort_keys=True))
if __name__=='__main__':main()
