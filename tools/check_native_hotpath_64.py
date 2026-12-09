"""Compare complete native records, ignoring only timing, on the 64-opening set."""
import json, subprocess, sys
from pathlib import Path
assert len(sys.argv)==5, "usage: BASE CANDIDATE NET OPENINGS"
opts=["--eval-file",sys.argv[3],"--nodes","4000","--fast-nodes","400",
      "--hash","16","--random-plies","8","--max-plies","300","--sample-every","3"]
openings=Path(sys.argv[4]).read_text()
def run(exe):
    rows=[json.loads(line) for line in subprocess.check_output([exe,*opts],input=openings,text=True).splitlines()]
    for row in rows:
        for key in ["game_seconds","seconds_fast","seconds_sampled"]: del row["stats"][key]
    return rows
a,b=run(sys.argv[1]),run(sys.argv[2])
assert len(a)==64 and a==b
print(json.dumps({"games":len(a),"plies":sum(len(r['moves']) for r in a),
                  "samples":sum(len(r['samples']) for r in a),
                  "exact_non_timing_parity":True},indent=2))
