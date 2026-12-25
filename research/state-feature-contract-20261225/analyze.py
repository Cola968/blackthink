import json,csv,hashlib,collections
from pathlib import Path
P=Path('.').resolve();A=P.parent/'state-aliasing'
def sha(f):return hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
assert sha(A/'FROZEN.jsonl')=='3965684cec82089594cddef895f8d162e4fb572a92ed8cf98d773097b1196074'
rows=[json.loads(l)for l in (A/'FROZEN.jsonl').open()];raw=list(csv.DictReader(P.joinpath('KEYS.tsv').open(),delimiter='\t'));assert len(rows)==len(raw)==71
groups=collections.defaultdict(collections.Counter)
for i,(r,z)in enumerate(zip(rows,raw)):
 assert int(z['id'])==i and int(z['probe_a'])==1 and int(z['hm_a'])==r['earlier_halfmove'] and int(z['hm_b'])==r['later_halfmove']
 key_equal=int(z['key_equal']);cross=int(z['probe_b'])
 assert key_equal==int(not r['rights_changed']and not r['legal_ep_changed'])
 hm=lambda v:0 if v<64 else v
 assert cross==int(bool(key_equal)and hm(int(z['hm_a']))==hm(int(z['hm_b'])))
 for g in ('all',r['group']):
  c=groups[g];c['pairs']+=1;c['position_key_equal']+=key_equal;c['tt_cross_context_hit']+=cross;c['different_halfmove_same_key']+=key_equal and z['hm_a']!=z['hm_b'];c['different_halfmove_cross_hit']+=cross and z['hm_a']!=z['hm_b']
r=dict(scope='actual original position and TT contract on true-state aliasing pairs; sentinel TT storage/probe only, not a bug assertion or search change',training_authorized=False,groups={k:dict(v)for k,v in groups.items()},key_receipt_sha256=sha(P/'KEYS.tsv'),architecture_conclusion='Castle and legal EP encoded in Position key (use legal rather than raw EP). Halfmove <64 pooled by TT and history absent; adding raw halfmove/repetition as NNUE static features must explicitly address cross-context cached eval/bounds/correction behavior. Do not silently change position repetition key; keep rule hash and separate context identity if later architecture experiments authorized.')
P.joinpath('REPORT.json').write_text(json.dumps(r,indent=2)+'\n');print(r)
