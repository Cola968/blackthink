"""Versioned gate, source and underlying immutable authorization validation."""
import json,re
from pathlib import Path
from verify_night_selfplay import sha,require
D=Path(__file__).resolve().parent
SOURCES=("gate_v2.py","produce_v2.py","controller_v2.py","produce_claimsafe.py","verify_claimsafe.py","claim_core.py","../produce_night_selfplay.py","../verify_night_selfplay.py","../run_quarantine_op3700.py")
def gate_load(gate,expected,scope):
 gate=Path(gate).resolve();require(sha(gate)==expected,'v2 gate hash mismatch')
 c=json.loads(gate.read_text());require(c["schema"]=="RAM72_G3_CLAIMSAFE_GATE_V2" and c["scope"]==scope and c["quarantine_only"] is True and c["p0_pass"] is False,'invalid V2 scope')
 require(set(c["sources"])==set(SOURCES),'source inventory mismatch')
 for s in SOURCES:require(sha(D/s)==c["sources"][s],'source hash mismatch '+s)
 parent=gate.parent
 def checked(k):
  q=(parent/c[k]["path"]).resolve();require(q.is_relative_to(parent),'artifact path escape')
  require(sha(q)==c[k]["sha256"],'artifact hash mismatch '+k);return q
 original=checked("base_gate")
 b=json.loads(original.read_text())
 for k in ("engine","network","p0_receipt","known_exact_exclusion","known_abc_digests","known_all_digests","owner_release","quarantine_owner_message","continuation_owner_message","quarantine_production_approved","own_only"):
  require(c[k]==b[k],"base authority/artifact mismatch "+k)
 require(b["schema"]=="RAM72_G3_NIGHT_PRODUCTION_GATE_V1" and b["owner_release"]=="Sentinel_9009e17de000819198a0c555cf370384" and b["quarantine_owner_message"]=="Sentinel_8d216818f8688191b4c054fb28a75653" and b["continuation_owner_message"]=="Sentinel_30eb04b21e848191b967ce84fe02272b" and b["own_only"] is True and b["quarantine_only"] is True and b["quarantine_production_approved"] is True and b["p0_pass"] is False,'base authority mismatch')
 for k in ("engine","network","p0_receipt","known_exact_exclusion","known_abc_digests","known_all_digests"):checked(k)
 require(c["network"]["sha256"].startswith("73fa6381fed50374"),"not G3E04")
 return c,checked
