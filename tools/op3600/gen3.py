"""day job: new self-play data with the better of the two nets night / ft2 as teacher. gen3.py MILLIONS THREADS"""
import json,re,subprocess,sys
from pathlib import Path
C=Path(__file__).resolve().parent; r=[json.loads(l) for l in open(C/'results.jsonl')]; m=[x for x in r if x['name']=='ft2-night']
e=float(re.search(r'Elo: (-?[\d.]+)',m[-1]['Elo:'])[1]) if m else -1; net='engines/ft2-e03.bnn' if e>0 else 'engines/a4-night-e08.bnn'; print('teacher',net,'ft2 vs night',e,flush=True); (C/'data3').mkdir(exist_ok=True); (C/'data3/TEACHER.txt').write_text(net)
sys.exit(subprocess.run([str(C/'night/bt_gen.exe'),str(C/net),str(C/'exclude-all.hex'),str(C/'data3'),'5000',sys.argv[2],sys.argv[1]]).returncode)
