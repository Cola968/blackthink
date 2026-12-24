"""All staged manifests must enter strict provenance checks, then refuse missing real exclusion receipts."""
import hashlib,json,pathlib,subprocess,sys
P=pathlib.Path(__file__).resolve().parent
S=P/'GEN17-V4-realized-256297-quarantine';M=S/'MASTER.json';sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(M)=='c1c2e564fb4321cb6d428d15d4146166d05a870f715f83a6cd03f1ecebbf5272'
m=json.loads(M.read_text());assert not m['training_authorized']
out=P/'STAGED-V6-NEGATIVE-GATE-PREFLIGHT-256297.json';assert not out.exists()
records=[]
for s in m['specifications']:
 c=S/s['cohort']['file'];assert sha(c)==s['cohort']['sha256']
 target=P/('must-not-exist-'+c.stem);assert not target.exists()
 cmd=[sys.executable,str(P/'gen17_warmtrain_v6.py'),'gate','--tools',str(P.parent/'kaggle-pilot-source/tools'),'--holdout',str(P.parent/'kaggle-partial-holdout'),'--out',str(target),'--cohort',str(c),'--cohort-sha',sha(c)]
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
 assert r.returncode!=0 and 'newer match receipt gates required' in r.stderr and not target.exists(),r.stderr[-2000:]
 records.append({'cohort':c.name,'sha256':sha(c),'retained':s['retained'],'expected_block':'newer match receipt gates required','exit_code':r.returncode,'output_created':False})
result={'status':'TECHNICAL_PREFLIGHT_PASS_STRICT_GATE_BLOCKED','training_authorized':False,'master_sha256':sha(M),'wrapper_sha256':sha(P/'gen17_warmtrain_v6.py'),'records':records,'total_rows':sum(x['retained'] for x in records),'note':'Strict pathway source pins and realized parity proof pass up to real receipt check; no training pack emitted, no missing receipt fabricated.'}
out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(sha(out),len(records),result['total_rows'])
