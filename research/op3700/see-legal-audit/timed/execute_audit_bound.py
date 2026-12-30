"""Bind exact V3 replay to actual timed run bytes; no chess engines or normal search."""
import argparse,datetime as dt,hashlib,json,pathlib,subprocess,sys
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');P=B/'endgame/see-timed-frozen-20261230'
AUD=P/'timed_audit_v3.py';AUD_SHA='6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5';MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';KEY='0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d';GID='355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844'
def req(x,m):
 if not x:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def snapshot(run):
 # Partial interrupted runs may lack receipt, but all actual ledger bytes still bound
 # for salvage; incomplete receipt never yields primary.
 p=run/'receipt.json';setup=run/'setup.json';found={x.name:sha(x)for x in sorted(run.glob('lane-*.jsonl'))}
 r=json.loads(p.read_text())if p.exists()else None
 consistent=bool(r and setup.exists()and r.get('setup_sha')==sha(setup)and r.get('ledger_sha')==found)
 return dict(run_path=str(run.resolve()),setup_sha=sha(setup)if setup.exists()else None,receipt_sha=sha(p)if p.exists()else None,ledger_sha=found,receipt_consistent=consistent)
def outputs(out):
 names=('report.json','eval-only-orbits.hex','salvage-receipt.json','salvage-eval-only-orbits.hex','strict-failure.json')
 return {n:sha(out/n)for n in names if(out/n).is_file()}
def main():
 ap=argparse.ArgumentParser()
 for k in ('run','out','receipt'):ap.add_argument('--'+k,type=pathlib.Path,required=True)
 a=ap.parse_args();a.run=a.run.resolve();a.out=a.out.resolve();a.receipt=a.receipt.resolve()
 req(a.run.is_dir()and not a.out.exists()and not a.receipt.exists()and a.receipt.parent.is_dir(),'fresh audit output/receipt')
 for p,h in [(AUD,AUD_SHA),(P/'manifest.json',MF),(P/'eval-only-source-paths.hex',KEY),(P/'eval-only-source-game-ids.txt',GID)]:req(sha(p)==h,'audit/source pin')
 before=snapshot(a.run);start=dt.datetime.now(dt.timezone.utc).isoformat()
 cmd=[sys.executable,'-B',str(AUD),'--manifest',str(P/'manifest.json'),'--run',str(a.run),'--out',str(a.out),'--source-keys',str(P/'eval-only-source-paths.hex'),'--source-gids',str(P/'eval-only-source-game-ids.txt')]
 log=a.receipt.with_suffix('.log');req(not log.exists(),'fresh audit log')
 with log.open('xb')as f:
  try:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=600,check=False);code=r.returncode
  except subprocess.TimeoutExpired:code=124
 after=snapshot(a.run);out=outputs(a.out);unchanged=before==after
 primary=bool(code==0 and unchanged and before['receipt_consistent']and 'report.json'in out and 'eval-only-orbits.hex'in out and json.loads((a.out/'report.json').read_text()).get('primary_valid')is True)
 receipt=dict(schema='SEE_TIMED_BOUND_AUDIT_V1',executor_sha=sha(__file__),audit_sha=AUD_SHA,manifest_sha=MF,source_key_sha=KEY,source_gid_sha=GID,run_path=str(a.run),audit_path=str(a.out),command=cmd,before=before,after=after,unchanged=unchanged,output_hashes=out,log_sha=sha(log),returncode=code,start_utc=start,end_utc=dt.datetime.now(dt.timezone.utc).isoformat(),primary_valid=primary)
 with a.receipt.open('x')as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(receipt));req(primary,'bound audit incomplete/unclean; salvage only')
if __name__=='__main__':main()

