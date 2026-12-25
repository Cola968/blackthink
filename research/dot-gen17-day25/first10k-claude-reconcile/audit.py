"""Read-only first10k exact source discrepancy reconciliation. No pack or training authorization."""
import collections,hashlib,json,pathlib,struct,numpy as np,chess
P=pathlib.Path(__file__).resolve().parent;D=P.parent;S=D.parent;B=S.parent;F=S/'cloud-filtered-a9957752/first10k.jsonl';sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest();assert sha(F)=='70f3b773aecc3ca97b4de2afaf54308836d40b117b8b4e60f8ec4f761c985d59';src=B/'gen17-quality/Blackthink-GEN17-NearEqual-first10k-quarantine-20261224/retained.jsonl';assert sha(src)==sha(F)
rows=[json.loads(l) for l in F.open()];assert len(rows)==10000 and collections.Counter(r['split'] for r in rows)=={'train_candidate':7848,'devval':2152}
def canon(b):
 c=[]
 p=b.piece_map()
 for mask,swap in ((0,False),(56,True),(7,False),(63,True)):
  t=sorted((s^mask,p.piece_type-1+6*int((not p.color)^swap)) for s,p in p.items());n=[v for s,v in t]+[0]*(32-len(t));c.append(struct.pack('<Q',sum(1<<s for s,v in t))+bytes(n[i]|n[i+1]<<4 for i in range(0,32,2))+bytes([int((not b.turn)^swap)]))
 return hashlib.sha256(min(c)).digest()
keys=[]
for r in rows:
 b=chess.Board(r['fen']);assert b.is_valid();h=canon(b);assert h.hex()==r['network_symmetry_sha256'];keys.append(h)
assert len(set(keys))==10000
x=np.array([int.from_bytes(h[:8],'little') for h in keys],'<u8');inputs={'old':(D/'claude-known-union-v2.u64','9c5ac10c78124952324cdd150fbb990ea470d57193ac7e2d84917e1d7d3d9108'),'depth':(D/'claude-0932/depth-games.u64','759f6b29afdb7736bc5221ad312f23e84faebe10a739d2a964c7d8de9989288b'),'earlier':(D/'claude-0932/earlier-session-games.u64','14f4aa641a0d2fa4c61d3571b908c33b0abfb2d8ce11e871b1194b86ec4b666c'),'all':(D/'claude-0932/available-claude-union-v3.u64','c085afd52dbfb58f1ba96f4b5783eff97cf60dab8aa18d2786450b99044c0949')}
flags={}
for name,(f,h) in inputs.items():
 assert sha(f)==h;u=np.fromfile(f,'<u8');assert np.all(u[1:]>u[:-1]);i=np.searchsorted(u,x);flags[name]=(i<len(u))&(u[np.minimum(i,len(u)-1)]==x)
assert np.array_equal(flags['all'],flags['old']|flags['depth']|flags['earlier']);
claude_hits=[{'index':i,'digest_u64_le_hex':keys[i][:8].hex(),'split':r['split'],'list_membership':[n for n in ('old','depth','earlier') if flags[n][i]]} for i,r in enumerate(rows) if flags['all'][i]]
stat=S/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(stat)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(stat.read_text().splitlines());sflag=np.array([h.hex() in st for h in keys]);histflags=[]
for fn,h in [('tierA-positions.u64','aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd'),('tierB-positions.u64','0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8')]:
 f=B/'kaggle-partial-holdout'/fn;assert sha(f)==h;u=np.fromfile(f,'<u8');i=np.searchsorted(u,x);histflags.append((i<len(u))&(u[np.minimum(i,len(u)-1)]==x))
comb=flags['all']|sflag|histflags[0]|histflags[1]
part=P/'FIRST10K-DIGESTS.u64';part.write_bytes(x.tobytes());bits=P/'FIRST10K-DEVVAL.bits';bits.write_bytes(np.packbits([r['split']=='devval' for r in rows],bitorder='little').tobytes());
report={'status':'TECHNICAL_READONLY_FIRST10K_RECONCILIATION_NO_TRAIN_OR_CHAMPION_AUTHORIZATION','training_authorized':False,'source_sha256':sha(F),'rows':10000,'canonical_full_sha_recomputed':10000,'unique_full_canonical':len(set(keys)),'source_split':dict(collections.Counter(r['split'] for r in rows)),'input_hashes':{n:h for n,(f,h) in inputs.items()},'counts':{n:{'total':int(z.sum()),'split':dict(collections.Counter(r['split'] for r,a in zip(rows,z) if a))} for n,z in {**flags,'all_without_depth':flags['old']|flags['earlier'],'all_without_earlier':flags['old']|flags['depth'],'static':sflag,'historical_A':histflags[0],'historical_B':histflags[1],'combined_known':comb}.items()},'remaining_before_other_missing_gates':len(rows)-int(comb.sum()),'claimed_Claude_75_difference_vs_observed':int(flags['all'].sum())-75,'observed_hit_rows':claude_hits,'ordered_digest_sha256':sha(part),'devval_bitmap_sha256':sha(bits),'note':'First10k is legacy 20k source quarantine, distinct from staged matched 9771 or realized 40k. No raw FEN/CP/game label shared; ordered digest and split bitmap for comparison only. Missing Kaggle actual digests, local sealed, crosscloud join, ongoing timed confirmation.'};(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps({k:v for k,v in report.items() if k!='observed_hit_rows'}),flush=True)
