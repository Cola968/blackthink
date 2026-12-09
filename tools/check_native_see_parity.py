import json,subprocess,sys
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
    s=subprocess.check_output([exe,"--eval-file",sys.argv[3],"--nodes","4000","--fast-nodes","400","--hash","16","--random-plies","8","--max-plies","300","--sample-every","3"],input=data,text=True)
    records=[json.loads(line) for line in s.splitlines()]
    assert len(records)==len(openings)
    for rec in records:
        for key in ["game_seconds","seconds_fast","seconds_sampled"]:del rec["stats"][key]
    return records
a,b=run(sys.argv[1]),run(sys.argv[2])
assert a==b, "moves, samples or non-timing statistics differ"
print(f"games={len(a)} plies={sum(len(r['moves']) for r in a)} samples={sum(len(r['samples']) for r in a)} exact_non_timing_parity=true")
