#!/usr/bin/env python3
"""GEN17 own-NNUE research only: verified native sample + legal outcome -> BTDATA1 -> exact warmstart QAT.
Never trains technical/partial cohort. Source and receipt pins supplied from independent verified transfers.
"""
import argparse, hashlib, json, os, re, subprocess, sys, struct, shutil
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import chess
import external_paths_receipt_v2 as ext_paths
EXTERNAL_TOOL_SHA='9b65a9fcfb45831e078e0efe669fcd1ab624cb71bdcd0f61b74132b6213d3571'
N13='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
N7='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
SOURCE={'nnue_train.py':'9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505','nnue_pack.py':'26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553','nnue_export.py':'67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0','nnue_features.py':'2b4105af37487fd2d201485072c73bcbe22af0a40289049b7378da8f950c5f63','n6_stream_data.py':'d06253b40a4062ff63873f03f868fb11abcc34b47ba01155d473c6b89602f741','n6_wdl_policy.py':'9959e3c2d8640219c72a4cc42ec900914354263c6f2c419a51c5b81240dd1080','n7_overfit.py':'729f099f838d8de26ae4bf924fce3710ff954d16402c55cde3c3b7c968066597','nnue_data.py':'245c0d4c46c121b5607221a51c3ac36a0e4eb51f3c2b605da04016afce022df1','n7_power.py':'13ce8f56a11c724100e6f6475a728d915305a2d71002942d7faa7f326d387f6d'}
HOLDOUT={'holdout_manifest.py':'b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be','PINNED_MANIFEST.json':'0c232298ab3c42097dcacf8505e60342175df4b189050b10a5ff391c886ade11','tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd','tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'}
ENGINE='c25055fd7a34a350e1d3a0bb806cfea860b9560f99e62466d0713284b82374bb'
PORTABLE_ENGINE='bf23ec7e6afdf4158c24f68d0a710e08f1f0a2108740eb3d12da6fc5ab0b72ac'
PORTABLE_PARITY='0fb415961877792fd3abb0338063d09002db62272dddda5abedab54c052a9d4a'
STATIC_RESERVE='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'

def need(ok,msg):
 if not ok: raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def rows(p):
 with Path(p).open() as f:
  for line in f: yield json.loads(line)
def pinned(base,entry):
 p=(base/entry['file']).resolve();need(p.is_relative_to(base.resolve()),'unsafe file');need(sha(p)==entry['sha256'],'source pin mismatch '+str(p));return p
def require_external_metadata(r,m):
 need(sha(Path(ext_paths.__file__))==EXTERNAL_TOOL_SHA,'external receipt tool pin')
 need(ext_paths.hex64(ext_paths.PRIOR_LEGAL_REPORT),'prior full-replay SHA not independently pinned yet')
 proof=r.get('external_path_proof');need(proof and m.get('external_path_proof')==proof and proof.get('schema')==ext_paths.SCHEMA and proof.get('external_report_sha256')==ext_paths.EXTERNAL_REPORT and proof.get('prior_identity_sha256')==ext_paths.PRIOR_ARTIFACT_IDENTITY and proof.get('prior_legal_report_sha256')==ext_paths.PRIOR_LEGAL_REPORT,'strict V2 path proof missing')
 rr=[e for e in r['additional_receipts'] if e['role']=='external'];need(len(rr)==1 and rr[0]['receipt_sha256']==proof['receipt_sha256'] and rr[0]['digest_sha256']==proof['digest_sha256'],'external receipt metadata inconsistent')
 return proof

def setup(z):
 for n,h in SOURCE.items():need(sha(z.tools/n)==h,'tool mismatch '+n)
 for n,h in HOLDOUT.items():need(sha(z.holdout/n)==h,'holdout mismatch '+n)
 sys.path[:0]=[str(z.tools),str(z.holdout)];import holdout_manifest as hm;import nnue_pack as pk
 need(chess.__version__=='1.11.2' and hm.VERSION=='bt-canon-1','dependency mismatch')
 return hm,pk

def canon(hm,board):
 b,s=hm.fen_board(board.board_fen(),'w' if board.turn else 'b');return hashlib.sha256(min(hm.keys25(x,y).tobytes() for x,y in hm.variants(b.reshape(1,64),np.array([s],np.uint8)))).hexdigest()
def contains(a,k):
 v=int.from_bytes(bytes.fromhex(k)[:8],'little');i=int(np.searchsorted(a,np.uint64(v)));return i<len(a) and int(a[i])==v

def gate(z):
 hm,pk=setup(z);need(sha(z.cohort)==z.cohort_sha,'cohort manifest pin');spec=read(z.cohort);base=z.cohort.parent
 need(spec['schema']=='GEN17_OWN_NATIVE_RESEARCH_V1' and spec['teacher_sha256'] in (N13,N7),'not own GEN17');need(spec['sampling_stride']%2==1,'odd stride required');need(spec['budgets'] and set(spec['budgets'])<={10000,20000,40000,80000,200000,500000,1000000},'own budget');
 need(spec['cohort_id'] and re.fullmatch(r'[a-zA-Z0-9_-]+',spec['cohort_id']),'cohort id');need(len(spec['driver_sha256'])==64,'driver identity');
 rp=pinned(base,spec['producer_report']);report=read(rp);need(report['network_sha256']==spec['teacher_sha256'] and report['engine_sha256']==spec['driver_sha256'],'producer identity');
 rowp=pinned(base,spec['rows']);gamep=pinned(base,spec['games']);rawp=[pinned(base,e) for e in spec['raw']];need(rawp,'raw provenance required')
 need(report['files'].get(gamep.name)==sha(gamep) and all(report['files'].get(p.name)==sha(p) for p in rawp),'producer report raw files mismatch')
 # Filtered receipt may not be byte-identical to producer prefilter; every retained row still matches native raw.
 historic=np.union1d(np.fromfile(z.holdout/'tierA-positions.u64','<u8'),np.fromfile(z.holdout/'tierB-positions.u64','<u8'));need(len(historic)==2469111,'historical union size')
 strict=not z.technical;extra=[];receipts=[];external_proof=None
 if strict:
  if report.get('engine_source_sha256')=='15ff4768c44d046ea2fcd977d33136f37f46e1de9d225f3fddbe1d5c550ed078':
   need(report['engine_sha256']=='ef25cb8b0b184db19437f38871e0df24a0fb028f8b6c7a3e972e0d3bf4b946fb' and report['production_method'].startswith('equal-game scout-constrained, realized claims only'),'realized producer pin')
   proofp=pinned(base,spec['separation_proof']);proof=read(proofp)
   need(sha(proofp)==report['realized_parity_receipt_sha256']=='6168316e945afa34dfc98b0c00e79de849d3b814abf1b146557b387f02c44000','realized parity receipt pin')
   need(proof['status']=='TECHNICAL_PASS' and proof['teacher_on_off_identical']==proof['attempted']==48 and proof['accepted']>0 and proof['game_budget']==2500 and proof['prospective_claims']==0,'realized parity')
   rawproof=proofp.parent/'realized-parity-raw.json';need(sha(rawproof)==proof['raw_sha256'],'realized raw proof')
   arms=read(rawproof);t=arms['selfplay_equalgame_scout_realized'];c=arms['selfplay_equalgame_scout_realized_noteacher'];need(t.keys()==c.keys() and len(t)==48,'realized raw membership');tech=set()
   for i,x in t.items():
    y=c[i];need((x['moves'],x['over'],x['stats']['nodes_fast'],x['stats']['nodes_scout'],x['stats']['scout_cp'])==(y['moves'],y['over'],y['stats']['nodes_fast'],y['stats']['nodes_scout'],y['stats']['scout_cp']) and not y['samples'] and y['stats']['nodes_sampled']==0,'realized transcript differs');b=chess.Board();tech.add(canon(hm,b))
    for move in x['moves']:b.push_uci(move);tech.add(canon(hm,b))
   keyfile=proofp.parent/'realized-parity-tech-keys.txt';need(sha(keyfile)==proof['keys_sha256']==report['realized_parity_tech_keys_sha256'] and tech==set(keyfile.read_text().splitlines()) and len(tech)==proof['keys_count'],'realized technical exclusion mismatch')
  else:
   need(report.get('engine_source_sha256')=='4af2f7f7088887ba66b6fac512d8c77bf235202a9011f09ac0d55bfbfd2523bc' and report.get('production_method')=='equal-game 2500 nodes all plies, teacher fresh Search separate 20k/40k independent of played move','biased or unproved selfplay driver')
   proofp=pinned(base,spec['separation_proof']);proof=read(proofp);need(proof['status']=='INDEPENDENT_TEACHER_GAME_MOVE_SEPARATION' and proof['identical_transcripts'] is True and proof['games']>=16 and proof['driver_source_sha256']==report['engine_source_sha256'] and proof['driver_binary_sha256']==report['engine_sha256'] and proof['network_sha256']==spec['teacher_sha256'] and proof['equal_game_nodes']==2500,'independent game/teacher parity proof missing')
   for n in ('teacher','control'):
    path=proofp.parent/proof.get(n+'_raw_file',n+'-technical.jsonl');need(sha(path)==proof[n+'_raw_sha256'],'parity raw file hash mismatch')
   def transcript(path):return [(x['index'],x['moves'],x['over'],x['stats']['nodes_fast']) for x in rows(path)]
   t=proofp.parent/proof.get('teacher_raw_file','teacher-technical.jsonl');c=proofp.parent/proof.get('control_raw_file','control-technical.jsonl');need(transcript(t)==transcript(c) and len(transcript(t))==proof['games'] and all(not x['samples'] for x in rows(c)),'independent teacher raw replay mismatch')
   tech=set()
   for i,moves,_,_ in transcript(t):
    b=chess.Board();tech.add(canon(hm,b))
    for move in moves:b.push_uci(move);tech.add(canon(hm,b))
 else:tech=set()
 if strict:
  need(z.static_reserve and sha(z.static_reserve)==STATIC_RESERVE,'fresh static technical reserve required')
  static_keys=z.static_reserve.read_text().splitlines();need(len(static_keys)==6023 and len(set(static_keys))==6023 and all(re.fullmatch(r'[0-9a-f]{64}',k) for k in static_keys),'invalid static reserve')
  tech.update(static_keys)
  need(z.exclusion and z.exclusion_sha and z.claude_exclusion and z.claude_exclusion_sha,'newer match receipt gates required')
  for rp,expected,role in [(z.exclusion,z.exclusion_sha,'external'),(z.claude_exclusion,z.claude_exclusion_sha,'claude')]:
   need(sha(rp)==expected,'exclusion receipt pin');r=read(rp)
   if role=='external':
    need(sha(Path(ext_paths.__file__))==EXTERNAL_TOOL_SHA,'external receipt tool pin');external_proof=ext_paths.validate_receipt(rp)
   else:need(r['research_only'] and r['all_accessible_claude_played_opening_and_legal_pv_paths_covered'] is True and r['completed_frozen_paths'] is True,'Claude path coverage missing')
   p=pinned(rp.parent,{'file':r['file'],'sha256':r['sha256']});a=np.fromfile(p,'<u8');need(len(a)==r['count']>0 and (a[1:]>a[:-1]).all(),'digest receipt corrupt');extra.append(a);receipts.append({'role':role,'receipt_sha256':expected,'count':len(a),'digest_sha256':sha(p)})
 allrows=defaultdict(list)
 for r in rows(rowp):
  m=re.fullmatch(r'GEN17-SELF-NNUE-(\d+)',r['game_id']);need(m is not None,'game id');allrows[int(m.group(1))].append(r)
 complete={}
 for g in rows(gamep):
  i=g['seed'];need(i not in complete,'duplicate game seed');complete[i]=g
 found=set();positions=set();games={};counts=Counter();rejects=Counter();wdl=Counter();phase=Counter();side=Counter();shards={k:bytearray() for k in ('train','validation')}
 for p in rawp:
  for raw in rows(p):
   i=raw['index'];need(i not in found,'duplicate raw game');found.add(i)
   if i not in allrows:continue
   need(i in complete,'incomplete game');g=complete[i];need(g['moves']==raw['moves'] and raw['stats']['nodes_are_real'] is True,'raw game provenance');rmap={}
   for r in allrows[i]:
    n=r['ply'];need(n not in rmap and 0<=n<len(g['moves']),'duplicate/invalid game ply');rmap[n]=r
   sam={s['ply']:s for s in raw['samples']};need(len(sam)==len(raw['samples']),'duplicate raw sample')
   b=chess.Board();boards={}
   for ply,move in enumerate(g['moves']):
    if ply in rmap:boards[ply]=b.copy(stack=False)
    b.push_uci(move)
   result=b.result(claim_draw=True);need(result in ('1-0','0-1','1/2-1/2') and result==g['result'],'invented/nonterminal outcome');masked=mask_wdl(b,g['termination']);need(not report.get('production_method','').startswith('equal-game scout-constrained, realized claims only') or not masked,'realized producer emitted prospective WDL');need(not masked or result=='1/2-1/2','bad WDL mask');counts['masked_games']+=masked
   for ply,r in rmap.items():
    b=boards[ply];native=sam[ply];need(r['fen']==b.fen(en_passant='legal'),'position replay');need(native['mate'] is None and native['actual_nodes']==r['actual_nodes'] and r['actual_nodes'] in spec['budgets'] and native['depth']==r['depth']>=2 and native['cp']==r['teacher_cp_stm'] and abs(native['cp'])<=1000 and native['bestmove']==r['bestmove'] and chess.Move.from_uci(native['bestmove']) in b.legal_moves and (strict or native['bestmove']==g['moves'][ply]),'native teacher label mismatch');
    expected=.5 if result=='1/2-1/2' else float((result=='1-0')==b.turn);need(r['outcome_stm']==expected and r['game_result_white']==result,'outcome orientation');k=canon(hm,b);need(r['network_symmetry_sha256']==k,'canonical mismatch')
    oldsplit={'train_candidate':'train','devval':'validation'}[r['split']];s= ('validation' if oldsplit=='validation' or hashlib.sha256(('GEN17-FREEZE-SPLIT-V1:'+r['game_id']).encode()).digest()[0]<32 else 'train') if strict else oldsplit;need(games.setdefault(i,s)==s,'game split overlap');counts['source']+=1
    reason='technical_parity' if k in tech else 'historical' if contains(historic,k) else 'newer_match' if any(contains(a,k) for a in extra) else 'duplicate' if k in positions else None
    if reason:rejects[reason]+=1;continue
    positions.add(k);shards[s]+=pk.pack_board(b,int(r['teacher_cp_stm']),pk.wdl_of(None if masked else expected),i);counts[s]+=1;wdl['unknown' if masked else str(expected)]+=1;phase[r['phase']]+=1;side['white' if b.turn else 'black']+=1
 need(set(allrows)<=found and counts['source']==sum(map(len,allrows.values())),'uncovered rows');need(counts['train']>0 and counts['validation']>0,'empty split');need(.4<=side['black']/sum(side.values())<=.6,'side imbalance')
 out=z.out;need(not out.exists(),'fresh path required');out.mkdir(parents=True);files=[]
 for s,d in shards.items():
  p=out/(s+'-000.btd');p.write_bytes(d);files.append({'file':p.name,'split':s,'rows':counts[s],'sha256':sha(p)})
 manifest={'schema':1,'format':'BTDATA1','record_bytes':32,'label_source':'own','wdl_policy':'prospective_claim_unknown_v2','source_manifest_sha256':z.cohort_sha,'teacher_sha256':spec['teacher_sha256'],'static_technical_reserve_sha256':STATIC_RESERVE if strict else None,'external_path_proof':external_proof,'files':files,'dedup':'network','rows':{k:counts[k] for k in shards},'research_only':True,'release_approved':False,'train_authorization':strict,'eight_local_holdouts_missing':True,'cross_cloud_join_pending':True,'split_policy': 'preserve prior devval; otherwise sha256(GEN17-FREEZE-SPLIT-V1:game_id)[0]<32' if strict else 'source_technical_only','source_label_provenance':{'raw_driver_sha256':spec['driver_sha256'],'producer_report_sha256':spec['producer_report']['sha256'],'producer_reference_engine_sha256':report.get('engine_reference_sha256'),'MAX_commit':report.get('MAX_commit'),'MAX_source_pins_sha256':report.get('MAX_source_pins_sha256')}}
 write(out/'manifest.json',manifest);pk.verify_pack(out)
 receipt={'status':'RESEARCH_GATE_PASSED' if strict else 'TECHNICAL_QUARANTINE_ONLY','training_authorized':strict,'pack_manifest_sha256':sha(out/'manifest.json'),'cohort_sha256':z.cohort_sha,'counts':dict(counts),'exclusions':dict(rejects),'wdl':dict(wdl),'wdl_policy':'prospective_claim_unknown_v2','phase':dict(phase),'side':dict(side),'historical_count':len(historic),'additional_receipts':receipts,'static_technical_reserve_sha256':STATIC_RESERVE if strict else None,'external_path_proof':external_proof,'local_holdouts_missing':8,'cross_cloud_join_pending':True,'research_only':True}
 write(out/'GEN17_GATE.json',receipt);print('GEN17_GATE',json.dumps(receipt),sha(out/'GEN17_GATE.json'),flush=True)

def mask_wdl(terminal, native_reason):
 if native_reason in ('threefold-next','50claim'):return True
 if terminal.result(claim_draw=False)!='*' or terminal.is_repetition(3) or terminal.is_fifty_moves():return False
 need(terminal.can_claim_draw(),'unresolved game not valid for WDL')
 return True

def init(z,net,arch):
 import torch,nnue_train as nt,nnue_export as ex
 expected=N13 if arch==2 else N7;need(sha(net)==expected,'exact inference input');q=ex.read_btnn(net);need(q.hidden==512 and q.scheme==1 and q.mirrored==(arch==3),'exact source architecture')
 state={'ft.weight':torch.from_numpy((q.w0/nt.QA).astype(np.float32)),'b0':torch.from_numpy((q.b0/nt.QA).astype(np.float32)),'w1':torch.from_numpy((q.w1/nt.QB).astype(np.float32)),'b1':torch.from_numpy((q.b1/(nt.QA*nt.QA*nt.QB)).astype(np.float32))}; model=nt.BTNet(512,79,qat=True,arch=arch,scheme=1);model.load_state_dict(state,strict=True);model.clip_();qx=ex.quantise(model.state_dict(),scheme=1);qx.mirrored=(arch==3);qx.provenance=q.provenance
 out=z.out;rt=out/'start-roundtrip.bnn';ex.write_btnn(qx,rt);need(sha(rt)==expected,'warmstart full byte parity');pt=out/'start.pt';torch.save({'model':model.state_dict(),'config':{'hidden':512,'arch':'BT-A2' if arch==2 else 'BT-A3','qat':True,'residual':False,'bucket_scheme':1,'source_bnn_sha256':expected,'fresh_optimizer':True}},pt);return pt

def choose_batch(train_rows,requested=0):
 # Same frozen pack, batch and seed across paired LR arms. Avoid meaningless one-step epochs.
 candidates=(256,512,1024,2048,4096)
 need(train_rows>=2048,'insufficient rows for eight full minimum-sized batches')
 need(requested in (0,*candidates),'unsupported batch')
 batch=requested or max((b for b in candidates if train_rows//b>=16),default=256)
 need(train_rows//batch>=8,'fewer than eight optimizer steps per epoch')
 return batch

def checkpoint_plan(steps_per_epoch,epochs):
 need(steps_per_epoch>=8 and epochs in (1,2,4,8),'bounded schedule')
 # The last five predeclared evenly spaced targets (integer rounding by <1 step).
 # Extra half and whole epochs provide 0.5/1/2/4/8 comparison points.
 total=steps_per_epoch*epochs
 average5=[(total*i+4)//5 for i in range(1,6)]
 need(len(set(average5))==5 and average5[-1]==total,'distinct averaging checkpoints')
 targets=sorted(set(average5+[(steps_per_epoch+1)//2]+[steps_per_epoch*i for i in (1,2,4,8) if i<=epochs]))
 return {'targets':targets,'avg3':average5[-3:],'avg5':average5,'total':total,'design':'same-run predeclared checkpoints, no averaging cross seeds/restarts; missing early-stop members skip average'}

def milestones(steps_per_epoch,epochs):
 return checkpoint_plan(steps_per_epoch,epochs)['targets']

def averaged_weights(states,expected_config,steps,torch):
 need(len(states)==len(steps) and len(steps) in (3,5) and steps==sorted(set(steps)),'invalid average members')
 keys={'ft.weight','b0','w1','b1'}
 need(all(s.get('config')==expected_config and s.get('step')==i and set(s.get('model',{}))==keys for s,i in zip(states,steps)),'incompatible checkpoint config, step or architecture')
 model={}
 for k in sorted(keys):
  t0=states[0]['model'][k];need(t0.dtype==torch.float32 and t0.device.type=='cpu','unexpected checkpoint dtype/device')
  acc=torch.zeros_like(t0,dtype=torch.float64)
  for s in states:
   t=s['model'][k];need(t.shape==t0.shape and t.dtype==t0.dtype and t.device.type=='cpu' and bool(torch.isfinite(t).all()),'invalid checkpoint tensor')
   acc.add_(t.to(torch.float64))
  avg=(acc/len(states)).to(t0.dtype);need(bool(torch.isfinite(avg).all()),'nonfinite average')
  model[k]=avg
 return {'model':model,'step':steps[-1],'config':expected_config,'averaged_steps':steps,'research_only':True,'optimizer_resume_allowed':False}

def save_averages(run,achieved,plan,torch):
 # Gate and training completion validated before invocation; never average unapproved data/outputs.
 cfg=read(run/'config.json'); members={x['step']:x for x in achieved};result=[]
 for name in ('avg3','avg5'):
  steps=plan[name]
  if any(k not in members for k in steps):
   result.append({'name':name,'status':'SKIPPED_MISSING_PREDECLARED_MEMBER','required_steps':steps});continue
  sources=[members[k] for k in steps];paths=[run/x['file'] for x in sources]
  need(all(sha(f)==x['sha256'] for f,x in zip(paths,sources)),'milestone content changed')
  dest=run/(name+'.pt');need(not dest.exists(),'fresh average destination required')
  weights=averaged_weights([torch.load(f,map_location='cpu',weights_only=True) for f in paths],cfg,steps,torch)
  tmp=dest.with_suffix('.tmp');need(not tmp.exists(),'stale average temporary');torch.save(weights,tmp)
  restored=torch.load(tmp,map_location='cpu',weights_only=True);need(restored['config']==cfg and restored['averaged_steps']==steps and all(torch.equal(restored['model'][k],v) for k,v in weights['model'].items()) and 'optimizer' not in restored,'average readback mismatch');os.replace(tmp,dest)
  result.append({'name':name,'status':'AVG_CREATED_NOT_Q3_VALIDATED','file':dest.name,'sha256':sha(dest),'source_members':sources,'required_steps':steps,'optimizer_resume_allowed':False})
 return result

def reference_engine_ok(z,pr):
 actual=sha(z.engine)
 need(actual==z.engine_sha,'reference engine identity mismatch')
 if actual==ENGINE:return True
 if actual==PORTABLE_ENGINE:
  need(z.portable_parity and sha(z.portable_parity)==PORTABLE_PARITY,'exact portable Q3 parity receipt required')
  r=read(z.portable_parity);need(r['status']=='TECHNICAL_PARITY_PASS_NO_TRAINING_AUTHORIZATION' and r['original_engine_sha256']==ENGINE and r['portable_engine_sha256']==PORTABLE_ENGINE and r['statically_linked'] is True,'portable engine receipt identity')
  need({x['net_sha256'] for x in r['records']}=={N13,N7} and all(x['static_eval_positions']==144 and x['fixed_node_search_positions']==24 and x['static_mismatch']==x['search_output_mismatch']==x['accumulator_mismatch']==0 for x in r['records']),'portable parity incomplete')
  q=subprocess.run([str(z.engine.resolve())],input='uci\nquit\n',text=True,capture_output=True,timeout=10,check=True)
  need('uciok' in q.stdout.splitlines(),'portable engine failed this runtime smoke')
  return True
 return actual==pr.get('producer_reference_engine_sha256') and pr.get('MAX_commit')=='39f631be163c849088ffe4aa9b77fdf59b7fd0fe' and pr.get('MAX_source_pins_sha256')=='52ff505cd9991e700ca0008b7df4055d1c23a9dbdab9095d72f271bb7eab7c5d'

def train(z):
 hm,pk=setup(z);need(sha(z.gate)==z.gate_sha,'gate pin mismatch');r=read(z.gate);need(r['status']=='RESEARCH_GATE_PASSED' and r['training_authorized'] is True and len(r['additional_receipts'])==2 and r.get('static_technical_reserve_sha256')==STATIC_RESERVE and r.get('wdl_policy')=='prospective_claim_unknown_v2','no train on incomplete gate');p=z.gate.parent;need(sha(p/'manifest.json')==r['pack_manifest_sha256'],'pack changed');pk.verify_pack(p);m=read(p/'manifest.json');need(m.get('static_technical_reserve_sha256')==STATIC_RESERVE,'pack missing static reserve proof');require_external_metadata(r,m);pr=m['source_label_provenance'];need(reference_engine_ok(z,pr),'MAX reference binary pin');need(not z.out.exists(),'fresh output required');z.out.mkdir(parents=True)
 config=read(p/'manifest.json');need(config.get('wdl_policy')=='prospective_claim_unknown_v2','legacy pack WDL forbidden');arch=2 if z.arm.startswith('gen13') else 3;lr=z.lr if z.lr is not None else {'gen13-low':3e-5,'gen13-lower':1e-5,'n7-low':3e-5}[z.arm];lam=z.wdl_lambda;batch=choose_batch(config['rows']['train'],z.batch);need(config['rows']['validation']>=128,'insufficient genuine pack')
 pt=init(z,z.net,arch);steps_per_epoch=config['rows']['train']//batch;total=steps_per_epoch*z.epochs;plan=checkpoint_plan(steps_per_epoch,z.epochs);warmup=min(max(1,steps_per_epoch//4),total) if z.warmup else 0;run=z.out/'run';cmd=[sys.executable,str(z.tools/'nnue_train.py'),'--pack',str(p),'--out',str(run),'--arch',str(arch),'--bucket-scheme','1','--hidden','512','--epochs',str(z.epochs),'--batch',str(batch),'--lr',str(lr),'--lr-final-ratio','.1','--wdl-lambda',str(lam),'--seed',str(z.seed),'--device','cuda','--owner-approved-gpu','--qat','--init-checkpoint',str(pt),'--save-best','--save-every-epoch','--checkpoint-every',str(max(1,steps_per_epoch//2)),'--log-every',str(max(1,total//8))]
 if warmup:cmd+=['--warmup-steps',str(warmup)]
 if z.ema:cmd+=['--ema',str(z.ema)]
 env=dict(os.environ,CUBLAS_WORKSPACE_CONFIG=':4096:8');stages=plan['targets'];cmd+=['--early-stop-patience',str(z.early_stop_patience)];write(z.out/'TRAIN_PLAN.json',{'arm':z.arm,'source_bnn_sha256':sha(z.net),'gate_sha256':z.gate_sha,'pack_manifest_sha256':r['pack_manifest_sha256'],'cmd':cmd,'expected_steps':total,'milestones':stages,'averaging_plan':plan,'matched_seed':z.seed,'batch':batch,'train_rows':config['rows']['train'],'optimizer_steps_per_epoch':steps_per_epoch,'full_batch_exposures_per_epoch':steps_per_epoch*batch,'planned_exposures':total*batch,'rows_remainder_per_epoch':config['rows']['train']%batch,'warmup_steps':warmup,'ema':z.ema,'teacher_outcome_lambda':lam,'optimizer':'fresh AdamW; same total schedule preserved through checkpoint resume','research_only':True})
 import torch
 achieved=[];stop=False
 for target in stages:
  subprocess.run(cmd+['--stop-after-steps',str(target)],check=True,env=env)
  ck=torch.load(run/'checkpoint.pt',map_location='cpu',weights_only=True);need(ck.get('config')==read(run/'config.json'),'resume config drift');step=ck['step'];need((not achieved or step>achieved[-1]['step']) and 0<step<=target and 'optimizer' in ck and 'config' in ck,'invalid milestone checkpoint');need(not z.ema or 'ema' in ck,'EMA resume state missing')
  dest=run/f'milestone-{step:09d}.pt';need(not dest.exists(),'milestone overwrite');shutil.copyfile(run/'checkpoint.pt',dest);need(sha(dest)==sha(run/'checkpoint.pt'),'milestone copy mismatch');achieved.append({'step':step,'target':target,'sha256':sha(dest),'file':dest.name})
  stop=any(x.get('overfit',{}).get('stop') for x in rows(run/'metrics.jsonl') if x.get('step')==step)
  need(step==target or stop,'early end without documented stop');write(z.out/'MILESTONES.json',{'achieved':achieved,'early_stop':stop,'total':total})
  if stop:break
 need(achieved and (achieved[-1]['step']==total or stop),'incomplete training')
 averages=save_averages(run,achieved,plan,torch);write(z.out/'AVERAGING.json',{'research_only':True,'plan':plan,'averages':averages});names=[x['file'] for x in achieved]+['best.pt','checkpoint.pt']+(['ema-last.pt'] if z.ema else [])+[x['file'] for x in averages if x['status']=='AVG_CREATED_NOT_Q3_VALIDATED']
 for name in names:
  bn=z.out/(name+'.bnn');rep=z.out/(name+'.report.json');subprocess.run([sys.executable,str(z.tools/'nnue_export.py'),'--run',str(run),'--pack',str(p),'--out',str(bn),'--report',str(rep),'--checkpoint',name,'--engine',str(z.engine)],check=True,env=env);q=read(rep);need(q['q3_gates']['Q3_FID_max_abs_cp_le_1.1'] and q['engine_cross_check']['mismatches']==0,'Q3 not passed')
 files={str(f.relative_to(z.out)):sha(f) for f in z.out.rglob('*') if f.is_file()};write(z.out/'RESULT.json',{'status':'RESEARCH_ONLY_Q3_PASSED','champion_approved':False,'steps':achieved[-1]['step'],'planned_steps':total,'actual_full_batch_exposures':achieved[-1]['step']*batch,'planned_full_batch_exposures':total*batch,'batch':batch,'matched_seed':z.seed,'early_stop':stop,'files':files});print('GEN17_TRAIN_RESULT',sha(z.out/'RESULT.json'),flush=True)

def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=('gate','train'));a.add_argument('--tools',type=Path,required=True);a.add_argument('--holdout',type=Path,required=True);a.add_argument('--out',type=Path,required=True)
 for f in ('cohort','exclusion','claude-exclusion','gate','engine','net'):a.add_argument('--'+f,type=Path)
 for f in ('cohort-sha','exclusion-sha','claude-exclusion-sha','gate-sha','engine-sha'):a.add_argument('--'+f)
 a.add_argument('--portable-parity',type=Path);a.add_argument('--static-reserve',type=Path);a.add_argument('--technical',action='store_true');a.add_argument('--arm',choices=('gen13-low','gen13-lower','n7-low'),default='gen13-low');a.add_argument('--epochs',type=int,choices=(1,2,4,8),default=1);a.add_argument('--batch',type=int,choices=(0,256,512,1024,2048,4096),default=0);a.add_argument('--seed',type=int,choices=(79,83,89,97),default=79);a.add_argument('--wdl-lambda',type=float,choices=(0.,.025,.05),default=0.);a.add_argument('--lr',type=float,choices=(1e-5,2e-5,3e-5,5e-5));a.add_argument('--warmup',action='store_true');a.add_argument('--ema',type=float,choices=(0.,.95,.99,.999),default=0.);a.add_argument('--early-stop-patience',type=int,choices=(0,2,3),default=0);z=a.parse_args();gate(z) if z.mode=='gate' else train(z)
if __name__=='__main__':main()
