#!/usr/bin/env python3
"""Isolated research-only storage/index prototype. It never removes originals."""
import argparse, contextlib, gzip, hashlib, json, os, re, sqlite3, struct, tempfile, time
from pathlib import Path
DIGEST=re.compile(r'[a-f0-9]{64}\Z')
def require(x,msg):
 if not x: raise ValueError(msg)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(Path(p).read_text())
def atomic_json(path,obj):
 path=Path(path);fd,tmp=tempfile.mkstemp(prefix=path.name+'.',dir=path.parent)
 with os.fdopen(fd,'w') as f:json.dump(obj,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
def keybytes(key):
 if isinstance(key,bytes):require(len(key)==32,'full SHA required');return key
 require(isinstance(key,str) and DIGEST.fullmatch(key),'full SHA required');return bytes.fromhex(key)

class Source:
 """Logical retained JSONL reader; raw/compressed proofs use identical source SHA."""
 def __init__(self,path,receipt=None,expected_sha=None,expected_rows=None):
  self.path=Path(path);self.gz=self.path.suffix=='.gz';self.receipt=load(receipt) if receipt else None;self.rawsha=expected_sha;self.rows=expected_rows
  if self.gz:
   r=self.receipt;require(r and r['format']=='gzip-jsonl-lossless-v1' and r['research_only'] and not r['train_authorization'],'gzip receipt required')
   require(sha(self.path)==r['gzip_sha256'] and self.path.stat().st_size==r['gzip_bytes'],'gzip bytes mismatch')
   require((expected_sha is None or expected_sha==r['source_sha256']) and (expected_rows is None or expected_rows==r['row_count']),'gzip/raw identity mismatch')
   self.rawsha=r['source_sha256'];self.rows=r['row_count']
  require(self.rawsha is None or DIGEST.fullmatch(self.rawsha),'expected source SHA')
 def iterrows(self):
  h=hashlib.sha256();n=length=0
  with (gzip.open(self.path,'rb') if self.gz else self.path.open('rb')) as f:
   for line in f:
    h.update(line);length+=len(line);n+=1
    require(line.endswith(b'\n'),'unterminated JSONL row')
    r=json.loads(line);require(isinstance(r,dict),'row object required');yield r
  require(self.rawsha is None or h.hexdigest()==self.rawsha,'logical source SHA mismatch')
  require(self.rows is None or n==self.rows,'logical source row count mismatch')
  if self.gz:require(length==self.receipt['source_bytes'],'logical byte count mismatch')
  self.verified={'source_sha256':h.hexdigest(),'row_count':n,'source_bytes':length}

def compress(source,dest,audit_sha=None,report_sha=None,expected_sha=None,expected_rows=None):
 """Deterministic gzip; full decompress/re-hash before receipt, no source deletion."""
 source=Path(source);dest=Path(dest);receipt=Path(str(dest)+'.json')
 require(source.is_file() and not dest.exists() and not receipt.exists(),'missing source or overwrite refused')
 h=hashlib.sha256();n=length=0;t=time.monotonic()
 fd,tmp=tempfile.mkstemp(prefix=dest.name+'.',dir=dest.parent)
 with os.fdopen(fd,'wb') as out,source.open('rb') as inp:
  with gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=5) as gz:
   for line in inp:
    require(line.endswith(b'\n'),'unterminated row');json.loads(line);h.update(line);length+=len(line);n+=1;gz.write(line)
  out.flush();os.fsync(out.fileno())
 expected=h.hexdigest()
 require((expected_sha is None or expected==expected_sha) and (expected_rows is None or n==expected_rows),'source/report mismatch')
 # Stream decoded bytes AGAIN; byte identity proven on closed compressed stream.
 with gzip.open(tmp,'rb') as inp:
  dec=hashlib.sha256();length2=n2=0
  for line in inp:dec.update(line);length2+=len(line);n2+=1
 require(dec.hexdigest()==expected and (length2,n2)==(length,n),'lossless verification failure')
 os.replace(tmp,dest)
 r={'format':'gzip-jsonl-lossless-v1','source_sha256':expected,'source_bytes':length,'row_count':n,'gzip_sha256':sha(dest),'gzip_bytes':dest.stat().st_size,'audit_sha256':audit_sha,'report_sha256':report_sha,'lossless_verified':True,'research_only':True,'train_authorization':False,'seconds':time.monotonic()-t}
 atomic_json(receipt,r);return r

def shard_source(directory):
 """Fail closed: exactly numbered finished shard, report pins accepted rows + full SHA, audit equal counts."""
 d=Path(directory);require(re.fullmatch(r'shard-[0-9]+',d.name) and (d/'finished-utc.txt').is_file(),'unfinished/malformed shard')
 report=d/'REPORT.json';audit=d/'FINAL-AUDIT.json';selection=d/'selection.json';r=load(report);a=load(audit);v=load(selection);n=r['accepted_quarantined'];h=r['candidate_sha256'];sid=int(d.name.split('-')[1]);seed=v['game_seed'];gc=v['game_count']
 require(isinstance(seed,int) and seed>=0 and v['shard_id']==sid and v['game_id_offset']==sid*100000 and isinstance(gc,int) and 0<gc<=100000 and v['train_authorization'] is False,'provider seed/shard selection identity')
 require(n>0 and DIGEST.fullmatch(h) and r['train_authorization'] is False and a['train_authorization'] is False and a['all_rows_provenance_match']==a['all_rows_canonical_unique']==a['both_packs_exact_repack_match']==n,'research receipt mismatch')
 raw=d/'retained-candidate.jsonl';gz=d/'retained-candidate.jsonl.gz';gmeta=Path(str(gz)+'.json')
 require(raw.is_file() or gz.is_file(),'missing retained data')
 if gz.is_file():
  require(gmeta.is_file(),'gzip missing receipt');s=Source(gz,gmeta,h,n)
  require(s.receipt['audit_sha256']==sha(audit) and s.receipt['report_sha256']==sha(report),'gzip audit/report mismatch')
  if raw.is_file():require(sha(raw)==h and raw.stat().st_size==s.receipt['source_bytes'],'raw/gzip mismatch')
 else:s=Source(raw,expected_sha=h,expected_rows=n)
 return s,{'shard':sid,'provider':'dot','game_seed':seed,'game_count':gc,'game_namespace':f'provider=dot|seed={seed}|shard={sid}','selection_sha256':sha(selection),'source_sha256':h,'row_count':n,'audit_sha256':sha(audit),'report_sha256':sha(report),'finished_sha256':sha(d/'finished-utc.txt')}

def inventory(root,through,allow_pending=True):
 """Enumerate directories, not glob only raw files; never skip missing compressed or missing index shard."""
 root=Path(root);found={}
 for d in root.iterdir():
  if not d.is_dir() or not re.fullmatch(r'shard-[0-9]+',d.name):continue
  n=int(d.name.split('-')[1]);require(n>0 and n not in found,'duplicate shard ID alias');found[n]=d
  if n>through:require(allow_pending and n==through+1 and not (d/'finished-utc.txt').exists(),'unindexed later shard or unexpected gap')
 require(set(range(1,through+1))<=set(found),'missing prior shard directory')
 result=[]
 for n in range(1,through+1):
  d=found[n];require((d/'finished-utc.txt').is_file(),'missing prior finished marker')
  v=shard_source(d);require(v[1]['shard']==n,'shard identity');result.append(v)
 return result

class Index:
 """Disk-backed exact BLOB lookup, bounded page cache; atomic shard commits."""
 def __init__(self,path,write=True):
  self.path=Path(path);self.write=write
  if write:
   self.db=sqlite3.connect(path,timeout=60)
   self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
  else:self.db=sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro',uri=True,timeout=60)
  self.db.execute('PRAGMA cache_size=-32768');self.db.execute('PRAGMA temp_store=FILE')
  if write:
   self.db.executescript("""
   CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, source_sha TEXT NOT NULL, rows INTEGER NOT NULL, inserted INTEGER NOT NULL, meta TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS positions(digest BLOB PRIMARY KEY CHECK(length(digest)=32), source_id INTEGER NOT NULL) WITHOUT ROWID;
   CREATE TABLE IF NOT EXISTS games(namespace TEXT NOT NULL, game_id INTEGER NOT NULL, split INTEGER NOT NULL CHECK(split IN (0,1)), PRIMARY KEY(namespace,game_id)) WITHOUT ROWID;
   """)
 def close(self):self.db.close()
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
 def __contains__(self,k):return self.db.execute('SELECT 1 FROM positions WHERE digest=?',(keybytes(k),)).fetchone() is not None
 def __len__(self):return self.count()
 def game_split(self,namespace,g):
  v=self.db.execute('SELECT split FROM games WHERE namespace=? AND game_id=?',(namespace,g)).fetchone()
  return None if v is None else ('train' if v[0]==0 else 'validation')
 def count(self):return self.db.execute('SELECT COALESCE(SUM(inserted),0) FROM sources').fetchone()[0]
 def add(self,name,source,meta,namespace=None,canonical=None,kind='retained',historical=None):
  """Strict retained rows duplicate -> rollback entire source; protected keys can be idempotently unioned.
  canonical callable independently recomputes network-visible full digest (optional; production source audit already checks)."""
  require(self.write and kind in ('retained','prior','protected'),'read-only or invalid source kind')
  if kind!='protected':
   namespace=namespace or meta.get('game_namespace');require(isinstance(namespace,str) and re.fullmatch(r'provider=[^|]+\|seed=[^|]+\|shard=[^|]+',namespace),'explicit provider+seed+shard namespace required')
   require(meta.get('game_namespace',namespace)==namespace,'game namespace mismatch');meta={**meta,'game_namespace':namespace}
  m=json.dumps(meta,sort_keys=True,separators=(',',':'));h=meta['source_sha256'];n=meta['row_count'];require(source.rawsha==h and source.rows==n,'source expected identity required')
  with self.db:
   self.db.execute('BEGIN IMMEDIATE')
   old=self.db.execute('SELECT source_sha,rows,meta,kind FROM sources WHERE name=?',(name,)).fetchone()
   if old:
    require(old==(h,n,m,kind),'indexed source changed')
    return {'already_indexed':True,'rows':n}
   if kind=='protected':require(not self.db.execute("SELECT 1 FROM sources WHERE kind!='protected' LIMIT 1").fetchone(),'protected inputs must be committed before retained/prior rows')
   sid=self.db.execute('INSERT INTO sources(name,kind,source_sha,rows,inserted,meta) VALUES(?,?,?,?,0,?)',(name,kind,h,n,m)).lastrowid
   inserted=0;last=None
   for r in source.iterrows():
    k=keybytes(r['network_symmetry_sha256'])
    if canonical:require(k==keybytes(canonical(r)),'canonical/mirror SHA mismatch')
    if historical is not None and kind!='protected':require(k not in historical,'known historical prefix hit')
    if kind!='protected':
     g=r.get('game_index');s=r.get('split');require(isinstance(g,int) and g>=0 and s in ('train','validation'),'game index/split required')
     if 'shard' in meta:require(g<meta['game_count'] and r.get('game_id')==meta['shard']*100000+g,'game ID/index outside seed/shard namespace')
     t=(namespace,g,0 if s=='train' else 1)
     if last!=t:
      oldsplit=self.db.execute('SELECT split FROM games WHERE namespace=? AND game_id=?',t[:2]).fetchone()
      require(oldsplit is None or oldsplit[0]==t[2],'game crosses train/validation')
      if oldsplit is None:self.db.execute('INSERT INTO games VALUES(?,?,?)',t)
      last=t
    try:
     if kind=='protected':
      inserted+=self.db.execute('INSERT OR IGNORE INTO positions VALUES(?,?)',(k,sid)).rowcount
     else:self.db.execute('INSERT INTO positions VALUES(?,?)',(k,sid));inserted+=1
    except sqlite3.IntegrityError as e:raise ValueError('duplicate canonical position across retained/prior/protected source: '+k.hex()) from e
   require(source.verified['source_sha256']==h and source.verified['row_count']==n,'source stream mismatch')
   require(kind=='protected' or inserted==n,'row count mismatch')
   self.db.execute('UPDATE sources SET inserted=? WHERE id=?',(inserted,sid))
  return {'source':name,'rows':n,'inserted':inserted,'research_only':True,'train_authorization':False}
 def verify_inventory(self,expected,extra_expected=()):
  """Check exact indexed retained shard identities + pinned extra prior/technical inputs."""
  want={f"shard-{m['shard']:04d}":json.dumps(m,sort_keys=True,separators=(',',':')) for _,m in expected};want.update({k:json.dumps(v,sort_keys=True,separators=(',',':')) for k,v in extra_expected})
  # Raw representations are checked by SHA at strict checkpoint/activation. Compressed bytes
  # were already verified by Source against the lossless receipt; their logical SHA is pinned.
  for s,m in expected:
   if not s.gz:require(sha(s.path)==m['source_sha256'],'indexed raw source changed')
  got=dict(self.db.execute('SELECT name,meta FROM sources'))
  require(got==want,'index coverage or source receipt mismatch; never use partial index')
  return sum(m['row_count'] for _,m in expected)
 def audit_snapshot(self):
  require(self.write,'checkpoint requires exclusive writer');require(not self.db.in_transaction,'active transaction')
  ck=self.db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone();require(ck[0]==0,'WAL checkpoint busy')
  require(self.db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database integrity failure')
  exact=self.db.execute('SELECT count(*) FROM positions').fetchone()[0];require(exact==self.count(),'actual index count differs from source receipts')
  # Must run with no other writer; snapshot SHA is valid only for this frozen DB.
  by={k:{'input_rows':rows,'inserted':ins} for k,rows,ins in self.db.execute('SELECT kind,SUM(rows),SUM(inserted) FROM sources GROUP BY kind')}
  return {'positions_by_kind':by,'sqlite_sha256':sha(self.path),'bytes':self.path.stat().st_size,'positions':exact,'games':self.db.execute('SELECT count(*) FROM games').fetchone()[0],'sources':self.db.execute('SELECT count(*) FROM sources').fetchone()[0],'research_only':True,'train_authorization':False}

class Historical64:
 """Sorted little-endian uint64 historical inventories; membership distinct from full-SHA dedup.
  Two file mmaps, no Python sets. Inputs SHA and sortedness pinned before use."""
 def __init__(self,paths):
  import mmap
  self.handles=[]
  for p,h,n in paths:
   p=Path(p);require(sha(p)==h and p.stat().st_size==8*n and n>0,'historical pin')
   f=p.open('rb');mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
   prev=-1
   for (k,) in struct.iter_unpack('<Q',mm):require(k>prev,'historical inventory unsorted');prev=k
   self.handles.append((f,mm,n))
 @classmethod
 def pinned(cls,root):
  root=Path(root);p=root/'PINNED_MANIFEST.json';require(sha(p)=='0c232298ab3c42097dcacf8505e60342175df4b189050b10a5ff391c886ade11','historical manifest pin')
  m=load(p)
  return cls([(root/f'tier{t}-positions.u64',m['tiers'][t]['files'][f'tier{t}-positions.u64'],n) for t,n in [('A',1716696),('B',766983)]])
 def __contains__(self,key):
  # Existing campaign policy uses first eight digest bytes little endian, not a full SHA equality claim.
  x=int.from_bytes(keybytes(key)[:8],'little')
  for _,mm,n in self.handles:
   lo,hi=0,n
   while lo<hi:
    mid=(lo+hi)//2;k=struct.unpack_from('<Q',mm,8*mid)[0]
    if k<x:lo=mid+1
    else:hi=mid
   if lo<n and struct.unpack_from('<Q',mm,8*lo)[0]==x:return True
  return False
 def close(self):
  for f,mm,_ in self.handles:mm.close();f.close()

def main():
 ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest='cmd',required=True)
 c=sub.add_parser('compress');c.add_argument('shard');c.add_argument('dest')
 g=sub.add_parser('build-shard');g.add_argument('shard');g.add_argument('db')
 x=ap.parse_args()
 if x.cmd=='compress':
  s,m=shard_source(x.shard);require(not s.gz,'expected raw source');print(json.dumps(compress(s.path,x.dest,m['audit_sha256'],m['report_sha256'],m['source_sha256'],m['row_count']),sort_keys=True))
 else:
  s,m=shard_source(x.shard)
  with Index(x.db) as db:print(json.dumps(db.add(f"shard-{m['shard']:04d}",s,m),sort_keys=True))
if __name__=='__main__':main()
