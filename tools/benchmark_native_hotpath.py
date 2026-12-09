import json,subprocess,sys,time,os,statistics,random
if hasattr(os,'sched_setaffinity'): os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
assert len(sys.argv)==4, "usage: check_native_parity.py BASE_NATIVE CANDIDATE_NATIVE NET"
openings=[
"e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6",
"d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7",
"e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6",
"d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6",
"c2c4 e7e5 b1c3 g8f6 g2g3 d7d5 c4d5 f6d5",
"g1f3 d7d5 g2g3 g8f6 f1g2 g7g6 e1g1 f8g7",
"e2e4 e7e6 d2d4 d7d5 b1c3 g8f6 e4e5 f6d7",
"e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6",
]
data="".join(f"{i} {op}\n" for i,op in enumerate(openings))
def run(exe):
    start=time.perf_counter()
    s=subprocess.check_output([exe,"--eval-file",sys.argv[3],"--nodes","4000","--fast-nodes","400","--hash","16","--random-plies","8","--max-plies","300","--sample-every","3"],input=data,text=True)
    elapsed=time.perf_counter()-start
    records=[json.loads(line) for line in s.splitlines()]
    assert len(records)==len(openings)
    for rec in records:
        for key in ["game_seconds","seconds_fast","seconds_sampled"]:del rec["stats"][key]
    return records,elapsed
results={"base":[],"candidate":[]}
ref=None
rng=random.Random(741)
for repeat in range(3):
    variants=[("base",sys.argv[1]),("candidate",sys.argv[2])]
    rng.shuffle(variants)
    for name,exe in variants:
        data_rows,elapsed=run(exe)
        if ref is None: ref=data_rows
        assert data_rows==ref, "moves, samples or non-timing statistics differ"
        results[name].append(elapsed)
        print(name,elapsed,flush=True)
summary={"games_per_run":len(ref),"plies":sum(len(r["moves"]) for r in ref),"samples":sum(len(r["samples"]) for r in ref),"exact_non_timing_parity":True,"times_s":results,"speedup":statistics.median(results["base"])/statistics.median(results["candidate"])}
print(json.dumps(summary,indent=2))
open("native-throughput.json","w").write(json.dumps(summary,indent=2)+"\n")
