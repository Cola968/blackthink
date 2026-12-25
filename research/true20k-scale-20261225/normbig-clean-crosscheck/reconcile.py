from pathlib import Path
import numpy as np,json,hashlib
P=Path(__file__).resolve().parent;B=P.parents[1]
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
pins=['f60570495366d304b5ae3315d70f945e4a394b65a51be6745de4fb389f9cb3be','2cbde76624a3cbe8df692c8c320df44ef786eb4a092ba9ad99faa09fe63b5035','449e119e505c2a4b4b6579a4076fd65af8b8d9e99db5e72f29e5710e6a34948b']
parts=[P/f'd20full-clean-keys.part{i}of3.u64' for i in range(1,4)]
for f,h in zip(parts,pins):assert sha(f)==h
keys=np.concatenate([np.fromfile(f,'<u8')for f in parts]);assert len(keys)==2551501 and len(np.unique(keys))==len(keys)
known=json.load((B/'day25-expansion/state-replacement-small/SELECTION.json').open())['known_exclusion_lists']
r={};un=np.zeros(len(keys),bool)
for f,h in known.items():
 p=B/f;assert sha(p)==h;a=np.fromfile(p,'<u8');m=np.isin(keys,a);r[f]={'list_sha256':h,'list_keys':len(a),'hits':int(m.sum())};un|=m
def digest_key(r):return int.from_bytes(bytes.fromhex(r['network_symmetry_sha256'])[:8],'little')
base=B/'day25-expansion/state-replacement-small'
datasets={'E036_train':[base/'train_candidate-TRUE20K-QUARANTINE.jsonl'],'E036_devval':[base/'devval-TRUE20K-QUARANTINE.jsonl'],'TRUE20K_new':sorted((B/'day25-expansion/true20k-scale').glob('part-*/TRUE20K-QUARANTINE.jsonl'))}
separate={}
for tag,fs in datasets.items():
 a=np.array([digest_key(json.loads(l)) for f in fs for l in f.open()],'<u8');assert len(a)==len(np.unique(a));m=np.isin(keys,a);separate[tag]={'rows':len(a),'digest_hits':int(m.sum()),'scope':'membership reconciliation only, not automatically holdout except E036_devval'}
 if tag=='E036_devval':un|=m
# All prior technical diagnostic rows, include full canonical keys (not newly generated).
tech=json.load((base/'SELECTION.json').open())['prior_technical_receipts']
tech['day25-expansion/state-aliasing/FROZEN.jsonl']='3965684cec82089594cddef895f8d162e4fb572a92ed8cf98d773097b1196074'
td=[]
for f,h in tech.items():
 p=B/f;assert sha(p)==h;td.extend(digest_key(json.loads(l))for l in p.open())
td=np.unique(np.array(td,'<u8'));m=np.isin(keys,td);tech_hits=int(m.sum());un|=m
rpt=dict(scope='digest-only local independent cross-check of Claude supplied clean membership, not original row bytes/provenance or full replay. No training release, no data transfer.',normbig_clean_sha256_claimed='09cf5a022052acbb13c68545f831c32362e3e711492cf64656efc978a7a1db7e',claude_commit='79b40a1f02da33c6e70b04848a83ba0a748da236',digest_part_sha256=pins,digest_membership_count=len(keys),digest_unique=len(keys),known_exclusion_lists=r,technical_example_keys=len(td),technical_hits=tech_hits,separate_membership=separate,union_hits_including_E036_devval_and_prior_technical=int(un.sum()),remaining_before_missing_proofs=len(keys)-int(un.sum()),missing=['actual binary/actual node per historical part provenance; original full game replay + history; latest Claude full actual test/replay paths; Kaggle external600/prior15; 8 local sealed holdouts; global cross-cloud join'],training_authorized=False,release_approved=False)
hits=np.sort(keys[un]).astype('<u8');assert len(hits)==8;hits.tofile(P/'additional-exclude.u64');rpt['additional_exclude_file_sha256']=sha(P/'additional-exclude.u64');rpt['additional_exclude_u64_decimal']=[int(k)for k in hits];(P/'REPORT.json').write_text(json.dumps(rpt,indent=2)+'\n');print(json.dumps(rpt,indent=2))
