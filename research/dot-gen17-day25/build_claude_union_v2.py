"""Actual-byte union of known frozen Claude path lists. Never emits a passed training gate."""
from pathlib import Path
import numpy as np,hashlib,json
P=Path(__file__).resolve().parent
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
pins={
 '../claude-exclusions/union.u64': (213946,'81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453'),
 'claude-20261225/gen13-calibration-games.u64':(106075,'d4c901213b15bd7570b2df2f80155096a9fa0f142c28d11bb818080125eab030'),
 'claude-20261225/maxb-games.u64':(157835,'49c37f0268290ed31aa522c9b3ead78f0356f1bbcf3790974c1c42941db30e6b'),
 'claude-20261225/gen17-screen-games.u64':(3118568,'3c9d97ed671e52fd9df84a92cdab69ce5b6a7aa55ad7c616ae90ecb9557cf716')}
arrays=[]
for name,(n,h) in pins.items():
 p=(P/name).resolve();assert sha(p)==h
 a=np.fromfile(p,'<u8');assert len(a)==n and np.all(a[1:]>a[:-1]); arrays.append(a)
union=np.unique(np.concatenate(arrays))
out=P/'claude-known-union-v2.u64';assert not out.exists();union.astype('<u8').tofile(out)
q={'schema':'GEN17_CLAUDE_AVAILABLE_PATH_DIGESTS_V2','status':'PARTIAL_RECEIPT_ONLY','file':out.name,'sha256':sha(out),'count':len(union),'sources':[{'file':name,'sha256':h,'count':n}for name,(n,h)in pins.items()],'new_union_count':len(np.unique(np.concatenate(arrays[1:]))),'old_union_count':len(arrays[0]),'coverage':{'all_four_available_digest_files_sha_verified':True,'raw_PGN_PV_replay_verified_locally':False,'screen_game_count_discrepancy_open':True,'maxb_four_paths_missing':True},'all_accessible_claude_played_opening_and_legal_pv_paths_covered':False,'completed_frozen_paths':False,'research_only':True,'training_authorized':False,'release_approved':False,'notes':'Do not use as passing V9 gate; current bytes included exactly, missing coverage remains explicit.'}
f=P/'CLAUDE-AVAILABLE-EXCLUSION-RECEIPT-V2.json';f.write_text(json.dumps(q,indent=2));print(json.dumps(q,indent=2));print('receipt SHA',sha(f))
