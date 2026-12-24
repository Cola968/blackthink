#!/usr/bin/env python3
"""Derive separately named quarantine copies from exact source receipts; never mutate originals."""
import collections, hashlib, json, pathlib
P=pathlib.Path(__file__).resolve().parent
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
report=P/'CLOUD-DIGEST-AUDIT-V4-20261224.json'; r=json.loads(report.read_text())
assert r['status']=='AVAILABLE_CLAUDE_AND_HISTORICAL_LISTS_VERIFIED_ONLY' and not r['training_authorized']
out=P/('cloud-filtered-'+sha(report)[:8]);out.mkdir(exist_ok=False)
manifest={}
for cohort,spec in r['cohorts'].items():
    rejected={x['key_sha256'] for x in r['excluded_keys'][cohort]}; assert len(rejected)==spec['removed']; seen=set();counts=collections.Counter();excluded=set()
    dst=out/(cohort+'.jsonl')
    with dst.open('x') as f:
        for entry in spec['files']:
            src=P.parent/entry['name']; assert sha(src)==entry['sha256']
            for line in src.open():
                x=json.loads(line); k=x['network_symmetry_sha256']; assert k not in seen;seen.add(k)
                if k in rejected: excluded.add(k);counts['excluded_'+x['split']]+=1;continue
                f.write(line);counts['retained_'+x['split']]+=1
    assert excluded==rejected and all(counts[k]==v for k,v in spec['counts'].items() if not k.startswith('before_'))
    manifest[cohort]={'output_sha256':sha(dst),'size_bytes':dst.stat().st_size,'counts':dict(counts),'source_files':spec['files'],'exclusion_keys_sha256':hashlib.sha256(''.join(sorted(rejected)).encode()).hexdigest()}
(out/'MANIFEST.json').write_text(json.dumps({'status':'QUARANTINE_ONLY','training_authorized':False,'report_sha256':sha(report),'cohorts':manifest},indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v['counts'] for k,v in manifest.items()}),sha(out/'MANIFEST.json'))
