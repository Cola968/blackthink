"""Fail-closed local reference pipeline shared helpers. No task/lease auto-generation.

Document constructors are pure schema definitions for external root/AG07 reviewers;
no command writes a review or lease. A local metadata assertion is not a signature:
actual exclusive scheduling and substantive independent verification are root duties.
"""
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
from pathlib import Path
import contract_logic as c

PACKAGE='day25-expansion/agent05-differential-fallback'
SOURCE_OUT='day25-expansion/agent05-v3-diff-devref-source'
LABEL_OUT='day25-expansion/agent05-v3-diff-devref-labels'
CONTRACT_SHA='124c46200cc1edd1a9f35e62c42f0fa53cde5dc0cf8a00dda8b537f008e3a2d6'
CODE_FILES=('contract_logic.py','pipeline_common.py','fresh_reference_source.py','fresh_reference_labels.py')
PIN_EXTRA={
 'gen17-night/selfplay_equalgame_scout_realized_noteacher':'d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920',
 'gen17-night/deep_teacher_history':'4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c',
 'gen17-night/deep_teacher_history.cpp':'13a05a8a66de699523c39cc671a3bfe3d2a92819ea3cf65ef5c31fcf9105410e',
 'gen17-recovery/gen13-c0.bnn':'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',
 'day25-expansion/agent05-v3/AG07-FULL40K-RECEIPT.json':'3c6ed3616c6b9684c364730e2d7c4d8c3e65b6bd190a422287572a600d28fe67',
 'day25-expansion/agent05-v3/AG07-DEVREF200K-RECEIPT.json':'bf37b3964d21a71301b17c9da234246977bc6ae6b23f95db8493cca1555176b1',
 'day25-expansion/agent05-v3/AG07-TEACHER40-RECEIPT.json':'8dc99fd26e44ca863915d07a57b431e9b2678649434c1de7538808c2302c2cf0',
 'day25-expansion/agent05-v3/AG07-20K-LABEL-RECEIPT.json':'7aaa81f8147db7e8ef438267db53a6dce31e23a2aa3a47f2f690dbbb17c63001',
 'day25-expansion/agent01-nnue/e081-night-h512/ACTUAL-MATCHED-H512-ADMISSION.json':'c42ebc4eac2e7db769005dfc537849d0a53d3e7f60df9143a1822c502bebd412',
 'day25-expansion/agent05-v3/ACTUAL-ADMISSION.json':'9a26c43c3ed3ff3724688906aef70ad698cab34bfae78c4e93789065e77cb0b0',
}
IDENTITY_FIELDS={'id','ordinal','game_id','game_index','game_moves_sha256','canonical_sha256','history_sha256','true_fen','history_moves'}
MAX_LEASE_SECONDS={'prior_plan':5400,'source_generate':5400,'source_reconstruct':5400,'label_generate':10800,'label_reconstruct':5400}
REVIEW_STAGES={'pipeline_static','source_plan','label_source'}

def need(ok,why):
 if not ok: raise ValueError(why)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def jl(x):return b''.join(canon(v)+b'\n'for v in x)
def digest(x):return hashlib.sha256(x).hexdigest()
def hexdigest(x):return isinstance(x,str)and re.fullmatch('[0-9a-f]{64}',x)is not None
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe_rel(root,path,exists=True):
 root=root.resolve(strict=True);p=Path(path);p=p if p.is_absolute()else root/p
 try:rel=p.relative_to(root)
 except ValueError:raise ValueError('path outside root')from None
 need('..'not in rel.parts and bool(rel.parts),'unsafe relative path')
 q=root
 for part in rel.parts:
  q=q/part;need(not q.is_symlink(),'symlink forbidden: '+str(q))
 if exists:need(q.exists(),'missing '+str(q))
 return q

def json_file(root,path):
 p=safe_rel(root,path);need(p.is_file(),'regular metadata file required');return json.loads(p.read_bytes())
def readj(path):
 need(path.is_file()and not path.is_symlink(),'regular JSONL required')
 with path.open('rb')as f:
  for line in f:yield json.loads(line)
def encode_raw(r):return gzip.compress(canon(r)+b'\n',compresslevel=1,mtime=0)
def decode_raw(b):
 with gzip.GzipFile(fileobj=io.BytesIO(b),mode='rb')as f:raw=f.read(4*2**20+1)
 need(len(raw)<=4*2**20,'oversized gzip envelope');r=json.loads(raw);need(raw==canon(r)+b'\n'and encode_raw(r)==b,'gzip exact lossless canonical byte verification');return r

def load_pins(root):
 cp=safe_rel(root,PACKAGE+'/CONTRACT.json');need(sha(cp)==CONTRACT_SHA,'static contract changed')
 q=json.loads(cp.read_text());need(q['schema']=='AG05_V3_DIFF_FRESH_DEVREF_FALLBACK_CONTRACT_V1' and q['run']==c.RUN and q['attempts']==c.ATTEMPTS and q['frozen_requested']==768 and q['minimum_common_exact']==512 and not any(q[k]for k in ('source_generation_authorized','labels_authorized','training_authorized','historical_clearance')),'frozen contract scope')
 pins={**q['pin_metadata'],**PIN_EXTRA,PACKAGE+'/CONTRACT.json':CONTRACT_SHA}
 for rel,expected in pins.items():need(hexdigest(expected)and sha(safe_rel(root,rel))==expected,'static pin mismatch: '+rel)
 for file in CODE_FILES:
  rel=PACKAGE+'/'+file;p=safe_rel(root,rel);pins[rel]=sha(p)
 return dict(sorted(pins.items()))

def review_document(stage,pins,binding):
 need(stage in REVIEW_STAGES and isinstance(pins,dict)and all(hexdigest(v)for v in pins.values()) and isinstance(binding,dict)and all(hexdigest(v)for v in binding.values()),'review stage/pins/bindings')
 return dict(schema='AG05_AG07_DIFF_FRESH_REFERENCE_REVIEW_V1',run=c.RUN,stage=stage,reviewed_by='AG07',substantive_independent_review_pass=True,pins=pins,bindings=binding,source_scope='DEV_REFERENCE_ONLY',training_authorized=False,global_historical_clearance=False,production_approved=False,champion_approved=False)
def validate_review(doc,stage,pins,binding):
 need(doc==review_document(stage,pins,binding),'exact independent AG07 review required');return doc

def now_utc():return dt.datetime.now(dt.timezone.utc)
def parse_utc(s):
 need(isinstance(s,str),'UTC timestamp');x=dt.datetime.fromisoformat(s);need(x.tzinfo is not None and x.utcoffset()==dt.timedelta(0),'explicit UTC timezone');return x

def lease_document(stage,binding,lease_id,issued,expires):
 need(stage in MAX_LEASE_SECONDS and isinstance(binding,dict)and all(hexdigest(v)for v in binding.values()) and isinstance(lease_id,str) and re.fullmatch('DOT-[A-Za-z0-9_-]{1,120}',lease_id)and issued.tzinfo is not None and expires.tzinfo is not None and issued.utcoffset()==expires.utcoffset()==dt.timedelta(0) and 0<(expires-issued).total_seconds()<=MAX_LEASE_SECONDS[stage],'root lease stage, ID or duration')
 return dict(schema='AG05_DIFF_FRESH_ROOT_LEASE_V1',run=c.RUN,stage=stage,lease_id=lease_id,issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=binding,pc_off=True,budget_eur=0,labels_authorized=stage=='label_generate',training_authorized=False,global_historical_clearance=False,publication_authorized=False)
def validate_lease(doc,stage,binding,at=None,historical=False):
 need(isinstance(doc,dict),'lease JSON object');issued=parse_utc(doc.get('issued_utc'));expiry=parse_utc(doc.get('expires_utc'))
 need(doc==lease_document(stage,binding,doc.get('lease_id'),issued,expiry),'exact root exclusive lease required')
 if not historical:need(issued<=(at or now_utc())<expiry,'root lease not current')
 return doc

def claude_root_review(doc):
 # Root decision, not an instruction from an external entity: actual comment ref must be reviewed by root before issuing lease.
 expected=dict(schema='AG05_DIFF_CLAUDE_ROOT_CONCEPTUAL_REVIEW_V1',run=c.RUN,repository='Cola968/blackthink',issue=57,claude_comment_id=doc.get('claude_comment_id'),reviewed_by='Ram Dotman',conceptual_review_supports_hypothesis=True,root_decision='PROCEED_REFERENCE_ONLY',training_authorized=False)
 need(type(doc.get('claude_comment_id'))is int and doc['claude_comment_id']>0 and doc==expected,'root accepted conceptual review required')
 return doc

def storage_snapshot(path):
 s=os.statvfs(path);return c.storage(s.f_blocks*s.f_frsize,s.f_bavail*s.f_frsize)
def memory_safe():
 with open('/proc/meminfo')as f:
  for line in f:
   if line.startswith('MemAvailable:'):return int(line.split()[1])*1024>=2*2**30
 return False

def used_bytes(out):return sum(f.stat().st_size for f in out.iterdir()if f.is_file()and not f.is_symlink())
def source_space(path,used=0,add=0,initial=False):
 snap=storage_snapshot(path);cap=c.SOURCE_CAP;floor=snap['floor'];base=floor+snap['reserve']+snap['margin'];full=snap['source_full_reserve']
 need(0<=used<=cap and 0<=add and used+add<=cap,'source cap')
 required=base+max(cap-used,full if initial else 0)
 # Preserve enough free after remaining immutable source/label outputs for AG01; old bytes are not reclaimed.
 future=c.POST_ARTIFACT_TRAIN_FLOOR+(cap-used)+c.REFERENCE_LABEL_CAP+c.ARTIFACT_CUSHION
 return snap['free']>=max(required,future)
def label_space(path,used=0,add=0):
 snap=storage_snapshot(path);need(0<=used<=c.REFERENCE_LABEL_CAP and 0<=add and used+add<=c.REFERENCE_LABEL_CAP,'reference label hard cap')
 unchanged=snap['floor']+snap['reserve']+snap['margin']+c.LABEL_PREFLIGHT_CAP
 future=c.POST_ARTIFACT_TRAIN_FLOOR+(c.REFERENCE_LABEL_CAP-used)+c.ARTIFACT_CUSHION
 return snap['free']>=max(unchanged,future)

def out_dir(root,rel,mode):
 out=safe_rel(root,rel,exists=False)
 if mode=='execute' and not out.exists():out.mkdir(mode=0o700)
 need(out.is_dir()and not out.is_symlink()and all(f.is_file()and not f.is_symlink()and not f.name.startswith('.pending-')for f in out.iterdir()),'isolated/no partial path')
 return out

def immutable(out,name,buf,mode,space):
 need(Path(name).name==name and not name.startswith('.pending-'),'unsafe output name')
 f=out/name;need(not f.is_symlink(),'symlink artifact')
 if f.exists():need(f.is_file()and f.read_bytes()==buf,'immutable artifact mismatch '+name);return
 need(mode=='execute' and space(out,used_bytes(out),len(buf)),'write gate/verify-only')
 tmp=out/('.pending-'+name)
 with tmp.open('xb')as fd:fd.write(buf);fd.flush();os.fsync(fd.fileno())
 need(tmp.read_bytes()==buf,'write readback mismatch');os.link(tmp,f);tmp.unlink()
 fd=os.open(out,os.O_RDONLY)
 try:os.fsync(fd)
 finally:os.close(fd)

def record_lease(out,doc,mode,space):
 raw=canon(doc)+b'\n';key=digest(raw);name='LEASE-'+key+'.json';immutable(out,name,raw,mode,space);return key

def historical_leases(out,stage,binding):
 leases={}
 for f in sorted(out.glob('LEASE-*.json')):
  raw=f.read_bytes();doc=json.loads(raw);key=digest(raw)
  need(raw==canon(doc)+b'\n'and f.name=='LEASE-'+key+'.json','lease artifact mismatch')
  validate_lease(doc,stage,binding,historical=True);leases[key]=doc
 need(len(leases)<=8,'too many lease resumption records');return leases

def receipt_keys(out,expected):
 names={f.name for f in out.iterdir()};lease_names={f.name for f in out.glob('LEASE-*.json')}
 need(names==set(expected)|lease_names and lease_names and len(lease_names)<=8,'exact complete artifact set')
 return {name:sha(out/name)for name in sorted(names)}

def mandatory_raw_inventory(root):
 """Metadata-only floor of known uncovered historical raw candidate scopes.
 Independent reviewer must add any other actual available source histories found;
 this inventory floor cannot prove completeness by itself. Existing R2/V3 proofs
 remain required separately. No raw file opened here.
 """
 names=set()
 for d in sorted((root/'gen17-night').glob('shard-*')):
  need(d.is_dir()and not d.is_symlink(),'historical shard path')
  mandatory=[d/'REPORT.json',d/'jobs.json',d/'games-complete.jsonl']+sorted(d.glob('worker*.jsonl'))
  need(len(mandatory)>3 and all(f.is_file()and not f.is_symlink()for f in mandatory),'incomplete known historical shard: '+str(d))
  names.update(str(f.relative_to(root))for f in mandatory)
 for folder in ('gen17-night','day25-expansion'):
  for pattern in ('*worker*.jsonl','games-complete.jsonl','COMPLETE-GAMES.jsonl'):
   for f in (root/folder).rglob(pattern):
    need(f.is_file()and not f.is_symlink(),'raw candidate history path');names.add(str(f.relative_to(root)))
 need(names,'known historical raw inventory absent')
 return names

def validate_coverage_scope(doc,mandatory,canonical_sha):
 """Schema and omission hard gate; never a provenance-producing function.
 An AG07 independent legal replay/membership producer must prove all covered
 raw histories, including additional scopes beyond this metadata inventory floor.
 """
 need(doc.get('schema')=='AG07_DIFF_AVAILABLE_RAW_FULLPATH_MEMBERSHIP_V1'and doc.get('agent')=='AG07'and doc.get('source_run')==c.RUN,'independent prior coverage schema')
 for k in ('available_scope_complete','independent_replay','all_legal_prior_raw_paths_covered','includes_complete_rejected_censored','includes_frozen_jobs'):need(doc.get(k)is True,'full available raw prior coverage missing: '+k)
 for k in ('global_historical_clearance','training_authorized','production_approved','champion_approved'):need(doc.get(k)is False,'prior coverage scope: '+k)
 need(doc.get('canonical_sha256')==canonical_sha and doc.get('digest_u64')=='first 8 SHA256 bytes little-endian','prior membership digest convention')
 need(hexdigest(doc.get('independent_verifier_sha256'))and isinstance(doc.get('exclusive_verification_lease'),str)and doc['exclusive_verification_lease'].startswith('DOT-') and type(doc.get('replayed_games'))is int and doc['replayed_games']>0 and type(doc.get('replayed_plies'))is int and doc['replayed_plies']>0,'prior coverage independent replay evidence')
 raw=doc.get('raw_file_hashes');need(isinstance(raw,dict)and bool(raw)and mandatory.issubset(raw)and all(isinstance(k,str)and not Path(k).is_absolute()and '..'not in Path(k).parts and hexdigest(v)for k,v in raw.items()),'available historical raw file omitted from independent coverage')
 arrays=doc.get('membership_arrays');need(isinstance(arrays,list)and 1<=len(arrays)<=16,'independent sorted full path membership arrays missing')
 for r in arrays:
  need(set(r)=={'path','sha256','rows'}and isinstance(r['path'],str)and not Path(r['path']).is_absolute()and '..'not in Path(r['path']).parts and hexdigest(r['sha256'])and type(r['rows'])is int and r['rows']>0,'full path membership artifact schema')
 need(len({r['path']for r in arrays})==len(arrays),'duplicate membership artifact');return doc

def load_coverage_membership(root,path,canonical_sha):
 """Read-only actual gate, intentionally unusable without independent complete artifacts.
 No generation, no copy or allocation of giant union; sorted little-endian u64 arrays
 memory-mapped. A u64 collision can exclude extra positions, never remove an old
 membership. Proof of no missing keys belongs to AG07 legal full-path replay.
 """
 import numpy as np
 doc=validate_coverage_scope(json_file(root,path),mandatory_raw_inventory(root),canonical_sha)
 for rel,expected in sorted(doc['raw_file_hashes'].items()):
  f=safe_rel(root,rel);need(f.is_file()and sha(f)==expected,'changed prior covered raw file '+rel)
 arrays=[]
 for r in doc['membership_arrays']:
  f=safe_rel(root,r['path']);need(f.is_file()and f.stat().st_size==8*r['rows']and sha(f)==r['sha256'],'full prior path membership bytes')
  a=np.memmap(f,dtype='<u8',mode='r');previous=None
  for start in range(0,len(a),65536):
   chunk=a[start:start+65536];need((previous is None or int(chunk[0])>previous)and bool(np.all(chunk[1:]>chunk[:-1])),'membership not strictly sorted distinct');previous=int(chunk[-1])
  arrays.append(a)
 def hit(k):
  need(hexdigest(k),'canonical position SHA');v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'))
  for arr in arrays:
   i=np.searchsorted(arr,v)
   if i<len(arr) and arr[i]==v:return True
  return False
 return hit,dict(whole_coverage_receipt_sha256=sha(safe_rel(root,path)),raw_file_hash_count=len(doc['raw_file_hashes']),mandatory_raw_metadata_count=len(mandatory_raw_inventory(root)),membership_arrays=doc['membership_arrays'],replayed_games=doc['replayed_games'],replayed_plies=doc['replayed_plies'],global_historical_clearance=False,independent_verifier_sha256=doc['independent_verifier_sha256'])
