import os,pathlib,zipfile,hashlib,json,sys
P=pathlib.Path(__file__).resolve().parent
D=P/sys.argv[1]
r=json.loads((D/'REPORT.json').read_text())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for n,h in r['files'].items(): assert sha(D/n)==h
members={f'raw/{f.name}':f for f in D.iterdir() if f.is_file()}
src=[p for p in P.glob('produce*.py') if p.exists() and sha(p)==r['producer_sha256']];assert len(src)==1;members[src[0].name]=src[0]
drivers=[p for p in (P.parent/'gen17-recovery/selfplay_gen17.cpp',P/'selfplay_equalgame.cpp',P/'selfplay_equalgame_scout.cpp',P/'selfplay_equalgame_scout_realized.cpp') if p.exists() and sha(p)==r['engine_source_sha256']];assert len(drivers)==1;members[drivers[0].name]=drivers[0]
members['README.txt']=P/'README.txt'
manifest={n:sha(f) for n,f in members.items()}
z=P/f'GEN17-Independent-{D.name}.zip'
assert not z.exists()
with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as f:
 for n,p in members.items():f.write(p,n)
 f.writestr('MANIFEST-SHA256.json',json.dumps(manifest,indent=2))
with zipfile.ZipFile(z) as f:
 assert set(f.namelist())==set(members)|{'MANIFEST-SHA256.json'}
 for n,h in manifest.items():assert hashlib.sha256(f.read(n)).hexdigest()==h
 print(json.dumps({'archive':str(z),'bytes':z.stat().st_size,'sha256':sha(z),'members':len(manifest),'status':'verified','candidates':r['eligible_local_candidates']}))
