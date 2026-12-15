import json,sys,chess,chess.engine
sf=sys.argv[1]; inp=sys.argv[2]; out=sys.argv[3]
e=chess.engine.SimpleEngine.popen_uci(sf); e.configure({"Threads":1,"Hash":128})
print(e.id.get("name"))
res=[]
for l in open(inp):
    r=json.loads(l); b=chess.Board(r["fen"]); mv=chess.Move.from_uci(r["move"])
    assert mv in b.legal_moves
    # forced-move score (searchmoves) and unrestricted score, same 500k budget, fresh hash
    e.protocol.send_line("ucinewgame") if False else None
    i1=e.analyse(b,chess.engine.Limit(nodes=500000),root_moves=[mv])
    s1=i1["score"].pov(b.turn); 
    i0=e.analyse(b,chess.engine.Limit(nodes=500000))
    s0=i0["score"].pov(b.turn); best=i0["pv"][0].uci()
    def cp(s): return s.score(mate_score=100000)
    r.update(move_cp=cp(s1),move_score=str(s1),free_cp=cp(s0),free_best=best,free_score=str(s0))
    r["loss_vs_official_ref"]=r["reference_cp"]-cp(s1)
    r["gross_official_rule"]=bool(r["reference_cp"]>=-150 and r["reference_cp"]-cp(s1)>=150)
    res.append(r); print(r["idx"],r["move"],"cp",cp(s1),"ref",r["reference_cp"],"free",best,cp(s0),"gross" if r["gross_official_rule"] else "ok",flush=True)
open(out,"w").write("\n".join(json.dumps(x) for x in res)+"\n"); e.quit()
