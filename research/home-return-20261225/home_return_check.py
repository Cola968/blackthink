"""Portable read-only dry-run (no PC/engine invocation). Missing exact AVG3 is a clear independent BLOCK."""
from pathlib import Path
import argparse,hashlib,json
P=Path(__file__).resolve().parent
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
p=argparse.ArgumentParser();p.add_argument('--source-dir',type=Path,required=True);p.add_argument('--gen13',type=Path);p.add_argument('--avg3',type=Path);p.add_argument('--delta-dir',type=Path,required=True);a=p.parse_args()
m=json.load((P/'HOME-RETURN-MANIFEST.json').open())
def check(f,h):
 if f is None or not f.is_file():return {'status':'BLOCK_MISSING_LOCAL_FILE','expected_sha256':h}
 a=sha(f);return {'status':'PASS'if a==h else 'BLOCK_SHA_MISMATCH','actual_sha256':a,'expected_sha256':h}
source={f:check(a.source_dir/f,h)for f,h in m['pinned_source_sha256'].items()}
r={'scope':'read-only dry-run; no engine/test/PC action','source_files':source,'source_pass':sum(q['status']=='PASS'for q in source.values()),'source_total':len(source),'Gen13':check(a.gen13,m['gen13']['sha256']),'AVG3':check(a.avg3,m['avg3']['sha256']),'E050_delta':check(a.delta_dir/'MODEL-DELTAS.json',m['e050']['delta_sha256']),'restore_script':check(a.delta_dir/'restore_models.py',m['e050']['restore_sha256']),'windows_runtime_verified':False,'official_rating_claim':False,'champion_approved':False}
print(json.dumps(r,indent=2))
