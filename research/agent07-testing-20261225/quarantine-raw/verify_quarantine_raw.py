#!/usr/bin/env python3
"""Independent Stage-A RAW quarantine terminal verifier, read-only on all inputs.

No producer import, no source engine/teacher/training/selection. Review-only code:
requires exact terminal exit0 receipt and separate exclusive verification lease.
AG07 verifies the OLD KNOWN path exclusion, not the unindexed historical join.
"""
import argparse,ast,collections as C,csv,datetime as dt,gzip,hashlib,io,json,math,os,random,re,runpy,signal,stat,sys,tempfile
from pathlib import Path
import chess,chess.pgn
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import verify_special as v

RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'; SEED=2600950000; ATTEMPTS=6000; BATCH=32
OUT='day25-expansion/agent05-v3-diff-quarantine-raw'
SOURCE='day25-expansion/agent05-v3'
PACKAGE='day25-expansion/agent05-differential-quarantine-prereg'
NORMAL_SHA='03fba88c65f6aeee8a4bdaca20ceef551659709268b41230bd729373fdacaa23'
SPECIAL_SHA='8ed704a8ffa57456f5902b0f0a77a3379d7305e12271897c15a747bb2c53d739'
SPECIAL_VERIFIER_SHA='acb1b71dbe7597a8b28b6402dd358431b0a6c95ad8002990faa4669b3c57edc6'
REFREEZE_SHA='c579c24298c96308fdb0efa719ef29cc763854b10f232180617d38fd6adb1935'
PRODUCE_SHA='292c52f28f69bfc9682ecb4d0fe5e913575110a7d0d0dd8395de1b722993803b'
SCALE_SHA='398d97a8a1656262ee53865f3a4bb4de6a634559f8123dae24cdbfac8122a5de'
METADATA_FLOOR='day25-expansion/agent05-quarantine-remaining-scopes/OTHER-SCOPES-METADATA.json'; METADATA_FLOOR_SHA='ae8cfd6ed843a938ea370f03d6103e3b5786c6ef403e2339c9c7fa2306211ee4'
BROAD_METADATA='day25-expansion/agent05-quarantine-outer-inventory/OUTER-METADATA-DRAFT.json'; BROAD_METADATA_SHA='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd'
BROAD_ROLE_DELTA='day25-expansion/agent05-quarantine-outer-inventory/OUTER-ROLE-DELTA.json'; BROAD_ROLE_DELTA_SHA='425d6976230f504dc320d595a564dcbd3a41d2899df06a0dccffa5b96d404d9b'
BROAD_PATHS_SHA='a18993bfd6015b083d5d1d25b4728c68ad3ca90273e0d614d66453dd2904205d'
ADD_ROOT='day25-expansion/agent05-quarantine-outer-inventory'
ORIGINAL_HASH_LEDGER=ADD_ROOT+'/OUTER-HASH-COMPOSITION-INDEPENDENT.json'
ORIGINAL_HASH_LEDGER_SHA='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5'
ADD_LEDGER=ADD_ROOT+'/OUTER-ADDITIVE-MANDATORY-LEDGER.json'
ADD_LEDGER_SHA='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'
ADD_PATHS_SHA='3fb9cf937ceed7404df934229e7c6944381308f9fda61c07b2b816d427df541d'
ADD_FILES_SHA='1f9e22e36658debf6f8c717f4487aad99356561215ba8df73ae6973f35cb0805'
ADD_META_PINS={
 'HASH-B4-PLAN.json':'b0188f2a22ba75f1d5ed229048f09cd73b03f37c725931e676a897aa89e92b4a',
 'hash_b4.py':'fc2a43ad7a0ce80ffa800c5c780c4d970af1413d0a3676593c051fc76de024ef',
 'HASH-B5-PLAN.json':'1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe',
 'hash_b5.py':'09a3f4d77c9faace2610b918f2f52d7e68d646ac549f46b7c697d44f4eb82b4f',
 'HASH-B6-PLAN.json':'e9fb1836384aeab9a99ec58267a1bcad1c3ed8a4076794ddcb2f39af42a53f65',
 'hash_b6.py':'ce7f318cfee95ee64db4df5230946b9e575c4462809244556403e092f3ec61da',
 'HASH-B7-PLAN.json':'b65a02aa31ac919f4ea2153483debf3e079f46f0c7d8783ca288c6625ddd855c',
 'hash_b7.py':'fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e',
 'OUTER-157-ROLE-EVIDENCE-DRAFT.json':'a4c74cc146a592156a4268d9a526d8da5cbb4678498c8809efd42f56ef40c039',
 'B4-REVIEW-97-ROLE-DRAFT.json':'d754be485c12a0a02bf1ba5a746d3db4bc674a65c72bcc582b4b64c7ac18a8f5',
 'B7-DIRECT-COPY-BYTE-LINK-PROOF.json':'ccbcb1a865c2fac01f816a9ea8005ec8741ad9323eeef86d2661256d6d716d9d',
 'E112-B7-AG07-RETRY2-ACTUAL.json':'8cf13950b9b4fe26d364119ccb4e4c53b77cadc8cfbde56e86d05fabc04e8df7',
 'E110-TELEMETRY-AG07-RETRY-ACTUAL.json':'c30f1612330bc6f9695d21e152dc356d26fabd8c6fb2d7cad13c15a375484915',
 'E110-EARLY-MANIFEST-AG07-ACTUAL.json':'733e0aae16f71477aee962be839b5d917ab96066047060a26a2a5a21851cb46f',
}

ADD_VERIFIER_PINS={4:'367e8c97902015cedd015b4e35276f72c7ca1577f5becd024998338dcb6c1e0c',5:'aa09bf930c5ac6c2b16980129746620fd3a13c7320b567f6cde2d58bed172dcb',6:'ba28668514511c795a1cdf26c6988728e6863d04c48e07a59968a42ab04e94b0',7:'0453761454083454a7960cdebf806a21af21e4752b27635805783c5f9d200742'}
ADD_PIN_MAP={ORIGINAL_HASH_LEDGER:ORIGINAL_HASH_LEDGER_SHA,ADD_LEDGER:ADD_LEDGER_SHA,**{ADD_ROOT+'/'+k:v for k,v in ADD_META_PINS.items()}}
SEED_SHA='1354585a87fe1c99ae2d3b506c3995573f6b02f91a4721ef7d758fa2fd29f3ee'
COMPLETE_SCOPE='gen17-night/shard-*'; PARTIAL_SCOPE='gen17-night/reportless-3-available-raw'
PARTIAL_COMMIT='a0e607a0bb83233c10382a95d79578564e8b36cf'; PARTIAL_CODE='day25-expansion/agent04-fullpath-join'
PARTITION_PINS={PARTIAL_CODE+'/partial_pathjoin.py':'a16fbbf125e3775da1acb5686f9ca5f6dec8254a01eed37d5dc11131b1a5d742',PARTIAL_CODE+'/pathjoin_stream.py':'2e0cd349df2dee0946bf1fc271b33e9e5901278b35c5d0be7c833778a8e509e2',PARTIAL_CODE+'/pathjoin.cpp':'ac70f2327d4f8f7e9ba451809ce897f393270ea1c2577beba3cd562af03ee190','gen17-night/selfplay_equalgame_scout_realized_noteacher.cpp':'ccc4a5ccbd82bc8aba98d6682d668bf9d6546b59d514fa1b0e9a3d0054403517'}
PARTIAL_DIRS={'gen17-night/shard-244535600-2400-40000':(244535600,244538000),'gen17-night/shard-244540400-2400-40000':(244540400,244542800),'gen17-night/shard-244705280-2400-40000':(244705280,244707680)}
PARTIAL_STDERR={f'gen17-night/shard-244535600-2400-40000/worker{i}.stderr'for i in (0,2,4,6)}
MISSING_PARTIAL=sorted(f'{d}/{n}'for d in PARTIAL_DIRS for n in ('REPORT.json','games-complete.jsonl'))
HEX=re.compile(r'[0-9a-f]{64}\Z')
UCI=re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?\Z')
LEASE_RE=re.compile(r'LEASE-([0-9a-f]{64})\.json\Z')
BASE_FILES={'CONTRACT.json','JOBS.jsonl','PRIOR-KNOWN-MANIFEST.json','RAW-REPORT.json'}
EXPECTED_BINDINGS={'r2_review','r2_receipt','r2_proof','normal_receipt','special_receipt','historical_inventory','historical_inventory_review','concept_review','static_review','seed_reservation','partial_scope_policy','known_plan','known_plan_review'}
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
digest=lambda b:hashlib.sha256(b).hexdigest()
jl=lambda xs:b''.join(canon(x)+b'\n'for x in xs)
def need(x,msg):
 if not x:raise ValueError(msg)
def issha(x):return isinstance(x,str)and HEX.fullmatch(x)is not None
def sha(f):
 before=f.lstat();need(stat.S_ISREG(before.st_mode)and not f.is_symlink(),'regular immutable input')
 sig=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
 with f.open('rb')as h:
  need(sig(os.fstat(h.fileno()))==sig(before),'opened input changed')
  got=hashlib.file_digest(h,'sha256').hexdigest()
  need(sig(os.fstat(h.fileno()))==sig(before)and sig(f.lstat())==sig(before),'input changed while hashing')
 return got
def pairs(xs):
 d={}
 for k,x in xs:need(k not in d,'duplicate JSON field '+k);d[k]=x
 return d
def bad_const(x):raise ValueError('invalid JSON constant '+x)
def decode(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=bad_const)
def read(f):
 need(f.stat().st_size<=32*2**20,'bounded metadata file');return decode(f.read_bytes())
def readj(f):
 with f.open('rb') as fd:
  while True:
   b=fd.readline(4*2**20+1)
   if not b:break
   need(len(b)<=4*2**20 and b.endswith(b'\n'),'oversize/unterminated JSONL');yield decode(b)
def rel(root,name):
 p=Path(name);need(not p.is_absolute()and '..'not in p.parts and p.as_posix()==str(name),'unsafe relative path')
 q=root
 for part in p.parts:q=q/part;need(not q.is_symlink(),'symlink '+str(q))
 need(q.is_file(),'missing regular file '+str(q));return q
def exact_raw(b):
 with gzip.GzipFile(fileobj=io.BytesIO(b),mode='rb')as f:raw=f.read(4*2**20+1)
 need(len(raw)<=4*2**20,'oversized gzip envelope');r=decode(raw)
 need(raw==canon(r)+b'\n'and gzip.compress(raw,compresslevel=1,mtime=0)==b,'gzip exact lossless canonical bytes');return r
def file_refs(root,out,n=ATTEMPTS):
 expected=BASE_FILES|{f'RAW-{b:06d}.json.gz'for b in range(0,n,BATCH)}
 need(out.is_dir()and not out.is_symlink(),'isolated raw directory')
 files=list(out.iterdir());leases={x.name for x in files if LEASE_RE.fullmatch(x.name)}
 need(1<=len(leases)<=8 and {x.name for x in files}==expected|leases and all(x.is_file()and not x.is_symlink()for x in files),'exact raw-only terminal artifact set')
 return [dict(path=str(x.relative_to(root)),sha256=sha(x),bytes=x.stat().st_size)for x in sorted(files)]
def binding_paths(root,contract,mapping):
 # The binding-file map is supplied by the coordinator solely to locate immutable
 # bytes originally content-bound in the actual source contract. No opaque grant.
 need(set(mapping)==EXPECTED_BINDINGS,'exact prerequisite binding file keys')
 keys={k+'_sha256'for k in mapping};need(set(contract['bindings'])==keys,'exact source contract binding keys')
 out={}
 for k,name in mapping.items():
  f=rel(root,name);need(sha(f)==contract['bindings'][k+'_sha256'],'source binding mismatch '+k);out[k]=f
 return out
def utc(s):
 x=dt.datetime.fromisoformat(s);need(x.tzinfo is not None and x.utcoffset()==dt.timedelta(0),'UTC timestamp');return x
def check_gen_lease(doc,bind):
 expected=dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=RUN,stage='raw_generate',lease_id=doc.get('lease_id'),issued_utc=doc.get('issued_utc'),expires_utc=doc.get('expires_utc'),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=bind,raw_quarantine_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and isinstance(doc['lease_id'],str)and doc['lease_id'].startswith('DOT-') and 0<(utc(doc['expires_utc'])-utc(doc['issued_utc'])).total_seconds()<=5400,'historical generation lease mismatch')
def check_seed(root,path):
 need(sha(path)==SEED_SHA,'root exact draft Rev143 seed receipt');x=read(path)
 expected=dict(schema='AG05_DIFF_QUARANTINE_ROOT_SEED_RESERVATION_V1',run=RUN,registry_artifact_path=x.get('registry_artifact_path'),registry_artifact_sha256=x.get('registry_artifact_sha256'),registry_commit_sha=x.get('registry_commit_sha'),registry_revision=x.get('registry_revision'),reservation_job_id=x.get('reservation_job_id'),seed_start=SEED,seed_end_exclusive=SEED+ATTEMPTS,reviewed_by='Ram Dotman',no_overlap_confirmed=True,scope='DRAFT_ONLY_RAW_QUARANTINE',source_generation_authorized=False,original_pre_generation_contract_remains_blocked=True)
 need(x==expected and issha(x['registry_artifact_sha256'])and isinstance(x['registry_commit_sha'],str)and re.fullmatch('[a-f0-9]{40}',x['registry_commit_sha']) and type(x['registry_revision'])is int and x['registry_revision']>=143 and isinstance(x['reservation_job_id'],str),'exact draft root seed reservation')
 f=rel(root,x['registry_artifact_path']);need(sha(f)==x['registry_artifact_sha256'],'seed registry exact bytes');registry=read(f)
 need(registry.get('schema')==1 and registry.get('revision')==x['registry_revision'] and registry.get('dispatcher')=='Ram Dotman' and isinstance(registry.get('jobs'),list),'coordinator registry actual')
 matches=[j for j in registry['jobs']if j.get('id')==x['reservation_job_id']];need(len(matches)==1,'unique actual namespace reservation');job=matches[0];cfg=job.get('config',{})
 need(job.get('status')in('blocked','queued','planned','reserved','draft')and(job.get('run_id')==RUN or cfg.get('source_run')==RUN)and cfg.get('seed_start')==SEED and cfg.get('seed_end_exclusive')==SEED+ATTEMPTS and cfg.get('seed_scope')=='DRAFT_ONLY_RAW_QUARANTINE'and cfg.get('source_generation_authorized')is False,'registry reservation not source authority')
 for j in registry['jobs']:
  if j is job:continue
  lo=j.get('config',{}).get('seed_start');hi=j.get('config',{}).get('seed_end_exclusive')
  if type(lo)is int and type(hi)is int:need(lo<hi and (hi<=SEED or lo>=SEED+ATTEMPTS),'registry typed seed overlap')
 return dict(seed_reservation_sha256=sha(path),registry_artifact_sha256=sha(f),registry_revision=registry['revision'],registry_commit_sha=x['registry_commit_sha'],reservation_job_id=x['reservation_job_id'],scope='DRAFT_ONLY_RAW_QUARANTINE')
def check_reviews(root,paths):
 plan=read(paths['known_plan']);static=read(paths['static_review']);code=static.get('pins')
 need(isinstance(code,dict)and code and all(issha(h)and sha(rel(root,p))==h for p,h in code.items()),'reviewed exact source dependencies drift')
 need(all(code.get(k)==h for k,h in {
  'day25-expansion/agent05-v3/source_scale_v3.py':SCALE_SHA,
  'day25-expansion/agent05-v3/source_v3_parallel.py':v.DRIVER,
  'day25-expansion/agent05-source-driver/rare_fresh_source_v2_r2_verifyfix.py':v.BASE,
  'gen17-night/selfplay_equalgame_scout_realized_noteacher':v.BINARY,
  'gen17-recovery/gen13-c0.bnn':v.NET,
 }.items())and all(code.get(k)==h for k,h in {**PARTITION_PINS,**ADD_PIN_MAP,BROAD_METADATA:BROAD_METADATA_SHA,BROAD_ROLE_DELTA:BROAD_ROLE_DELTA_SHA}.items())and all(PACKAGE+'/'+name in code for name in ('CONTRACT.json','quarantine_common.py','quarantine_raw_source.py','quarantine_freeze_guard.py')),'mandatory independent code pins')
 def rv(stage,bind):return dict(schema='AG05_AG07_DIFF_QUARANTINE_REVIEW_V1',run=RUN,stage=stage,reviewed_by='AG07',substantive_independent_review_pass=True,pins=code,bindings=bind,quarantine_source_distribution_distinct=True,original_pre_generation_contract_remains_blocked=True,training_authorized=False,global_historical_clearance=False)
 need(len(code)==57 and digest(canon(code))=='9dd73f92f75e64ee05563f0bf840a4b3d3d37dad459b9d6f54f58a51772bc64b' and static==rv('pipeline_static',{}),'exact 57-pin static review')
 bound={k+'_sha256':sha(f)for k,f in paths.items()if k!='known_plan_review'}
 need(read(paths['known_plan_review'])==rv('known_plan',bound),'actual known-plan exact independent review')
 con=read(paths['concept_review']);need(con==dict(schema='AG05_DIFF_QUARANTINE_ROOT_CONCEPTUAL_REVIEW_V1',run=RUN,repository='Cola968/blackthink',issue=57,claude_comment_id=con.get('claude_comment_id'),reviewed_by='Ram Dotman',root_decision='PROCEED_QUARANTINE_REFERENCE_ONLY',original_pre_generation_contract_remains_blocked=True,quarantine_source_distribution_distinct=True,ag04_ag07_concept_review_sound=True,training_authorized=False)and type(con['claude_comment_id'])is int and con['claude_comment_id']>0,'exact prospective conceptual review')
 need(plan['code_pins_sha256']==digest(canon(code)) and plan['schema']=='AG05_DIFF_QUARANTINE_KNOWN_PLAN_V1' and plan['run']==RUN and plan['seed_start']==SEED and plan['seed_end_exclusive']==SEED+ATTEMPTS and plan['attempts']==ATTEMPTS and plan['unindexed_historic_membership_not_prechecked'] is True and not any(plan[k]for k in ('global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized')),'known-only plan scope')
 need(check_seed(root,paths['seed_reservation'])==plan['seed_reservation'],'known plan exact reservation summary')
 return plan,code

def mandatory_inventory(root):
 mandatory=set()
 for d in (root/'gen17-night').glob('shard-*'):
  need(d.is_dir()and not d.is_symlink(),'historical shard scope')
  fs=[d/'REPORT.json',d/'jobs.json',d/'games-complete.jsonl']+sorted(d.glob('worker*.jsonl'));need(len(fs)>3,'missing scoped worker file')
  for f in fs:mandatory.add(str(f.relative_to(root)))
 for dirname in ('gen17-night','day25-expansion'):
  for pattern in ('*worker*.jsonl','games-complete.jsonl','COMPLETE-GAMES.jsonl'):
   for f in (root/dirname).rglob(pattern):mandatory.add(str(f.relative_to(root)))
 return mandatory

def required_inventory(root,partition_refs=None):
 floorfile=rel(root,METADATA_FLOOR);need(sha(floorfile)==METADATA_FLOOR_SHA,'other-scope metadata floor pin')
 floor=read(floorfile);need(floor.get('full_scope_complete')is False,'metadata floor not pass')
 expected={}
 if partition_refs is None:mandatory=mandatory_inventory(root)
 else:
  mandatory=set(partition_refs)
  for dirname in ('gen17-night','day25-expansion'):
   for pattern in ('*worker*.jsonl','games-complete.jsonl','COMPLETE-GAMES.jsonl'):
    for f in (root/dirname).rglob(pattern):
     need(f.is_file()and not f.is_symlink(),'historical candidate path');mandatory.add(str(f.relative_to(root)))
  need(all(not(root/x).exists() and not(root/x).is_symlink()for x in MISSING_PARTIAL),'unexpected partial completion artifact')
 for s in floor['scopes'].values():
  for x in s['files']:
   old=expected.setdefault(x['path'],x.get('existing_manifest_sha256'));need(old==x.get('existing_manifest_sha256'),'metadata floor pin conflict')
 required=set(expected)|mandatory
 for dirname in ('gen17-night','gen17-gpu-prep','gen17-quality','gen17-recovery','day25-expansion','compute-coordinator-20261225','bt-feature-audit','blackthink-audit'):
  d=root/dirname
  if not d.exists():continue
  for f in d.rglob('*'):
   if not f.is_file():continue
   name=str(f.relative_to(root));n=f.name.lower()
   if name.startswith(OUT+'/'):continue
   suffix=f.suffix
   hard=(n.endswith('.pgn')or n.endswith('games.tsv')or n.endswith('moves.tsv')or n=='openings.tsv'or ('openings'in n and suffix=='.jsonl')or n in ('games-complete.jsonl','complete-games.jsonl')or ('worker'in n and suffix=='.jsonl')or ('/gworker'in name and n=='raw.jsonl')or ('shard-'in name and n=='jobs.json')or any(name.startswith('day25-expansion/'+x+'/')and n.startswith('raw-')for x in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')))
   candidate=hard or n in ('raw.jsonl','jobs.jsonl','jobs.json','holdout.jsonl')or suffix.lower()=='.epd'or('game'in n and suffix in ('.jsonl','.tsv','.json'))or('opening'in n and suffix in ('.jsonl','.tsv','.json'))
   if candidate:required.add(name)
   if hard:mandatory.add(name)
 for name in required:rel(root,name)
 return required,mandatory,expected

def partition_metadata(root,complete,partial):
 # Reuse only independently reviewed AG04 metadata adapter; never invoke its native path join.
 need(all(sha(rel(root,k))==h for k,h in PARTITION_PINS.items()),'pinned partition dependencies')
 sys.path.insert(0,str(root/PARTIAL_CODE));import partial_pathjoin as a
 need(Path(a.__file__).resolve()==root/PARTIAL_CODE/'partial_pathjoin.py' and Path(a.base.__file__).resolve()==root/PARTIAL_CODE/'pathjoin_stream.py','exact partition import')
 m=a.partition_metadata(root,complete,partial,SEED,ATTEMPTS,True)
 need(m['complete_report_files']==4470 and m['partial_path_files']==27 and m['partial_nonpath_files']==4 and m['complete_report_counts']==dict(shards=432,worker_files=3174,attempts=528440,complete=184819) and m['partial_planned_jobs']==7200 and m['all_gen17_relative_path_partition_metadata_valid']is True and m['full_complete_report_replay']is False and m['alias_classification']['alias_dedupe_authorized']is False and m['alias_classification']['partial_path_aliases_no_dedupe']is True,'exact partial/complete metadata, not replay')
 return m

def policy_document(bind):
 need(set(bind)=={'historical_inventory_sha256','complete_gen17_manifest_sha256','partial_gen17_manifest_sha256','gen17_partition_metadata_sha256'} and all(issha(h)for h in bind.values()),'partial policy exact hash bindings')
 return dict(schema='AG05_DIFF_QUARANTINE_ROOT_PARTIAL_SCOPE_POLICY_V1',source_run=RUN,reviewed_by='Ram Dotman',scope='DRAFT_RAW_QUARANTINE_ONLY',bindings=bind,missing_report_and_complete_paths=MISSING_PARTIAL,planned_job_openings=7200,all_planned_job_prefixes_pre_source_exclusion_required=True,partial_extant_worker_paths_join_before_first_freeze=True,missing_worker_suffixes_unknown=True,planned_attempts_are_not_actual_attempts=True,planned_attempts_terminal_complete=False,all_available_scope_join_required_before_freeze=True,original_pre_generation_contract_remains_blocked=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)

def check_class(c,role,strict_replay,strict_support,path_required,mandatory,raw,scopes,name,expected):
 need(isinstance(c,dict)and issha(c.get('sha256'))and type(c.get('bytes'))is int and c['bytes']>=0 and (expected.get(name) is None or expected[name]==c['sha256']),'classification file identity')
 if name in strict_replay:need(role=='REPLAY_REQUIRED','exact GEN17 raw/job/complete path must replay')
 if name in strict_support:need(role=='SUPPORT_METADATA','exact GEN17 report/stderr is nonpath support')
 if name in path_required:need(role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED'),'path-bearing history cannot be metadata')
 if role=='NON_CHESS_METADATA':
  need(set(c)=={'role','scope','sha256','bytes','reason'}and c['scope']is None and name not in mandatory and name not in raw and isinstance(c['reason'],str)and c['reason'].strip(),'mandatory prior history cannot be metadata')
 else:
  need(role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED','SUPPORT_METADATA')and set(c)=={'role','scope','sha256','bytes'}and c['scope']in scopes and name in scopes[c['scope']]and raw.get(name)==(c['sha256'],c['bytes']),'classification source scope identity')

def broad_discover(root,base_paths):
 # Independent metadata-only discovery with the frozen V2 candidate criteria.
 extra=set();exclude=('day25-expansion/agent05-quarantine-outer-inventory/','day25-expansion/agent05-quarantine-remaining-scopes/','day25-expansion/agent05-differential-quarantine-prereg/',OUT+'/')
 for d in root.iterdir():
  if not d.is_dir()or not d.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
  for f in d.rglob('*'):
   if not f.is_file():continue
   name=str(f.relative_to(root));n=f.name.lower();ext=f.suffix.lower()
   if name in base_paths or name.startswith(exclude):continue
   if name.startswith('gen17-night/shard-'):
    if n in ('retained.jsonl','excluded.jsonl'):extra.add(name)
    continue
   if ext in ('.zip','.gz','.tgz','.tar','.7z','.xz','.zst','.btd','.epd','.pgn','.u64')or (ext in('.json','.jsonl','.tsv','.txt','.csv')and any(k in n for k in ('fen','moves','positions','keys','holdout','path','openings','raw','games','sample'))):extra.add(name)
 for f in root.glob('*.zip'):
  if f.name.startswith(('GEN17','blackthink-')):extra.add(f.name)
 return extra

def broad_floor(root,required):
 mf=rel(root,BROAD_METADATA);df=rel(root,BROAD_ROLE_DELTA);need(sha(mf)==BROAD_METADATA_SHA and sha(df)==BROAD_ROLE_DELTA_SHA,'exact broad metadata/role-delta pins');m=read(mf);d=read(df)
 need(m['schema']=='AG05_QUARANTINE_OUTER_METADATA_DRAFT_V2'and m['source_run']==RUN and m['status']=='BLOCK_METADATA_ONLY_UNREVIEWED'and m['actual_raw_sha_reverified']is False and m['global_historical_clearance']is False,'metadata not clearance')
 ps=m['paths'];need(type(ps)is dict and len(ps)==8869 and digest(canon(sorted(ps))+b'\n')==BROAD_PATHS_SHA,'fixed exact broader candidate floor')
 need(d['schema']=='AG05_OUTER_METADATA_ROLE_DELTA_V1'and d['base_metadata_sha256']==BROAD_METADATA_SHA and d['candidate_paths_sha256']==BROAD_PATHS_SHA and d['all_roles_proposed_not_reviewed']is True and d['remaining_review_required']==157,'exact broad role correction')
 changes=d['changes'];need(type(changes)is dict and len(changes)==233 and set(changes)<=set(ps)and sum(x['proposed_role']=='REPLAY_REQUIRED'for x in changes.values())==227,'exact broad role delta')
 strict={name for name,x in changes.items()if x['proposed_role']=='REPLAY_REQUIRED'};roles={};pins={}
 for name,x in ps.items():
  f=rel(root,name);st=f.stat();need(st.st_size==x['bytes']and st.st_mtime_ns==x['mtime_ns'],'broad metadata stat drift '+name)
  if name in changes:need(x['proposed_role']==changes[name]['previous'],'previous proposed role')
  roles[name]=changes.get(name,x)['proposed_role'];pins[name]=x.get('existing_sha256')
 need((set(required)|broad_discover(root,required))==set(ps),'broader candidate discovery drift requires independent metadata refreeze')
 return roles,pins,strict


def additive_floor(root,broad_roles):
 # Independently recompose exact producer+independent hash ledger identities and metadata-only discovery using own pinned B4–B7 checkers.
 import importlib.util
 for k,h in ADD_PIN_MAP.items():need(sha(rel(root,k))==h,'immutable additive metadata pin '+k)
 o=read(rel(root,ORIGINAL_HASH_LEDGER));a=read(rel(root,ADD_LEDGER))
 need(o['actual_file_count']==8869 and o['all_8869_independent_hashes_verified'] is True and o['all_prior_coverage_complete'] is False and digest(canon(o['files'])+b'\n')==o['files_sha256'],'original independent ledger')
 need(a['schema']=='AG05_OUTER_ADDITIVE_MANDATORY_LEDGER_V1' and a['source_run']==RUN and a['status']=='INDEPENDENT_SCOPED_BYTE_EQUALITY_ROLE_AND_LEGAL_HISTORY_BLOCK' and a['original_8869_composition_sha256']==ORIGINAL_HASH_LEDGER_SHA and a['original_8869_files_sha256']==o['files_sha256'] and a['addendum_count']==5077 and a['addendum_bytes']==546217563 and a['addendum_files_sha256']==ADD_FILES_SHA==digest(canon(a['files'])+b'\n') and a['all_original_plus_addenda_count']==13946 and a['all_original_plus_addenda_bytes']==7099006932 and a['all_scoped_byte_digests_independently_verified'] is True and a['all_scoped_roles_independently_reviewed'] is False and a['all_prior_coverage_complete'] is False and a['global_historical_clearance'] is False,'additive byte equality only')
 orig={x['path']:x for x in o['files']};add={x['path']:x for x in a['files']}
 need(len(orig)==8869 and set(orig)==set(broad_roles) and len(add)==5077 and not(set(orig)&set(add)) and digest(canon(sorted(add))+b'\n')==ADD_PATHS_SHA==a['addendum_ordered_paths_sha256'],'exact disjoint candidate scope')
 for n,x in {**orig,**add}.items():need(x['independent_exact_file_digest_equality'] is True and issha(x['sha256']) and type(x['bytes'])is int and rel(root,n).stat().st_size==x['bytes'],'independent prior ref and stat')
 def mod(i):
  f=Path(__file__).parent/f'verify_hash_b{i}.py';need(sha(f)==ADD_VERIFIER_PINS[i],'exact independent discovery helper')
  z=importlib.util.spec_from_file_location(f'_ag07_add_b{i}',f);m=importlib.util.module_from_spec(z);z.loader.exec_module(m);return m
 plans={i:read(rel(root,ADD_ROOT+f'/HASH-B{i}-PLAN.json')) for i in (4,5,6,7)}
 by={i:{x['path'] for x in plans[i]['files']} for i in plans}
 need(tuple(len(by[i]) for i in by)==(261,2384,11,37),'exact batch membership')
 for i,tag in [(4,'E109-B4'),(5,'E110-B5'),(6,'E111-B6'),(7,'E112-B7')]:
  need(by[i]=={n for n,x in add.items() if x['batch']==tag},'exact typed addendum membership')
  prod=read(rel(root,ADD_ROOT+'/'+tag+'-ACTUAL.json'));indpath=tag+('-AG07-RETRY2-ACTUAL.json' if i==7 else '-AG07-ACTUAL.json');ind=read(rel(root,ADD_ROOT+'/'+indpath));bind=a['addendum_bindings'][tag]
  need(sha(rel(root,ADD_ROOT+'/'+tag+'-ACTUAL.json'))==bind['producer_receipt_sha256']==ind['producer_receipt_sha256'] and sha(rel(root,ADD_ROOT+'/'+indpath))==bind['independent_receipt_sha256'] and ind['independent_exact_file_digest_equality'] is True and ind['files_sha256']==prod['files_sha256']==bind['files_sha256']==digest(canon(prod['files'])+b'\n'),'actual pair byte proof')
  need({x['path']:(x['sha256'],x['bytes']) for x in prod['files']}=={n:(add[n]['sha256'],add[n]['bytes']) for n in by[i]},'exact actual ledger rows')
 need(mod(4).discover(root,set(orig))==by[4] and mod(5).discover(root,set(orig)|by[4])==by[5] and mod(6).discover(root)==by[6],'independent finite scope drift')
 k={**orig,**{n:add[n] for n in by[4]|by[5]|by[6]}}
 need(mod(7).discover(root,plans[7],k)==by[7],'independent all direct cohort gaps drift')
 stats={n for n,x in add.items()if x['batch']=='E110-TELEMETRY'};actual=set()
 for x in plans[5]['scopes']:
  d=root/x['directory']/'stats';names={f.name for f in d.iterdir()if f.is_file()};need(d.is_dir() and not d.is_symlink() and names=={f'{i:09d}.json'for i in range(x['raw_count'])},'stats namespace drift')
  actual|={str((d/n).relative_to(root))for n in names}
 need(stats==actual and len(stats)==2384 and set(add)==set.union(*by.values(),stats),'exact addendum full union')
 t=read(rel(root,ADD_ROOT+'/E110-TELEMETRY-AG07-RETRY-ACTUAL.json'));al=read(rel(root,ADD_ROOT+'/E110-EARLY-MANIFEST-AG07-ACTUAL.json'));copies=read(rel(root,ADD_ROOT+'/B7-DIRECT-COPY-BYTE-LINK-PROOF.json'))
 need(t['all_stats_byte_sha_equal'] is True and t['all_raw_game_digest_links_exact'] is True and t['no_raw_move_fen_pgn_history_fields'] is True and t['actual_legal_history_replayed'] is False and t['stats_files']==2384,'telemetry support exact')
 need(al['manifest_rows']==1999 and al['all_manifest_game_stats_digest_index_equal'] is True and al['absent_fallback_raw_index']==1938 and al['absent_fallback_raw_retained'] is True and al['no_alias_dedupe_authorized'] is True and al['actual_legal_history_replayed'] is False,'early alias retained')
 need(copies['all_37_expected_cohort_digest_matches'] is True and copies['retained_copy_source_sha_size_exact_matches']==36 and copies['all_original_and_copy_paths_retained'] is True and copies['no_alias_dedupe_authorized'] is True and copies['actual_prefix_identity_replayed'] is False,'copy identity not legal path proof')
 need({x['path'] for x in copies['refs']}==by[7],'exact copy refs')
 for x in copies['refs']:
  n=x['path'];need((x['sha256'],x['bytes'])==(add[n]['sha256'],add[n]['bytes']),'copy row mismatch');v=x.get('original_verified_sample_copy_alias')
  if v is not None:need((orig[v['path']]['sha256'],orig[v['path']]['bytes'])==(x['sha256'],x['bytes']),'exact original copy')
 roles={n:x.get('conditional_role_draft',x['proposed_role'])for n,x in add.items()};forced={n for n,x in add.items()if 'conditional_role_draft'in x}
 strict={n for n,x in roles.items()if x=='REPLAY_REQUIRED'};support=stats|{n for n in by[6]|by[7]if roles[n]=='SUPPORT_METADATA'};prefix={n for n in by[7]if roles[n]=='PREFIX_PROOF_REQUIRED'};mandatory={n for n,x in roles.items()if x in ('REPLAY_REQUIRED','PREFIX_PROOF_REQUIRED')}|support
 need((len(forced),len(strict),len(support),len(prefix),len(mandatory))==(97,2384,2388,36,4986) and strict==by[5],'strict effective addendum roles')
 return roles,{n:x['sha256']for n,x in {**orig,**add}.items()},forced,strict,support,prefix,mandatory,stats

def additive_review(r):
 expected=dict(original_8869_composition_sha256=ORIGINAL_HASH_LEDGER_SHA,additive_mandatory_ledger_sha256=ADD_LEDGER_SHA,addendum_candidate_paths_sha256=ADD_PATHS_SHA,roles_157_evidence_draft_sha256=ADD_META_PINS['OUTER-157-ROLE-EVIDENCE-DRAFT.json'],roles_97_evidence_draft_sha256=ADD_META_PINS['B4-REVIEW-97-ROLE-DRAFT.json'],early_manifest_independent_receipt_sha256=ADD_META_PINS['E110-EARLY-MANIFEST-AG07-ACTUAL.json'],telemetry_independent_receipt_sha256=ADD_META_PINS['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'],b7_independent_retry2_receipt_sha256=ADD_META_PINS['E112-B7-AG07-RETRY2-ACTUAL.json'],all_addendum_paths_independently_reviewed=True,known_role_link_gaps_retained=True,roles_157_explicit_gap_count=17)
 need(all(r.get(k)==v and (type(v)is not bool or r.get(k)is v)for k,v in expected.items()),'explicit independent additive role review')

def broad_role_evidence(root,r,cls,roles,strict,forced=frozenset(),verified_support=frozenset(),verified_bytes=None,prior_gaps=None):
 need(r.get('broad_metadata_floor_sha256')==BROAD_METADATA_SHA and r.get('role_delta_sha256')==BROAD_ROLE_DELTA_SHA and r.get('broad_candidate_paths_sha256')==BROAD_PATHS_SHA and r.get('broad_metadata_roles_reviewed')is True,'exact independent broad inventory review required')
 proofs=r['role_reclassification_proofs'];need(type(proofs)is dict,'typed per-path role proof');prior_gaps=prior_gaps or {}
 required=set()
 for name,role in roles.items():
  final=cls[name]['role']
  if name in strict or role=='REPLAY_REQUIRED':need(final=='REPLAY_REQUIRED','effective explicit raw/game/opening replay role must remain exact replay')
  if role=='PREFIX_PROOF_REQUIRED':need(final in ('PREFIX_PROOF_REQUIRED','ALIAS_PROOF_REQUIRED','REPLAY_REQUIRED'),'position identity cannot become metadata')
  if role!=final or role=='REVIEW_REQUIRED' or name in forced or name in prior_gaps or role=='SUPPORT_METADATA' and name not in verified_support and not(name.startswith('gen17-night/shard-') and (name.endswith('/REPORT.json')or name in PARTIAL_STDERR)):required.add(name)
 need(set(proofs)==required,'exact broad role proof coverage')
 relations={'UNDERLYING_PATH_ARTIFACT','ALIASED_FULL_PATH_ARTIFACT','PREFIX_SOURCE_ARTIFACT','TYPED_SCHEMA_EVIDENCE','NONCHESS_PROVENANCE','SCOPE_SUPPORT_ARTIFACT'}
 for name,ref in proofs.items():
  c=cls[name];need(set(ref)=={'path','sha256','bytes'}and issha(ref['sha256'])and type(ref['bytes'])is int and ref['bytes']>=0,'typed role proof ref')
  f=rel(root,ref['path']);need(f.stat().st_size==ref['bytes']and sha(f)==ref['sha256'],'immutable role proof bytes');doc=read(f)
  need(doc.get('schema')=='AG07_QUARANTINE_ROLE_PROOF_V1' and doc.get('agent')=='AG07'and doc.get('source_run')==RUN and doc.get('path')==name and doc.get('actual_file_sha256')==c['sha256']and doc.get('actual_file_bytes')==c['bytes']and doc.get('proposed_role')==roles[name]and doc.get('final_role')==c['role']and type(doc.get('reason'))is str and doc['reason'].strip()and doc.get('substantive_schema_or_provenance_reviewed')is True and doc.get('underlying_path_references_or_unknowns_retained')is True and doc.get('global_historical_clearance')is False,'actual per-path independent role proof')
  e=doc.get('evidence');gaps=doc.get('unknown_path_gaps');summary=doc.get('schema_summary')
  need(type(summary)is str and summary.strip()and type(e)is list and type(gaps)is list and all(type(z)is str and z.strip()for z in gaps)and len(set(gaps))==len(gaps)and(e or gaps),'typed evidence or explicit unknown path gaps')
  seen=set();kinds=set()
  for x in e:
   need(set(x)=={'path','sha256','bytes','relation'}and x['relation']in relations and issha(x['sha256'])and type(x['bytes'])is int and x['bytes']>=0 and (x['path'],x['relation'])not in seen,'typed role evidence ref');f=rel(root,x['path']);need(f.stat().st_size==x['bytes']and ((verified_bytes[x['path']]==(x['sha256'],x['bytes'])) if verified_bytes is not None and x['path'] in verified_bytes else sha(f)==x['sha256']),'actual evidence bytes')
   if x['path']in cls:need(cls[x['path']]['sha256']==x['sha256']and cls[x['path']]['bytes']==x['bytes'],'evidence classified bytes')
   seen.add((x['path'],x['relation']));kinds.add(x['relation'])
  if name in prior_gaps:
   need(doc.get('prior_gap_obligations')==prior_gaps[name],'explicit prior link gaps cannot disappear')
   resolved=doc.get('prior_gap_disposition');need(type(resolved)is dict and set(resolved)==set(prior_gaps[name]),'exact per-prior-gap disposition')
   for gap,status in resolved.items():
    if status=='UNKNOWN_RETAINED':need(gap in gaps,'unresolved prior gap must retain exact text')
    elif status=='BYTE_LINK_VERIFIED_LEGAL_REPLAY_PENDING':need(bool(kinds&{'UNDERLYING_PATH_ARTIFACT','ALIASED_FULL_PATH_ARTIFACT','PREFIX_SOURCE_ARTIFACT','SCOPE_SUPPORT_ARTIFACT'}),'byte-link gap needs exact typed source evidence')
    else:raise ValueError('unknown prior gap disposition')
  if c['role']=='NON_CHESS_METADATA':need(bool(kinds&{'NONCHESS_PROVENANCE','TYPED_SCHEMA_EVIDENCE'})and not gaps,'nonchess exclusion needs actual provenance')

def known_inventory(root,path,review_path,policy_path):
 # Exact available byte inventory; complete/partial adapter does only metadata checks.
 inv=read(path);need(inv.get('schema')=='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1'and inv.get('source_run')==RUN and inv.get('available_scopes_inventory_complete')is True and inv.get('independent_inventory_review_agent')=='AG07'and inv.get('unknown_historical_gaps_retained')is True and inv.get('global_historical_clearance')is False and inv.get('full_path_join_completed')is False,'independent frozen byte inventory scope')
 raw={};scopes={};docs={};hashes={}
 for ref in inv['scope_manifests']:
  scope=ref['scope'];need(set(ref)=={'scope','path','sha256','bytes'}and scope not in scopes,'scope manifest identity');scopes[scope]=set()
  f=rel(root,ref['path']);need(f.stat().st_size==ref['bytes']and sha(f)==ref['sha256'],'scope manifest changed');m=read(f);docs[scope]=m;hashes[scope]=ref['sha256']
  refs=m['files'];need(isinstance(refs,list)and refs,'scope file refs')
  if scope==COMPLETE_SCOPE:need(m['schema']=='AG04_GEN17_WHOLEPATH_SCOPE_V1'and m['scope']==scope and m['historical_clearance']is False and len(refs)==4470,'scoped GEN17 exact inventory')
  if scope==PARTIAL_SCOPE:
   need(m['schema']=='AG04_GEN17_PARTIAL_WHOLEPATH_SCOPE_V1'and m['scope']==scope and m['planned_attempts_are_not_actual_attempts']is True and m['unknown_historical_gaps_retained']is True and m['global_historical_clearance']is False and len(refs)==27 and type(m['nonpath_files'])is list and len(m['nonpath_files'])==4,'exact partial available-only scope')
   need({x['path']for x in m['nonpath_files']}==PARTIAL_STDERR and all(x['bytes']==0 and x['sha256']==digest(b'')for x in m['nonpath_files']),'exact empty stderr refs');refs=refs+m['nonpath_files']
  for x in refs:
   need(set(x)=={'path','sha256','bytes'}and issha(x['sha256'])and type(x['bytes'])is int and x['bytes']>=0 and x['path']not in scopes[scope],'scope file ref')
   f=rel(root,x['path']);pair=(x['sha256'],x['bytes']);scopes[scope].add(x['path']);need(raw.setdefault(x['path'],pair)==pair and f.stat().st_size==pair[1],'scope raw identity')
 need(COMPLETE_SCOPE in docs and PARTIAL_SCOPE in docs,'complete AND partial scope required')
 meta=partition_metadata(root,docs[COMPLETE_SCOPE],docs[PARTIAL_SCOPE]);partition_refs=scopes[COMPLETE_SCOPE]|scopes[PARTIAL_SCOPE]
 bind=dict(historical_inventory_sha256=sha(path),complete_gen17_manifest_sha256=hashes[COMPLETE_SCOPE],partial_gen17_manifest_sha256=hashes[PARTIAL_SCOPE],gen17_partition_metadata_sha256=digest(canon(meta)+b'\n'))
 need(read(policy_path)==policy_document(bind),'exact partial prospective root policy');policy_sha=sha(policy_path)
 required,mandatory,expected=required_inventory(root,partition_refs);broad_roles,broad_pins,broad_strict=broad_floor(root,required);required.update(raw);required.update(broad_roles)
 add_roles,actual_pins,forced,add_strict,add_support,add_prefix,add_mandatory,verified_support=additive_floor(root,broad_roles)
 required.update(add_roles);mandatory.update(add_mandatory)
 for name,h in actual_pins.items():need(expected.get(name) in (None,h),'conflicting actual historical pin');expected[name]=h
 for name,h in broad_pins.items():
  if h is not None:need(expected.get(name)in(None,h),'conflicting broad expected SHA');expected[name]=h
 need(mandatory and mandatory.issubset(raw),'available prior inventory floor missing')
 r=read(review_path);required_sha=digest(canon(sorted(required))+b'\n')
 need(r.get('schema')=='AG07_QUARANTINE_HISTORICAL_INVENTORY_REVIEW_V1' and r.get('agent')=='AG07' and r.get('source_run')==RUN and r.get('historical_inventory_sha256')==sha(path) and r.get('metadata_floor_sha256')==METADATA_FLOOR_SHA and r.get('required_candidate_paths_sha256')==required_sha and r.get('all_actual_available_scope_inventory_reviewed')is True and r.get('unknown_historical_gaps_retained')is True and r.get('full_path_join_completed')is False and r.get('global_historical_clearance')is False and r.get('training_authorized')is False and issha(r.get('independent_reviewer_sha256')),'exact independent frozen inventory review')
 need(all(r.get(k)==h for k,h in bind.items())and r.get('partial_scope_policy_sha256')==policy_sha and r.get('partial_available_only_scope_reviewed')is True and r.get('all_planned_prefixes_pre_source_exclusion_required')is True and r.get('missing_worker_suffixes_unknown')is True and r.get('planned_attempts_terminal_complete')is False,'independent partial scope policy/partition')
 cls=r['classifications'];need(isinstance(cls,dict)and set(cls)==required,'exact classified available path set')
 additive_review(r)
 support={x for x in scopes[COMPLETE_SCOPE]if x.endswith('/REPORT.json')}|PARTIAL_STDERR|add_support;strict=(partition_refs-support)|broad_strict|add_strict
 path_required={x for x in mandatory if x not in support and (x.lower().endswith(('.pgn','.jsonl','.tsv','.gz'))or x.endswith('/jobs.json')or any(x.startswith('day25-expansion/'+d+'/RAW-')for d in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')))}
 need(all(cls[n]['role']=='PREFIX_PROOF_REQUIRED'for n in add_prefix),'B7 exact prefix role retained')
 verified_bytes={}
 for name,c in cls.items():
  check_class(c,c.get('role'),strict,support,path_required,mandatory,raw,scopes,name,expected)
  f=rel(root,name);need(f.stat().st_size==c['bytes']and sha(f)==c['sha256'],'exact classified bytes');verified_bytes[name]=(c['sha256'],c['bytes'])
 role157=read(rel(root,ADD_ROOT+'/OUTER-157-ROLE-EVIDENCE-DRAFT.json'));prior_gaps={k:v['unknown_path_gaps'] for k,v in role157['proofs'].items()if v.get('unknown_path_gaps')};need(len(prior_gaps)==17 and role157['explicit_unknown_path_gaps_count']==17,'exact17 previous link-gap paths')
 broad_role_evidence(root,r,cls,{**broad_roles,**add_roles},broad_strict|add_strict,forced,verified_support,verified_bytes,prior_gaps)
 summary=dict(**bind,partial_scope_policy_sha256=policy_sha,ag04_partial_adapter_private_commit=PARTIAL_COMMIT,partition_metadata=meta,partial_missing_report_and_complete_paths=MISSING_PARTIAL,partial_planned_jobs=7200,partial_extant_worker_files=24,partial_nonpath_stderr_files=4,partial_actual_worker_rows_known=False,partial_actual_missing_worker_seed_count_known=False,partial_worker_raw_paths_replayed=False,planned_attempts_terminal_complete=False,missing_worker_suffixes_unknown=True,planned_attempts_are_not_actual_attempts=True,global_historical_clearance=False)
 return dict(inventory_sha256=sha(path),inventory_review_sha256=sha(review_path),metadata_floor_sha256=METADATA_FLOOR_SHA,broad_metadata_floor_sha256=BROAD_METADATA_SHA,role_delta_sha256=BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=BROAD_PATHS_SHA,original_8869_composition_sha256=ORIGINAL_HASH_LEDGER_SHA,additive_mandatory_ledger_sha256=ADD_LEDGER_SHA,addendum_candidate_paths_sha256=ADD_PATHS_SHA,addendum_file_count=5077,all_original_plus_addenda_count=13946,required_candidate_paths_sha256=required_sha,classified_path_count=len(cls),scope_count=len(scopes),raw_file_count=len(raw),raw_identity_sha256=digest(canon(raw)),gen17_partition=summary,full_path_join_completed=False)

def replay_prefix_jobs(rows,lo,hi,balance):
 need(type(rows)is list and len(rows)==hi-lo,'exact planned jobs')
 seen=set();keys=set();lens=C.Counter();plies=occ=0
 for row in rows:
  need(type(row)is list and len(row)==2,'planned job schema');i,ms=row
  need(type(i)is int and lo<=i<hi and i not in seen and type(ms)is list and len(ms)in (11,12) and all(type(u)is str and UCI.fullmatch(u)for u in ms),'unique exact job prefix');seen.add(i);lens[len(ms)]+=1
  b=chess.Board()
  for ply,u in enumerate(ms,1):
   m=chess.Move.from_uci(u);need(not b.is_game_over(claim_draw=False)and m in b.legal_moves,'illegal or postterminal planned prefix');b.push(m);plies+=1
   if ply>=10:keys.add(v.key(b));occ+=1
 need(seen==set(range(lo,hi))and dict(lens)==balance and all(issha(k)for k in keys),'planned seed and opening balance')
 return keys,dict(planned_jobs=len(rows),planned_opening_plies=plies,suffix_occurrences=occ,length_counts={str(k):n for k,n in sorted(lens.items())})

def planned_prefix_proof(root,inv_path,summary):
 refs=[x for x in read(inv_path)['scope_manifests']if x['scope']==PARTIAL_SCOPE];need(len(refs)==1,'unique partial source manifest');r=refs[0];f=rel(root,r['path'])
 need(sha(f)==r['sha256']==summary['gen17_partition']['partial_gen17_manifest_sha256'],'exact partial manifest proof bytes');m=read(f);raw={x['path']:x for x in m['files']};keys=set();rows=[];jobs=plies=occ=0
 need({q['directory']for q in m['shards']}==set(PARTIAL_DIRS),'exact three partial dirs')
 for d,(lo,hi)in sorted(PARTIAL_DIRS.items()):
  j=raw[d+'/jobs.json'];f=rel(root,j['path']);need(f.stat().st_size==j['bytes'] and sha(f)==j['sha256'],'exact planned job bytes');k,stats=replay_prefix_jobs(read(f),lo,hi,{11:1200,12:1200});keys.update(k);jobs+=stats['planned_jobs'];plies+=stats['planned_opening_plies'];occ+=stats['suffix_occurrences']
  rows.append(dict(directory=d,jobs_path=j['path'],jobs_sha256=j['sha256'],jobs_bytes=j['bytes'],seed_start=lo,seed_end_exclusive=hi,unique_suffix_keys=len(k),**stats))
 need((jobs,plies,occ)==(7200,82800,18000),'exact aggregate planned partial openings')
 proof=dict(schema='AG05_QUARANTINE_PARTIAL_PLANNED_PREFIX_PROOF_V1',source_run=RUN,partial_gen17_manifest_sha256=r['sha256'],shards=rows,planned_job_openings_replayed=jobs,planned_opening_plies_replayed=plies,planned_suffix_occurrences=occ,unique_suffix_keys=len(keys),suffix_keys_sha256=digest(canon(sorted(keys))+b'\n'),suffix_min_ply=10,all_planned_job_prefixes_including_missing_worker_cases=True,planned_attempts_are_not_actual_attempts=True,actual_missing_worker_ids_unknown_before_join=True,partial_worker_raw_paths_replayed=False,missing_worker_suffixes_unknown=True,global_historical_clearance=False)
 return keys,proof

def replay_keys(moves,keys,b=None,allplies=False):
 b=b if b is not None else chess.Board();n=0
 if allplies:keys.add(v.key(b))
 for n,u in enumerate(moves,1):
  move=chess.Move.from_uci(u)if isinstance(u,str)else u;need(move in b.legal_moves,'illegal prior path');b.push(move)
  if allplies or n>=10:keys.add(v.key(b))
 return n,b

def prior_known(root,paths):
 # Exact independent R2 proof recomputation (no AG05 producer execution).
 review=paths['r2_review'];base=root/'day25-expansion/agent05-source-driver/rare_fresh_source_v2_r2_verifyfix.py';script=Path(__file__).resolve().parents[1]/'refreeze_independent.py'
 need(sha(script)==REFREEZE_SHA and sha(base)==v.BASE and read(paths['r2_receipt'])['exclusion_proof_sha256']==v.PROOF,'independent R2 pins')
 with tempfile.TemporaryDirectory(prefix='ag07-q-')as d:
  old=sys.argv;tmp=Path(d)/'proof.json';sys.argv=[str(script),str(root),str(base),str(review),str(tmp)]
  try:g=runpy.run_path(str(script),run_name='__main__')
  finally:sys.argv=old
  rp=read(tmp);need(rp['proof']==read(paths['r2_proof'])['proof'] and rp['exclusion_proof_sha256']==v.PROOF,'independent exact prior R2 proof')
 prior,test,un,wu=g['prior'],g['test'],g['un'],g['wu']
 refs={};keys=set();counts={};receipts={}
 def stamp(f):
  name=str(f.relative_to(root));need(rel(root,name)==f,'prior path');refs[name]=sha(f);return refs[name]
 for stream,seed,n,want in [('normal',2600450000,18000,NORMAL_SHA),('special',2600550000,6000,SPECIAL_SHA)]:
  receipt=paths[stream+'_receipt'];need(sha(receipt)==want,'exact previous source receipt');r=read(receipt);receipts[stream]=want
  d=root/'day25-expansion'/('agent05-v3-'+stream);need(r['independent_replay']is True and r['source_run']=='AG05-FRESH-V3-'+stream.upper()+'-20261225T2050Z'and r['status']==('SOURCE_GATE_REVIEW_PENDING'if stream=='normal'else 'SOURCE_GATE_BLOCK') and r.get('labels_authorized')is False and r.get('training_authorized')is False,'prior scope')
  names={'CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json'}|{f'RAW-{b:06d}.json'for b in range(0,n,BATCH)}
  need({f.name for f in d.iterdir()}==names|{'PRESELECTION-SUPPLY.json'}and sha(d/'PRESELECTION-SUPPLY.json')==r['supply_sha256'] and {x:stamp(d/x)for x in names}==r['source_artifact_hashes'],'prior signed complete artifact set')
  c=read(d/'CONTRACT.json');rr=read(d/'SOURCE-REPORT.json');need(c['source_only']is True and c['seed']==seed and c['attempts']==n and c['stream']==stream and not(c['training_authorized']or c['labels_authorized']) and rr['status']==r['status'] and rr['counts']==r['counts'] and rr['supply_sha256']==r['supply_sha256'] and rr.get('failed_quotas')==r.get('failed_quotas'),'prior contract/report')
  hold=list(readj(d/'HOLDOUT.jsonl'));jobs=list(readj(d/'JOBS.jsonl'));need(len(hold)==384 and len(jobs)==n and [x['index']for x in jobs]==list(range(seed,seed+n)),'prior known opening sets')
  for row in hold+jobs:
   board,kk=v.legal_path(row['moves_uci']);need(len(row['moves_uci'])==12 and kk==row['suffix_keys'] and row['opening_key']==kk[-1],'prior opening legal suffix');keys.update(kk)
  for row in readj(d/'FROZEN-SOURCE-ROWS.jsonl'):keys.add(row['canonical_sha256'])
  ids=[];plies=0
  for b in range(0,n,BATCH):
   raw=read(d/f'RAW-{b:06d}.json');buf=raw['stdout_utf8'].encode();need(digest(buf)==raw['raw_stdout_sha256'],'prior raw SHA')
   rrs=list(map(decode,buf.splitlines()));sub=jobs[b:b+BATCH];need([z['index']for z in rrs]==[z['index']for z in sub],'prior raw batch exact ids')
   for row,j in zip(rrs,sub):
    need(row['index']==j['index'] and row['moves'][:12]==j['moves_uci'],'prior raw job index');ids.append(row['index']);k,_=replay_keys(row['moves'],keys);plies+=k
  need(ids==list(range(seed,seed+n)) and plies==r['independent_legal_plies'],'prior exact raw history totals');counts[stream]=dict(games=n,plies=plies,status=r['status'])
 need(not(root/'day25-expansion/agent05-rare-fresh-source-v2').exists(),'dormant source V2 appeared')
 for x in ('agent05-v3-diff-devref-source','agent05-v3-normal-scale24','agent05-v3-normal-scale30'):
  need(not(root/'day25-expansion'/x).exists(),'new source scope requires refreeze '+x)
 tech=root/SOURCE/'TECHNICAL-PATH-EXCLUSION.json';need(stamp(tech)==v.TECH and read(tech)['source_training_test_eligible']is False,'technical paths pin');keys.update(k for row in read(tech)['paths']for k in row['path_keys'])
 pg=ts=plies=0
 for folder in ('day25-expansion','compute-coordinator-20261225','gen17-night','bt-feature-audit'):
  for f in sorted((root/folder).rglob('*.pgn')):
   stamp(f)
   with f.open()as fd:
    while (game:=chess.pgn.read_game(fd))is not None:
     need(not game.errors,'prior PGN invalid');b=game.board();n,_=replay_keys(game.mainline_moves(),keys,b,b.fen()!=chess.STARTING_FEN);pg+=1;plies+=n
  for f in sorted((root/folder).rglob('*games.tsv')):
   stamp(f);mp=f.with_name(f.name.replace('games.tsv','moves.tsv'));stamp(mp);groups=C.defaultdict(list)
   with mp.open()as fd:
    for row in csv.DictReader(fd,delimiter='\t'):groups[int(row['pair']),int(row['candidate_color'])].append(row)
   with f.open()as fd:
    for game in csv.DictReader(fd,delimiter='\t'):
     _,b=replay_keys(game['opening'].split(),keys);need(b.fen(en_passant='fen')==game['opening_fen'],'prior TSV opening FEN');keys.add(v.key(b))
     color={'white':0,'black':1}[game['candidate_color']];rr=groups.pop((int(game['pair']),color),[]);need(len(rr)==int(game['plies']),'prior TSV full path incomplete');ts+=1
     for i,z in enumerate(rr):
      move=chess.Move.from_uci(z['move']);need(int(z['ply'])==i and b.fen(en_passant='fen')==z['fen']and move in b.legal_moves,'prior TSV state/legal move');b.push(move);keys.add(v.key(b));plies+=1
   need(not groups,'orphan TSV paths')
  for f in sorted((root/folder).rglob('openings.tsv')):
   stamp(f)
   with f.open()as fd:
    for line in fd:
     z=line.rstrip('\n').split('\t');need(len(z)in(2,3),'opening TSV');fen,ms=z[-2:];_,b=replay_keys(ms.split(),keys);need(b.fen(en_passant='fen')==fen,'opening TSV FEN');keys.add(v.key(b))
 for f in sorted((root/'day25-expansion').rglob('*openings*.jsonl')):
  stamp(f)
  for row in readj(f):replay_keys(row['moves_uci'],keys);keys.update(row.get('suffix_keys',[]))
 need(all(issha(k)for k in keys),'prior key format')
 proof=dict(schema='AG05_V3_SCALE_EXCLUSION_V1',r2_proof_sha256=v.PROOF,r2_receipt_sha256=sha(paths['r2_receipt']),prior_source_receipts=receipts,prior_source_counts=counts,local_refs=refs,additional_keys=len(keys),additional_keys_sha256=digest(canon(sorted(keys))),prior_pgn_games=pg,prior_tsv_games=ts,prior_test_plies=plies,historical_unknowns=rp['proof']['missing'],global_historical_clearance=False)
 def known(k):return k in keys or k in test or k in prior or v.belongs(wu,k)or v.belongs(un,k)
 return proof,known
def exact_open(seed,family,known,seen):
 rng=random.Random(seed)
 for _ in range(500):
  b=chess.Board();moves=[];keys=[]
  for san in family.split():
   m=b.parse_san(san);b.push(m);moves.append(m.uci())
  while len(moves)<12:
   pool=sorted(b.legal_moves,key=lambda m:m.uci())
   if not pool:break
   quiet=[m for m in pool if not b.gives_check(m)and not b.is_capture(m)and b.piece_type_at(m.from_square)in(chess.PAWN,chess.KNIGHT,chess.BISHOP)]
   m=rng.choice(quiet or pool);b.push(m);moves.append(m.uci())
   if len(moves)>=10:keys.append(v.key(b))
  if len(moves)!=12 or b.is_check()or b.is_game_over():continue
  if len(set(keys))!=len(keys)or any(known(k)or k in seen for k in keys):continue
  seen.update(keys);return dict(index=seed,moves_uci=moves,opening_key=keys[-1],suffix_keys=keys)
 raise ValueError('independent opening exhaustion')
def book(root):
 f=root/'day25-expansion/fresh-pilot/produce.py';need(sha(f)==PRODUCE_SHA,'opening family source pin')
 for n in ast.parse(f.read_text()).body:
  if isinstance(n,ast.Assign)and any(isinstance(vv,ast.Name)and vv.id=='book'for vv in n.targets):
   b=ast.literal_eval(n.value);need(isinstance(b,list)and b and all(isinstance(s,str)for s in b),'opening book literal');return b
 raise ValueError('opening book missing')
def native_kind(board):
 # Independently reproduce the documented native terminal precedence, not claims.
 if board.is_checkmate():return 'checkmate'
 if board.is_stalemate():return 'stalemate'
 if board.is_insufficient_material():return 'insufficient'
 if board.halfmove_clock>=150:return '75'
 if board.halfmove_clock>=100:return '50'
 if board.is_repetition(3):return 'threefold'
 return None
def replay_raw(raw,job,known):
 need(set(raw)=={'engine','index','moves','over','samples','stats'}and type(raw['index'])is int and raw['index']==job['index']and isinstance(raw['engine'],str)and bool(raw['engine'])and isinstance(raw['over'],str),'raw exact identity')
 ms=raw['moves'];s=raw['stats'];need(isinstance(ms,list)and len(job['moves_uci'])==12 and 12<=len(ms)<=300 and ms[:12]==job['moves_uci']and all(isinstance(x,str)and UCI.fullmatch(x)for x in ms) and raw['samples']==[],'raw full prefix/paths')
 expected={'nodes_scout','scout_cp','scout_depth','scout_accepted','nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real'}
 need(set(s)==expected and all(type(s[k])is int for k in ('nodes_scout','scout_cp','scout_depth','nodes_sampled','nodes_fast','searches_sampled','searches_fast')) and 0<=s['scout_depth']<=128 and -32000<=s['scout_cp']<=32000 and 0<=s['nodes_scout']<=20000 and 0<=s['searches_fast']<=288 and 0<=s['nodes_fast']<=2500*s['searches_fast'] and s['nodes_sampled']==s['searches_sampled']==0 and s['nodes_are_real']is True and type(s['scout_accepted'])is bool,'raw node/scout telemetry')
 need(all(type(s[k])in(int,float)and math.isfinite(s[k])and s[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds'))and s['seconds_sampled']==0,'raw finite seconds')
 board=chess.Board();hit=False;opening=False
 for i,u in enumerate(ms,1):
  move=chess.Move.from_uci(u);need(move in board.legal_moves and not board.is_game_over(claim_draw=False)and(i<=12 or native_kind(board)is None),'illegal/continued past terminal raw history');board.push(move)
  if i==12:opening=not board.is_check()and bool(list(board.legal_moves))and not board.is_game_over(claim_draw=False)
  if i>=10 and known(v.key(board)):hit=True
 need(opening,'legal noncheck nonterminal fixed opening')
 visible=s['nodes_scout']==20000 and s['scout_depth']>=2 and abs(s['scout_cp'])<=100
 if raw['over']=='opening_rejected':
  need(len(ms)==12 and s['scout_accepted']is False and s['nodes_fast']==s['searches_fast']==s['seconds_fast']==0 and not visible,'rejected opening telemetry');return 'opening_rejected',len(ms)
 need(s['scout_accepted']is True and visible and s['searches_fast']==len(ms)-12,'accepted scout/depth/played moves contract')
 reason=native_kind(board)
 if reason is None:need(len(ms)==300 and raw['over']=='ply-limit','only true 300-ply cap censored');return 'censored',len(ms)
 need(raw['over']==reason,'concrete native terminal kind')
 return ('known_path_overlap'if hit else 'complete_quarantined'),len(ms)

def raw_batch(blob,offset,jobs,cmd,leases):
 a=exact_raw(blob);r=a['stdout_utf8'].encode();err=a['stderr_utf8'].encode();inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs).encode()
 expect=dict(batch=offset,cmd=cmd,input_sha256=digest(inp),raw_stdout_sha256=digest(r),stderr_sha256=digest(err),stdout_utf8=r.decode(),stderr_utf8=err.decode(),source_binary_sha256=v.BINARY,exit=0,lease_sha256=a.get('lease_sha256'))
 need(a==expect and len(r)<=2**20 and len(err)<=65536 and a['lease_sha256']in leases and (not r or r.endswith(b'\n')),'exact raw batch receipt/input/binary/lease')
 rows=list(map(decode,r.splitlines()));need([z['index']for z in rows]==[x['index']for x in jobs],'exact raw batch order/count');return rows

def actual(root,producer,terminal,receipt,lease,bindingmap):
 need(bool(lease)and not receipt.exists()and not receipt.is_symlink(),'new receipt and actual exclusive verification lease')
 common=Path(v.__file__).resolve();need(common==Path(__file__).resolve().parents[1]/'verify_special.py' and sha(common)==SPECIAL_VERIFIER_SHA,'independent common verifier source pin')
 out=root/OUT;before=file_refs(root,out);by={Path(x['path']).name:x for x in before};prod=read(producer);report=read(out/'RAW-REPORT.json');contract=read(out/'CONTRACT.json')
 need(prod==dict(report,files=before,producer_reconstruction=False,independent_replay=False),'actual producer terminal exact report/files')
 expected=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,producer_terminal_receipt_sha256=sha(producer),raw_report_sha256=by['RAW-REPORT.json']['sha256'],producer_exit=0,no_active_source_process=True,exclusive_verify_lease=lease);need(read(terminal)==expected,'actual terminal verification lease')
 need(contract['schema']=='AG05_DIFF_QUARANTINE_RAW_CONTRACT_V1'and contract['run']==RUN and contract['scope']=='RAW_QUARANTINE_ONLY' and contract['seed_start']==SEED and contract['seed_end_exclusive']==SEED+ATTEMPTS and contract['attempts']==ATTEMPTS and contract['unindexed_historic_membership_not_prechecked']is True and contract['no_selection']is True and contract['no_labels']is True and not any(contract[k]for k in ('source_gate_approved','global_historical_clearance','training_authorized')),'distinct raw-only source contract')
 need(contract['jobs_sha256']==by['JOBS.jsonl']['sha256'] and contract['prior_known_manifest_sha256']==by['PRIOR-KNOWN-MANIFEST.json']['sha256'],'raw scope artifact identity')
 paths=binding_paths(root,contract,read(bindingmap));plan,code=check_reviews(root,paths);need((out/'PRIOR-KNOWN-MANIFEST.json').read_bytes()==canon(plan)+b'\n','known plan frozen bytes')
 inventory=known_inventory(root,paths['historical_inventory'],paths['historical_inventory_review'],paths['partial_scope_policy']);need(inventory==plan['inventory'],'exact prior byte inventory')
 proof,old_known=prior_known(root,paths);need(proof==plan['known_prior_proof'],'exact independently recomputed known-only path manifest')
 partial_keys,partial_proof=planned_prefix_proof(root,paths['historical_inventory'],inventory);need(partial_proof==plan['partial_planned_prefix_proof'],'exact independent planned partial prefix proof')
 known=lambda k:old_known(k)or k in partial_keys
 leases={}
 for name,x in by.items():
  if LEASE_RE.fullmatch(name):
   raw=(out/name).read_bytes();doc=decode(raw);h=digest(raw);need(name=='LEASE-'+h+'.json' and raw==canon(doc)+b'\n','generation lease bytes');check_gen_lease(doc,contract['bindings']);leases[h]=doc
 jobs=list(readj(out/'JOBS.jsonl'));need(len(jobs)==ATTEMPTS,'fixed jobs count');families=book(root);seen=set()
 for i,j in enumerate(jobs):need(j==exact_open(SEED+i,families[i%len(families)],known,seen),'independent seeded opening chronology/path exclusion mismatch')
 binary=root/'gen17-night/selfplay_equalgame_scout_realized_noteacher';net=root/'gen17-recovery/gen13-c0.bnn'
 cmd=[str(binary),'--eval-file',str(net),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
 cnt=C.Counter();nodes=plies=0
 for b in range(0,ATTEMPTS,BATCH):
  sub=jobs[b:b+BATCH];rows=raw_batch((out/f'RAW-{b:06d}.json.gz').read_bytes(),b,sub,cmd,leases)
  for raw,j in zip(rows,sub):
   status,p=replay_raw(raw,j,known);cnt[status]+=1;plies+=p;nodes+=raw['stats']['nodes_fast']+raw['stats']['nodes_scout'];need(0<=nodes<=ATTEMPTS*770000,'actual raw node cap')
  if b%640==0:print('independent quarantine raw',b+len(sub),plies,nodes,flush=True)
 need(sum(cnt.values())==ATTEMPTS,'all raw attempts accounted')
 expected_report=dict(schema='AG05_DIFF_QUARANTINE_RAW_REPORT_V1',run=RUN,status='QUARANTINE_RAW_REVIEW_PENDING',attempts=ATTEMPTS,actual_nodes=nodes,actual_legal_plies=plies,game_counts=dict(cnt),contract_sha256=sha(out/'CONTRACT.json'),jobs_sha256=sha(out/'JOBS.jsonl'),prior_known_manifest_sha256=sha(out/'PRIOR-KNOWN-MANIFEST.json'),raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False)
 need(report==expected_report and file_refs(root,out)==before and sha(producer)==expected['producer_terminal_receipt_sha256'] and read(terminal)==expected and all(sha(f)==contract['bindings'][k+'_sha256']for k,f in paths.items()),'terminal source/report/bindings changed')
 result=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_V1',agent='AG07',source_run=RUN,status=report['status'],raw_contract_sha256=report['contract_sha256'],raw_report_sha256=sha(out/'RAW-REPORT.json'),jobs_sha256=report['jobs_sha256'],prior_known_manifest_sha256=report['prior_known_manifest_sha256'],producer_terminal_receipt_sha256=sha(producer),coordinator_terminal_receipt_sha256=sha(terminal),files=before,attempts=ATTEMPTS,seed_start=SEED,seed_end_exclusive=SEED+ATTEMPTS,actual_nodes=nodes,actual_legal_plies=plies,game_counts=dict(cnt),independent_replay=True,full_legal_history_replay=True,known_prior_path_gate_replay=True,raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False,verifier_sha256=sha(Path(__file__)),exclusive_verification_lease=lease)
 with receipt.open('xb')as fd:fd.write(canon(result)+b'\n');fd.flush();os.fsync(fd.fileno())
 print('AG07 independently verified RAW quarantine terminal, join not performed',ATTEMPTS,plies,nodes,sha(receipt),flush=True)
def main():
 ap=argparse.ArgumentParser()
 for k in ('root','producer-terminal','terminal-receipt','receipt','binding-files'):ap.add_argument('--'+k,type=Path,required=True)
 ap.add_argument('--lease',required=True);a=ap.parse_args()
 def stop(*_):raise KeyboardInterrupt('independent source verification wall deadline')
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(5400)
 try:actual(a.root.resolve(strict=True),a.producer_terminal,a.terminal_receipt,a.receipt,a.lease,a.binding_files)
 finally:signal.alarm(0)
if __name__=='__main__':main()
