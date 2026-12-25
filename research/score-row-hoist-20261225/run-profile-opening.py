import json,subprocess,pathlib
p=pathlib.Path('.').resolve();ref=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn'; assert ref.exists()
fens=json.loads((p/'FIXTURES.json').read_text())['fens']; subset=[]
for phase in ('opening',):
 subset +=[x for x in fens if x['phase']==phase][:6]
print([(x['id'],x['phase']) for x in subset],flush=True)
files=[]
for i,f in enumerate(subset):
 d=p/'profile'/str(i+12);d.mkdir(exist_ok=True)
 proc=subprocess.run([str(p/'profile/driver'),str(ref),'3000000','0','0',f['fen']],cwd=d,capture_output=True,text=True,timeout=60)
 print(i,proc.returncode,proc.stdout.strip(),proc.stderr,flush=True)
 assert proc.returncode==0
 files.append(str(d/'gmon.out'))
out=subprocess.run(['gprof','-b',str(p/'profile/driver'),*files],capture_output=True,check=True)
(p/'profile/GPROF-opening.txt').write_bytes(out.stdout)
