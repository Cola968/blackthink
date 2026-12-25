"""Read-only lower-scope matched-row eligibility and hypothetical strict split, no pack/gate/training."""
import json,hashlib,pathlib,collections,numpy as np
P=pathlib.Path(__file__).parent.resolve();N=P.parent/'gen17-night';H=P.parent/'kaggle-partial-holdout'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=P/'GEN17-V4-realized-256297-quarantine/MASTER.json';assert sha(M)=='c1c2e564fb4321cb6d428d15d4146166d05a870f715f83a6cd03f1ecebbf5272';m=json.load(M.open());assert not m['training_authorized']
D=N/'GEN17-DEEP-STAGED-10K-QUARANTINE';assert sha(D/'INDEPENDENT-AUDIT.json')=='3c30d23a492f670fa958ef396ecffc45318e802a8792cee408c585f0df2b3ad1';f=D/'MATCHED-QUARANTINE.jsonl';assert sha(f)=='0bc384c59b67b053f8f55bf19dd58df0e3300cf709383ff17c404347a4333407'
pins={H/'tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',H/'tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8',N/'claude-exclusions/union.u64':'81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453'}
for p,h in pins.items():assert sha(p)==h
held=np.unique(np.concatenate([np.fromfile(p,'<u8')for p in pins]))
static=N/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(static)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';tech=set(static.read_text().splitlines())
parity=N/'realized-parity-tech-keys.txt';pr=json.load(open(N/'realized-parity-receipt.json'));assert sha(parity)==pr['keys_sha256'];tech.update(parity.read_text().splitlines())
other=N/'teacher-compare-tech-keys.txt';assert sha(other)=='f75a4a1748a0a9fc071f27719ad7a249d6e69acdd9f8c3acdb9141b88daddb6f';tech.update(other.read_text().splitlines())
rows=[json.loads(l)for l in f.open()];assert len(rows)==len({x['game_id'] for x in rows})==9771
counts=collections.Counter();phase=collections.Counter();side=collections.Counter();excluded=[]
for x in rows:
 k=x['network_symmetry_sha256'];u=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(held,u);hit=i<len(held) and held[i]==u
 if hit or k in tech:
  excluded.append({'key_sha256':k,'reason':'frozen_known' if hit else 'technical_full_path'});continue
 split='validation' if x['split']=='devval' or hashlib.sha256(('GEN17-FREEZE-SPLIT-V1:'+x['game_id']).encode()).digest()[0]<32 else 'train'
 counts[split]+=1;phase[x['phase']]+=1;side[x['stm']]+=1
n=counts['train'];b=256;steps=n//b
o={'status':'TECHNICAL_READ_ONLY_KNOWN_LISTS_ONLY_NO_TRAIN_OR_PACK','training_authorized':False,'staged_master_sha256':sha(M),'matched_sha256':sha(f),'source_rows':len(rows),'known_excluded':len(excluded),'excluded':excluded,'hypothetical_strict_split_after_known_lists_only':dict(counts),'phase':dict(phase),'side':dict(side),'hypothetical_batch256_full_steps':steps,'hypothetical_batch256_full_visits':steps*b,'hypothetical_checkpoints':[max(1,(steps+3)//4),max(1,(steps+1)//2),steps],'note':'This is an upper bound after currently mounted known lists only. Latest actual external/Claude/local/crosscloud receipts and upload authorizations missing, actual strict gate may further reduce counts. No source/label changes, no BTDATA or actual training.'}
out=P/'DEEP-STAGED-KNOWN-ONLY-PREFLIGHT-20261225.json';out.write_text(json.dumps(o,indent=2));print(sha(out),json.dumps(o))
