"""Final aggregate only after all 49 pinned original scopes complete."""
import json
from audit_full import frozen,here,checked,aggregate
m=json.loads((here/'full-manifest.json').read_text());assert m==json.loads(json.dumps(frozen()))
assert all(checked(s) is not None for s in m['sources']),'incomplete original scope inventory; no final hold set'
r=aggregate(m)
assert r['status']=='COMPLETE' and r['scope_count']==49 and r['games']==67340 and r['admitted']==2744065
print(json.dumps(r,indent=2))
