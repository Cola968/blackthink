#!/usr/bin/env python3
"""Five matched teacher arms, weights-only N7-A quantized grid initialization. No Champion."""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, time, tarfile
from pathlib import Path
import numpy as np
import train_night as core
import train_scale as scale
import holdout_manifest as hm
import chess
HERE=Path(__file__).parent
ROOT=Path('/kaggle/input')
TEMP=Path('/kaggle/temp/bt-sf19-warmtrain')
OUT=Path('/kaggle/working/BT-SF19-WARMTRAIN')
N7='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
COHORT='f1469fdf5965c5d41d27e8ba1cdac1b5d5b900cef13cfe94a9d8293e0874a533'
DEVVAL='581dc96ea91a359e8f01eb9e592050e6b69b15cbb0a69026d59c6f305db4cc66'
ARMS=['A_classic40k','B_sf2500_rawcp','C_sf5000_rawcp','D_sf10000_rawcp','E_sf20000_rawcp']
CFG=dict(hidden=512,arch='BT-A3',bucket_scheme=1,qat=True,residual=False,virtual_features=False,seed=79,batch=4096,epochs=12,lr=.0002,lr_final_ratio=.1,weight_decay=0,wdl_lambda=0.0,checkpoint_every=125)
need=core.need;sha=core.sha;read=core.read;write=core.write;one=core.one
def grid_checkpoint(net,dst):
 import torch,nnue_train as nt,nnue_export as ne
 need(sha(net)==N7,'recovered N7-A net identity')
 q=ne.read_btnn(net);need(q.nf==6144 and q.hidden==512 and q.mirrored and q.scheme==1,'A3 H512 grid required')
 model=nt.BTNet(512,CFG['seed'],qat=True,arch=3,scheme=1)
 state=model.state_dict()
 def fl(a,s):return torch.from_numpy((a.astype(np.float64)/s).astype(np.float32))
 state['ft.weight']=fl(q.w0,nt.QA);state['b0']=fl(q.b0,nt.QA);state['w1']=fl(q.w1,nt.QB);state['b1']=fl(q.b1,nt.QA*nt.QA*nt.QB)
 model.load_state_dict(state,strict=True)
 q2=ne.quantise(model.state_dict(),scheme=1);q2.mirrored=True;q2.provenance=q.provenance
 tmp=dst.parent/'N7A-exact-grid-roundtrip.bnn';ne.write_btnn(q2,tmp)
 need(sha(tmp)==N7 and tmp.read_bytes()==net.read_bytes(),'exact official low-level exporter round trip')
 torch.save(dict(model=model.state_dict(),config=dict(arch='BT-A3',hidden=512,qat=True,residual=False,bucket_scheme=1),step=0,source_bnn_sha256=N7,initialization='quantized-grid weights-only; optimizer deliberately absent'),dst)
 s=torch.load(dst,map_location='cpu',weights_only=True);need('optimizer' not in s and s['step']==0,'fresh optimizer prerequisite')
 q3=ne.quantise(s['model'],scheme=1);q3.mirrored=True;q3.provenance=q.provenance
 need(ne.payload_of(q3)==ne.payload_of(q),'serialized checkpoint grid parity')
 return dict(bnn_sha256=N7,checkpoint_sha256=sha(dst),roundtrip_bnn_sha256=sha(tmp),optimizer=False,architecture='BT-A3 H512 bucket1')
def extract_transfer(args):
 # Kaggle may automatically unpack a tar.gz during private dataset creation. In that case verify the pinned manifest and every extracted member, not the absent outer archive.
 archive_paths=[q for q in ROOT.rglob(args.archive_name) if q.is_file()]
 if not archive_paths:
  mf=one('TRANSFER_MANIFEST.json',args.transfer_sha);out=mf.parent;r=read(mf)
  expected={'STATUS.json','COHORT_RECEIPT.json','DEVVAL_RECEIPT.json','TRAIN.jsonl','DEVVAL.jsonl','warmstart/n7a-mirror-seed1.bnn','warmstart/restore_quantized_grid.py','REFERENCE_DIGESTS_ONLY.json'}|{f'packs/{arm}/{fn}' for arm in ARMS for fn in ('manifest.json','train-000.btd','validation-000.btd')}
  need(r['status']=='PRIVATE_TRANSFER_RESEARCH_ONLY_NOT_TRAIN_AUTHORIZED' and r['source_status_sha256']==args.status_sha and r['train']==100000 and r['devval']==5000 and r['arms']==ARMS and not r['sealed_reference_raw_included'] and r['known_reference_digest_exclusions']==1000 and r['full_holdouts_missing']==8 and r['full_crosscloud_pending'] and not r['training_authorization'] and set(r['files'])==expected,'private exploded manifest schema')
  actual={q.relative_to(out).as_posix() for q in out.rglob('*') if q.is_file()};need(actual==expected|{'TRANSFER_MANIFEST.json'},'exact exploded member whitelist')
  need(sum(x['bytes'] for x in r['files'].values())<250000000,'bounded archive')
  for n,e in r['files'].items():
   q=out/n;need(q.is_file() and q.stat().st_size==e['bytes'] and sha(q)==e['sha256'],'exploded member SHA')
  need(sha(out/'STATUS.json')==args.status_sha and sha(out/'COHORT_RECEIPT.json')==COHORT and sha(out/'DEVVAL_RECEIPT.json')==DEVVAL and sha(out/'warmstart/n7a-mirror-seed1.bnn')==N7 and sha(out/'warmstart/restore_quantized_grid.py')=='f44e45d112f2dba4675a16aeacc65dfb275d333ab8cad2315785c57fe7877b13','frozen nested source pins')
  args.transfer_mode='KAGGLE_AUTO_EXTRACT_MEMBER_SHA_VERIFIED_OUTER_NOT_PRESENT';return out
 archive=one(args.archive_name,args.archive_sha);args.transfer_mode='TAR_OUTER_AND_MEMBER_SHA_VERIFIED';out=Path('/kaggle/temp/bt-sf19-transfer')
 need(not out.exists(),'fresh transfer extraction required');out.mkdir(parents=True)
 expected={'STATUS.json','COHORT_RECEIPT.json','DEVVAL_RECEIPT.json','TRAIN.jsonl','DEVVAL.jsonl','warmstart/n7a-mirror-seed1.bnn','warmstart/restore_quantized_grid.py','REFERENCE_DIGESTS_ONLY.json'}|{f'packs/{arm}/{fn}' for arm in ARMS for fn in ('manifest.json','train-000.btd','validation-000.btd')}
 with tarfile.open(archive,'r:gz') as tar:
  members=tar.getmembers();names=[m.name for m in members];need(len(names)==len(set(names)) and set(names)==expected|{'TRANSFER_MANIFEST.json'} and all(m.isfile() for m in members),'exact private archive member whitelist')
  mb=tar.extractfile('TRANSFER_MANIFEST.json').read();need(hashlib.sha256(mb).hexdigest()==args.transfer_sha,'transfer manifest pin');r=json.loads(mb)
  need(r['status']=='PRIVATE_TRANSFER_RESEARCH_ONLY_NOT_TRAIN_AUTHORIZED' and r['source_status_sha256']==args.status_sha and r['train']==100000 and r['devval']==5000 and r['arms']==ARMS and not r['sealed_reference_raw_included'] and r['known_reference_digest_exclusions']==1000 and r['full_holdouts_missing']==8 and r['full_crosscloud_pending'] and not r['training_authorization'] and set(r['files'])==expected,'private transfer manifest schema')
  need(sum(x['bytes'] for x in r['files'].values())<250000000,'bounded archive')
  for n,e in r['files'].items():
   m=tar.getmember(n);need(m.size==e['bytes'] and m.size>=0,'member size')
   p=out/n;p.parent.mkdir(parents=True,exist_ok=True)
   with tar.extractfile(m) as a,p.open('xb') as b:shutil.copyfileobj(a,b)
   need(sha(p)==e['sha256'],'archive member sha')
  (out/'TRANSFER_MANIFEST.json').write_bytes(mb)
 need(sha(out/'STATUS.json')==args.status_sha and sha(out/'COHORT_RECEIPT.json')==COHORT and sha(out/'DEVVAL_RECEIPT.json')==DEVVAL and sha(out/'warmstart/n7a-mirror-seed1.bnn')==N7 and sha(out/'warmstart/restore_quantized_grid.py')=='f44e45d112f2dba4675a16aeacc65dfb275d333ab8cad2315785c57fe7877b13','frozen nested source pins')
 return out
def verify_gate(args):
 need(chess.__version__=='1.11.2' and hm.VERSION=='bt-canon-1' and sha(HERE/'holdout_manifest.py')==core.HM,'pinned canonicalizer')
 for f,h in {'train_night.py':'d2c95ec26e6bbf6acb9932cd254b8b4dbaacfb27aa94a749d41b03e3492b0604','train_scale.py':'7599b3f43dc1f51f78958d2e5754e1a2983a21e9254e65fb8edc962c9f5e6ac2','opening_keys.py':'367b0951f4a51b54b1028bb0c28da6ae2a82f35ad8b22ecf34a74984c6f829b2','prior-digests.txt':'eb19cfe92a2efa82cc71f836bca8025b6bc65abf1efd72592e6f2d4ca986078e'}.items():need(sha(HERE/f)==h,'pinned helper')
 src=None
 for p in ROOT.rglob('SOURCE_MANIFEST.json'):
  if p.is_file() and sha(p)==core.SM:
   m=read(p)
   if m['ref']==core.C and all((p.parent/f).is_file() and sha(p.parent/f)==h for f,h in m['sha256'].items()):src=p.parent;break
 need(src is not None,'exact source absent')
 sys.path.insert(0,str(src/'tools'));import nnue_pack as pk
 transfer=extract_transfer(args);status=transfer/'STATUS.json';s=read(status)
 need(s['status']=='COMPLETE_SF19_MATCHED_RESEARCH_PACKS_NOT_TRAIN_AUTHORIZED' and s['train']==100000 and s['development_validation']==5000 and s['cohort_sha256']==COHORT and s['devval_sha256']==DEVVAL and s['sealed_reference_excluded'] and s['train_devval_reference_position_and_game_overlap']==0 and not s['train_authorization'] and s['research_only'] and s['same_position_game_WDL_bytes'] and s['full_holdout_and_cross_cloud_pending'],'exact assembly status')
 c=read(transfer/'COHORT_RECEIPT.json');v=read(transfer/'DEVVAL_RECEIPT.json');need(sha(transfer/'TRAIN.jsonl')==c['train_sha256'] and sha(transfer/'DEVVAL.jsonl')==v['devval_sha256'],'source row identity')
 need(c['train_count']==100000 and c['reference_count']==1000 and c['reference_not_for_training'] and not c['train_authorization'] and v['devval_count']==5000 and v['reference_game_overlap']==v['train_game_overlap']==0 and not v['train_authorization'],'sealed reference proof by prior assembly')
 need(s['teacher']['binary_and_build_sha256']==s['validation_teacher']['binary_and_build_sha256'],'teacher identity')
 # Match validation and teacher telemetry were fully audited on Dot. Transfer STATUS and only the five packs; never sealed reference rows.
 mats={};pinned={};base=None
 for name in ARMS:
  d=transfer/'packs'/name;m=read(d/'manifest.json');r=s['manifests'][name]
  need(sha(d/'manifest.json')==r['manifest_sha256'] and m['source_manifest_sha256']==COHORT and m['devval_receipt_sha256']==DEVVAL and m['rows']=={'train':100000,'validation':5000} and not m['train_authorization'] and pk.verify_pack(d)['rows']==m['rows'],'pack manifest')
  arr=[]
  for f,k,target in [('train-000.btd','train',100000),('validation-000.btd','validation',5000)]:
   p=d/f;need(sha(p)==r[k+'_sha256'] and p.stat().st_size==32*target,'record bytes')
   a=np.fromfile(p,np.uint8).reshape(-1,32);arr.append(a)
  tr,va=arr;hh=hashlib.sha256()
  for row in tr:hh.update(row[:24]);hh.update(row[26:])
  need(hh.hexdigest()==r['nonlabel_sha256'] and sha(d/'validation-000.btd')==s['common_validation_sha256'],'nonlabel and val byte pins')
  if base is None:base=(tr,va)
  else:need(np.array_equal(tr[:,:24],base[0][:,:24]) and np.array_equal(tr[:,26:],base[0][:,26:]) and np.array_equal(va,base[1]),'exact A/B/C/D/E matched positions')
  cp=np.frombuffer(tr[:,24:26].copy().tobytes(),'<i2')
  if name!=ARMS[0]:need(np.max(np.abs(cp.astype(np.int32)))<=1000,'SF raw cp clip')
  mats[name]=arr;pinned[name]=r
 # Independently join every packed board/game/WDL byte to the frozen source rows; sealed reserve is digests only.
 reserve=read(transfer/'REFERENCE_DIGESTS_ONLY.json');need(reserve['status']=='RESERVED_REFERENCE_DIGESTS_ONLY_NEVER_TRAIN' and reserve['reference_source_sha256']==c['reference_sha256'] and len(set(reserve['position_sha256']))==1000 and len(set(reserve['game_ids']))==c['reference_unique_games'],'reserved digest metadata')
 rk=set(reserve['position_sha256']);rg=set(reserve['game_ids']);allkeys=set();allgames=[]
 for file,arr in zip(('TRAIN.jsonl','DEVVAL.jsonl'),base):
  rows=list(core.jsonlines(transfer/file));need(len(rows)==len(arr),'source row length');full=scale.full_keys(hm,arr);gs=set()
  for i,(r,h) in enumerate(zip(rows,full,strict=True)):
   need(r['network_symmetry_sha256']==h and h not in allkeys and h not in rk and r['game_id'] not in rg,'exact source/sealed digest split');allkeys.add(h);gs.add(r['game_id'])
   cp=r['score_cp'] if file=='TRAIN.jsonl' else int.from_bytes(arr[i,24:26].tobytes(),'little',signed=True)
   needle=pk.pack_board(chess.Board(r['fen']),cp,pk.wdl_of(r['result_stm']),r['game_id'])
   need(arr[i].tobytes()==needle,'source FEN/classic score/WDL/game bytes')
  allgames.append(gs)
 need(not allgames[0]&allgames[1],'sealed source game split')
 keys=[hm.canon_digests(*hm.record_boards(a)) for a in base]
 games=[set(map(int,np.frombuffer(a[:,28:].copy().tobytes(),'<u4'))) for a in base]
 need(len(np.unique(np.concatenate(keys)))==105000 and not games[0]&games[1],'unique canonical keys and game split')
 hist,prior=core.known(np,hm)
 # All prior nine exact recipe summaries + explicitly frozen later pins.
 need(len(args.extra_match)==len(set(args.extra_match)) and all(re.fullmatch('[a-f0-9]{64}',x) for x in args.extra_match),'postfreeze summaries')
 match=scale.expanded_match_keys(hm,args.extra_match)
 # Required verified inventory receipt: freeze all available completed/current A/B external path keys before training. No raw evaluation rows imported here.
 x=one('EXCLUSION_RECEIPT.json',args.exclusion_sha);e=read(x)
 need(e['research_only'] and e['external_calibration_frozen_and_completed_paths_covered'] is True and e['all_accessible_prior_match_paths_covered'] is True and e['prior_match_sha256s']==scale.PRIOR9+args.extra_match and e['missing_local_holdouts']==8 and e['cross_cloud_join_pending'] is True and e['coverage'],'complete accessible prior/external path attestation')
 k=x.parent/e['file'];need(k.parent==x.parent and sha(k)==e['sha256'] and k.stat().st_size==8*e['count'] and e['count']>0,'external exclusion hash')
 ext=np.fromfile(k,'<u8');need(np.all(ext[1:]>ext[:-1]),'sorted external exclusion')
 # Any overlap stops the exact 100k trial; never silently filter/alter cohort.
 hits={z:{'train':int(np.intersect1d(keys[0],arr).size),'validation':int(np.intersect1d(keys[1],arr).size)} for z,arr in [('historical',hist),('prior_packs',prior),('prior_matches',match),('additional_accessible',ext)]}
 print('SF19_EXCLUSION_HITS',json.dumps(hits,sort_keys=True),flush=True)
 need(all(n==0 for h in hits.values() for n in h.values()),'known overlap: exact matched training BLOCKED; reassemble all arms identically')
 return src,transfer,dict(status='GATE_PASS_RESEARCH_NOT_PRODUCTION',local_transfer_archive_sha256=args.archive_sha,remote_transfer_mode=args.transfer_mode,remote_outer_archive_sha_verified=args.transfer_mode=='TAR_OUTER_AND_MEMBER_SHA_VERIFIED',transfer_manifest_sha256=args.transfer_sha,assembly_sha256=args.status_sha,cohort_sha256=COHORT,devval_sha256=DEVVAL,pack_manifest_pins=pinned,rows=dict(train=100000,validation=5000),known_hits=hits,prior_match_sha256s=scale.PRIOR9+args.extra_match,exclusion_receipt_sha256=args.exclusion_sha,known_exclusion_union_count=len(np.unique(np.concatenate([hist,prior,match,ext]))),missing_local_holdouts=8,cross_cloud_join_pending=True,sealed_reference_not_uploaded=True,source_commit=core.C,source_manifest_sha256=core.SM,research_only=True,production_promotion=False)
def train(src,packroot,gate,args):
 import torch
 need(torch.cuda.is_available() and torch.cuda.device_count()==2 and all('T4' in torch.cuda.get_device_name(i) for i in range(2)),'free T4x2 required')
 need(not OUT.exists() and not TEMP.exists(),'fresh campaign required');TEMP.mkdir(parents=True);OUT.mkdir()
 core.TEMP=TEMP;core.OUT=OUT
 net=packroot/'warmstart/n7a-mirror-seed1.bnn';init=OUT/'N7A-grid-init.pt'
 ir=grid_checkpoint(net,init);gate['initialization']=ir;write(OUT/'GATE_RECEIPT.json',gate)
 engine=core.build_max();fen=core.fixtures()
 steps=100000//4096*12
 status=dict(status='RUNNING_RESEARCH_ONLY',research_only=True,production_promotion=False,champion_promotion=False,config=CFG,steps_per_arm=steps,samples_per_epoch_per_arm=100000//4096*4096,discarded_tail_per_epoch_per_arm=100000%4096,gate_sha256=sha(OUT/'GATE_RECEIPT.json'),comparison_engine_commit=core.MAX,comparison_engine_sha256=sha(engine),engine_source_archive_sha256=core.MAXZIP,engine_source_manifest_sha256=core.MAXMAN,fixture_count=70,fixture_sha256=sha(fen),arms={},waves=[])
 write(OUT/'TRAINING_RECEIPT.json',status)
 starts=time.monotonic();ps=[];logs=[]
 try:
  for wave in (ARMS[:2],ARMS[2:4],ARMS[4:]):
   ps=[];logs=[];t0=time.monotonic()
   for i,name in enumerate(wave):
    pack=packroot/'packs'/name;run=OUT/name;run.mkdir()
    cmd=[sys.executable,'-u',str(src/'tools/nnue_train.py'),'--pack',str(pack),'--out',str(run),'--hidden','512','--arch','3','--bucket-scheme','1','--qat','--epochs','12','--batch','4096','--lr','.0002','--lr-final-ratio','.1','--weight-decay','0','--wdl-lambda','0','--seed',str(CFG['seed']),'--device','cuda','--owner-approved-gpu','--checkpoint-every','125','--log-every','50','--save-best','--save-every-epoch','--early-stop-patience','0','--lr-plateau-patience','0','--init-checkpoint',str(init)]
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(i),OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',CUBLAS_WORKSPACE_CONFIG=':4096:8')
    f=(run/'train.log').open('w');logs.append(f);ps.append(subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env=env))
   while any(p.poll() is None for p in ps):
    need(time.monotonic()-t0<1800 and all(p.poll() in (None,0) for p in ps),'training wave failed/timeout');time.sleep(2)
   need(all(p.returncode==0 for p in ps),'wave failed')
   wall=time.monotonic()-t0;status['waves'].append(dict(arms=wave,wall_s=wall,positions_per_second=len(wave)*steps*4096/wall))
   for f in logs:f.close()
   logs=[]
   for name in wave:
    run=OUT/name;pack=packroot/'packs'/name;cp=run/'checkpoint.pt';st=torch.load(cp,map_location='cpu',weights_only=True);cfg=st['config']
    need(st['step']==steps and cfg['pack_manifest_sha256']==sha(pack/'manifest.json') and all(cfg[k]==CFG[k] for k in ('arch','hidden','seed','epochs','batch','lr','lr_final_ratio','weight_decay','qat','bucket_scheme')) and cfg['lambda']==0 and cfg['init_checkpoint_sha256']==ir['checkpoint_sha256'] and not cfg.get('load_init_optimizer',False),'exact weights-only matched training')
    need(all(torch.isfinite(v).all().item() for v in st['model'].values()),'finite model');del st
    vals=[v for v in core.jsonlines(run/'metrics.jsonl') if 'val_loss' in v];need([v['epoch'] for v in vals]==list(range(1,13)) and all(math.isfinite(v['val_loss']) for v in vals),'epoch validation')
    ep={p.name:sha(p) for p in run.glob('epoch-*.pt')};need(len(ep)==12,'epoch checkpoints')
    a=dict(checkpoint_sha256=sha(cp),best_checkpoint_sha256=sha(run/'best.pt'),metrics_sha256=sha(run/'metrics.jsonl'),steps=steps,val_losses=[v['val_loss'] for v in vals],epoch_checkpoints=ep,q3_pass=False);status['arms'][name]=a;write(OUT/'TRAINING_RECEIPT.json',status)
  # All training done, exact CPU Q3 exports from final checkpoint, not best-val selection.
  for name in ARMS:
   run=OUT/name;pack=packroot/'packs'/name;net=run/'candidate-final.bnn';rep=run/'export-report.json'
   cmd=[sys.executable,'-u',str(src/'tools/nnue_export.py'),'--run',str(run),'--pack',str(pack),'--out',str(net),'--report',str(rep),'--engine',str(engine),'--check-fens',str(fen),'--checkpoint','checkpoint.pt']
   z=subprocess.run(cmd,capture_output=True,text=True,timeout=900,env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'));(run/'export.stdout.log').write_text(z.stdout);(run/'export.stderr.log').write_text(z.stderr)
   a=status['arms'][name];a['export_returncode']=z.returncode
   if z.returncode==0:
    ex=read(rep);a.update(candidate_bnn_sha256=sha(net),export_report_sha256=sha(rep),integer_val_score_mse=ex['integer_val_score_mse'],fidelity_max_abs_cp=ex['fidelity_export_grid']['max_abs_cp'],crosscheck=ex['engine_cross_check'])
    a['q3_pass']=bool(ex['file_sha256']==sha(net) and ex['trained_steps']==steps and ex['pack_manifest_sha256']==sha(pack/'manifest.json') and ex['q3_gates']['Q3_FID_max_abs_cp_le_1.1'] is True and ex['engine_cross_check']=={'positions':70,'mismatches':0} and ex['fidelity_export_grid']['positions']==5000)
   write(OUT/'TRAINING_RECEIPT.json',status)
  status['status']='RESEARCH_FIVE_ARM_Q3_PASSED_NO_ELO' if all(a['q3_pass'] for a in status['arms'].values()) else 'RESEARCH_Q3_FAILED_NO_ELO'
 except BaseException as e:status.update(status='INCOMPLETE_NO_ELO',error=repr(e));raise
 finally:
  for p in ps:
   if p.poll() is None:p.terminate()
  for p in ps:
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:p.kill();p.wait()
  for f in logs:f.close()
  status['wall_s']=time.monotonic()-starts;write(OUT/'TRAINING_RECEIPT.json',status);print('SF19_TRAIN_RECEIPT_SHA256',sha(OUT/'TRAINING_RECEIPT.json'),flush=True)
def validated_cpu_gate(args):
 # Holdout parsing belongs on a CPU-only session. This GPU stage checks the exact pinned CPU receipt,
 # immutable transfer bytes, source, and exclusion hashes; it never waives a failed/missing CPU gate.
 f=one('SF19_CPU_GATE_RECEIPT.json',args.cpu_gate_sha);g=read(f)
 need(g['status']=='GATE_PASS_RESEARCH_NOT_PRODUCTION' and g['rows']=={'train':100000,'validation':5000} and g['research_only'] and not g['production_promotion'] and g['missing_local_holdouts']==8 and g['cross_cloud_join_pending'] and g['sealed_reference_not_uploaded'],'CPU receipt status')
 need(g['local_transfer_archive_sha256']==args.archive_sha and g['transfer_manifest_sha256']==args.transfer_sha and g['assembly_sha256']==args.status_sha and g['cohort_sha256']==COHORT and g['devval_sha256']==DEVVAL and g['exclusion_receipt_sha256']==args.exclusion_sha and g['prior_match_sha256s']==scale.PRIOR9+args.extra_match and all(n==0 for h in g['known_hits'].values() for n in h.values()),'CPU receipt pins and known exclusion outcome')
 need(g['source_commit']==core.C and g['source_manifest_sha256']==core.SM,'source receipt')
 # Re-read the same private data version. A different archive, member, or holdout digest fails closed.
 root=extract_transfer(args);s=read(root/'STATUS.json');need(g['source_manifest_sha256']==core.SM and g['pack_manifest_pins']==s['manifests'],'matched pack pins')
 x=one('EXCLUSION_RECEIPT.json',args.exclusion_sha);e=read(x);q=x.parent/e['file'];need(e['external_calibration_frozen_and_completed_paths_covered'] and e['all_accessible_prior_match_paths_covered'] and e['prior_match_sha256s']==g['prior_match_sha256s'] and q.parent==x.parent and sha(q)==e['sha256'] and q.stat().st_size==8*e['count'],'exclusion inventory changed')
 src=None
 for p in ROOT.rglob('SOURCE_MANIFEST.json'):
  if p.is_file() and sha(p)==core.SM:
   m=read(p)
   if m['ref']==core.C and all((p.parent/z).is_file() and sha(p.parent/z)==h for z,h in m['sha256'].items()):src=p.parent;break
 need(src is not None,'exact trainer source absent');sys.path.insert(0,str(src/'tools'));g['cpu_gate_sha256']=args.cpu_gate_sha;g['remote_transfer_mode']=args.transfer_mode;g['remote_outer_archive_sha_verified']=args.transfer_mode=='TAR_OUTER_AND_MEMBER_SHA_VERIFIED';return src,root,g

def main():
 a=argparse.ArgumentParser();a.add_argument('--status-sha',required=True);a.add_argument('--archive-name',required=True);a.add_argument('--archive-sha',required=True);a.add_argument('--transfer-sha',required=True);a.add_argument('--exclusion-sha',required=True);a.add_argument('--extra-match',action='append',default=[]);a.add_argument('--cpu-gate-sha');a.add_argument('--execute',action='store_true');args=a.parse_args()
 if args.execute:
  need(args.cpu_gate_sha is not None,'GPU training requires pinned prior CPU gate');src,root,g=validated_cpu_gate(args);print('SF19_CPU_GATE_REVALIDATED',args.cpu_gate_sha,flush=True);train(src,root,g,args)
 else:
  need(not args.cpu_gate_sha and not list(Path('/dev').glob('nvidia[0-9]*')),'gate-only must be a fresh CPU session');src,root,g=verify_gate(args);p=Path('/kaggle/working/SF19_CPU_GATE_RECEIPT.json');need(not p.exists(),'gate output already exists');write(p,g);print('SF19_CPU_GATE_PASS_SHA256',sha(p),json.dumps(g,sort_keys=True),flush=True)
if __name__=='__main__':main()
