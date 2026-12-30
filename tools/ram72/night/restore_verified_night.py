import collections,hashlib,json,sqlite3,sys,zipfile
from pathlib import Path
from verify_night_selfplay import REC,orbit,board_from_key,sha,require
root=Path(sys.argv[1]); backup=Path(sys.argv[2]); hashes={'G3-E04-QUARANTINE-scout-20261229.zip':'099756550f389ed34a94b48562bb7cd682f70e31eed8ab6513cd712affd143ef','G3-E04-QUARANTINE-wave000-20261229.zip':'835d6c6d96a58fadea0200d592ce9d4ec4f39b024ac6cb4e173cac495f8c4567','G3-E04-QUARANTINE-wave001-20261229.zip':'ea38e63395fcba74cd50d1ba29c2b79af7e3fe91d1d1f82224b36d183313cdae','G3-E04-QUARANTINE-wave002-004-20261230.zip':'0cb119ed9204aea5c728371dd85f720e0a117beac144d1aef0b0557583fc70b4','G3-E04-QUARANTINE-wave005-006-20261230.zip':'607a08e87e3d577cd7fa0c1126922517e8260a559ddbace3696460b3d51fe3b8','G3-E04-QUARANTINE-wave007-20261230.zip':'11a6f02f3f80449afdec085f1d928236fdef5e8d198a3d83b91cc8e1a1c24b68'}
assert not (root/'runs').exists() and not (root/'night-dedup.sqlite').exists()
for n,h in hashes.items():
 p=backup/n;require(sha(p)==h,'backup changed');
 with zipfile.ZipFile(p) as z:
  require(z.testzip() is None,'bad ZIP');require(all((root/f.filename).resolve().is_relative_to(root.resolve()) for f in z.infolist()),'path escape');z.extractall(root)
require(sha(root/'quarantine-gate.json')=='8f925895d47405254d1747b5b78974139d571a4e4f41e17ecb472f90d6efa273','gate mismatch')
db=sqlite3.connect(root/'night-dedup.sqlite');db.execute('CREATE TABLE seen(k BLOB PRIMARY KEY) WITHOUT ROWID');db.execute('CREATE TABLE games(gid INTEGER PRIMARY KEY,seed TEXT UNIQUE)');totals=collections.Counter();records=[];runs=root/'runs'
for v in [runs/'scout-verified']+[runs/f'wave-{i:03d}'/'verified' for i in range(8)]:
 m=json.loads((v/'verified.json').read_text());require(m['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and m['authorization']=='Sentinel_8d216818f8688191b4c054fb28a75653','wrong scope');ids=set(); counts=collections.Counter()
 for wk in m['workers']:
  folder=(runs if v.name=='scout-verified' else v.parent)/wk['path'];rec=json.loads((folder/'receipt.json').read_text());require(sha(folder/'receipt.json')==wk['receipt_sha256'] and rec['ledger_sha256']==sha(folder/'games.jsonl'),'worker provenance mismatch');a=[json.loads(l) for l in (folder/'attempts.jsonl').open()];require(len(a)==rec['attempts'] and sum(x['nodes'] for x in a)==rec['native_nodes'],'attempt receipt');att={x['gid']:x for x in a if x['reason']=='terminal'}
  for l in (folder/'games.jsonl').open():
   g=json.loads(l);gid=g['game_id'];require(gid in att and g['seed']==att[gid]['seed'],'game/attempt identity');db.execute('INSERT INTO games VALUES (?,?)',(gid,str(g['seed'])));ids.add(gid)
 for n,meta in m['files'].items():
  p=v/n;require(sha(p)==meta['sha256'] and p.stat().st_size==meta['rows']*REC.size,'BTD receipt mismatch');b=int(n.split('-n')[1].split('-')[0]);kcount=0
  with p.open('rb') as f:
   for rec in iter(lambda:f.read(REC.size),b''):
    occ,bb,cp,wdl,stm,gid=REC.unpack(rec);require(gid in ids and stm in (0,1) and wdl in (0,1,2),'bad BTD identity');key=orbit(board_from_key(occ.to_bytes(8,'little')+bb+bytes([stm])));db.execute('INSERT INTO seen VALUES (?)',(key,));kcount+=1
  counts[b]+=kcount
 require(dict(counts)=={int(k):w for k,w in m['budgets'].items()},'count mismatch');totals.update(counts);db.commit();records.append({'folder':str(v.relative_to(root)),'receipt_sha':sha(v/'verified.json'),'rows':dict(counts)});print(records[-1],flush=True)
assert totals=={10000:335529,20000:190544};assert db.execute('SELECT COUNT(*) FROM seen').fetchone()[0]==526073;games=db.execute('SELECT COUNT(*) FROM games').fetchone()[0];db.close();(root/'restored-verified.json').write_text(json.dumps({'status':'VERIFIED_RESUMABLE_BACKUPS','scope':'prior complete independently verified receipts restored, all BTD hashes and canonical exact keys, worker ledger hashes and attempt IDs rechecked; no claim about unavailable waves','totals':dict(totals),'games':games,'archives':hashes,'receipts':records,'next_wave_reserved':100},indent=2,sort_keys=True));print('restored',dict(totals),games,flush=True)
