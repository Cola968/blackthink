"""Actual strict-stage negative preflight: reserve missing rejects, pinned technical reserve still cannot bypass match gate."""
import hashlib,json,pathlib,subprocess,sys
P=pathlib.Path(__file__).resolve().parent;S=P/'GEN17-V4-realized-256297-quarantine';M=json.loads((S/'MASTER.json').read_text());c=S/M['specifications'][0]['cohort']['file'];sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
dest=P/'must-not-create-v9-gate-output';assert not dest.exists()
cmd=[sys.executable,str(P/'gen17_warmtrain_v9.py'),'gate','--tools',str(P.parent/'kaggle-pilot-source/tools'),'--holdout',str(P.parent/'kaggle-partial-holdout'),'--cohort',str(c),'--cohort-sha',sha(c),'--out',str(dest)]
a=subprocess.run(cmd,capture_output=True,text=True,timeout=60);assert a.returncode!=0 and 'fresh static technical reserve required' in a.stderr and not dest.exists()
reserve=P.parent/'gen17-night/static-tech-fresh-20261225/full-path-keys.txt';b=subprocess.run(cmd+['--static-reserve',str(reserve)],capture_output=True,text=True,timeout=60);assert b.returncode!=0 and 'newer match receipt gates required' in b.stderr and not dest.exists()
print('PASS: missing fresh reserve rejected; exact reserve accepted, required external path receipt still blocks; no pack emitted.')
