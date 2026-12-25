import json, hashlib, pathlib, collections, numpy as np
P=pathlib.Path(__file__).resolve().parent
R=P.parent; C=P/'claude-20261225'
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=R/'GEN17-NIGHT-CUMULATIVE-V60.json'; assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19'
m=json.loads(M.read_text())
pins={'gen13-calibration-games.u64':(106075,'d4c901213b15bd7570b2df2f80155096a9fa0f142c28d11bb818080125eab030'),'maxb-games.u64':(157835,'49c37f0268290ed31aa522c9b3ead78f0356f1bbcf3790974c1c42941db30e6b')}
screen=C/'gen17-screen-games.u64'
if screen.is_file(): pins[screen.name]=(3118568,'3c9d97ed671e52fd9df84a92cdab69ce5b6a7aa55ad7c616ae90ecb9557cf716')
a={}
for n,(rows,h) in pins.items():
 f=C/n; assert sha(f)==h
 x=np.fromfile(f,'<u8'); assert len(x)==rows and np.all(x[1:]>x[:-1]); a[n]=x
union=np.unique(np.concatenate(list(a.values())))
def hits(x,v):
 i=np.searchsorted(v,x); return (i<len(v)) & (v[np.minimum(i,len(v)-1)]==x)
n=0; hits_by=collections.Counter(); bysplit=collections.Counter(); found=[]
known_static=set((R/'static-tech-fresh-20261225/full-path-keys.txt').read_text().splitlines())
for s in m['shards']:
 p=R/s['name']/'retained.jsonl'; rep=R/s['name']/'REPORT.json'
 assert sha(rep)==s['rep_sha256']; r=json.loads(rep.read_text())
 if 'realized claims only' not in (r.get('production_method') or ''): continue
 assert sha(p)==s['retained_sha256']==r['files']['retained.jsonl']
 rows=[json.loads(line) for line in p.open()]; assert len(rows)==s['counts']['retained']
 k=[v['network_symmetry_sha256'] for v in rows]
 assert all(len(t)==64 for t in k)
 x=np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in k],'<u8')
 hh=hits(x,union)
 for name, ls in a.items(): hits_by[name]+=int(hits(x,ls).sum())
 for i in np.flatnonzero(hh):
  v=rows[int(i)]; key=k[int(i)]; reason=[name for name,ls in a.items() if hits(x[i:i+1],ls)[0]]
  found.append({'source':s['name'],'key':key,'game_id':v['game_id'],'split':v['split'],'new_lists':reason,'also_known_static':key in known_static})
  bysplit[v['split']]+=1
 n+=len(rows)
assert n==3549490
out={'status':'PARTIAL actual-byte digest exclusion, quarantine only','training_authorized':False,'champion_authorized':False,'source_manifest_sha256':sha(M),'schema':'bt-canon-1 uint64 LE SHA256 prefix','checked':n,'sources':{key:{'rows':v[0],'sha256':v[1]} for key,v in pins.items()},'union_count':len(union),'raw_new_hits':len(found),'hit_by_list':dict(hits_by),'hit_by_split':dict(bysplit),'also_known_static':sum(row['also_known_static'] for row in found),'candidate_count_before_other_missing_gates':n-13-len(found)+sum(row['also_known_static'] for row in found),'hits':found,'missing':['Kaggle external600 exact digests','Kaggle prior15 exact digests','local sealed holdouts','cross-cloud global training intersection']+([] if screen.is_file() else ['Claude screen-game paths']), 'notes':'No actual raw PGN verification for Claude; four missing MAX-B paths and screen count discrepancy still unresolved; SHA-verified digest lists only. No training pack generated.'}
f=P/'claude-actual-exclusion-receipt.json'; f.write_text(json.dumps(out,indent=2)); print(json.dumps({k:v for k,v in out.items() if k!='hits'},indent=2)); print('receipt SHA',sha(f))
