import json,subprocess,sys,threading,queue,time
exe=sys.argv[1]; net=sys.argv[2]; judged=sys.argv[3]
rows=[json.loads(l) for l in open(judged)]
cases={}
for r in rows:
    c=cases.setdefault(r["idx"],{"fen":r["fen"],"ref":r["reference_cp"],"good":set(),"bad":set()})
    (c["bad"] if r["gross_official_rule"] else c["good"]).add(r["move"])
    if r["free_cp"]>=r["reference_cp"]-100: c["good"].add(r["free_best"])
def run(fen,go,opts=()):
    cmds=["uci","setoption name EvalFile value "+net,"setoption name Hash value 128","setoption name Move Overhead value 0"]+["setoption name "+o for o in opts]+["isready","position fen "+fen,go]
    pr=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    q=queue.Queue(); threading.Thread(target=lambda:[q.put(l.rstrip()) for l in pr.stdout]+[q.put(None)],daemon=True).start()
    pr.stdin.write("\n".join(cmds)+"\n"); pr.stdin.flush()
    lines=[]; t0=time.time()
    while time.time()-t0<180:
        try: l=q.get(timeout=1)
        except queue.Empty: continue
        if l is None: break
        lines.append(l)
        if l.startswith("bestmove"): break
    try: pr.stdin.write("quit\n"); pr.stdin.flush(); pr.wait(5)
    except Exception: pr.kill()
    inf=[l for l in lines if l.startswith("info depth") and " pv " in l]
    bm=lines[-1].split()[1]
    t=inf[-1].split() if inf else []
    sc=" ".join(t[t.index("score")+1:t.index("score")+3]) if t else "?"
    return bm,sc,(t[t.index("depth")+1] if t else "?")
ABL=[("noLMR","DiagNoLMR value 1"),("noTTcut","DiagNoTTCut value 1"),("RFPoff","RFPDepth value 0"),("Futoff","Futility value 0"),("SEEoff","SEEPrune value 0"),("noNMP","DiagNoNMP value 1")]
for idx,c in sorted(cases.items()):
    print("## %s ref %s good %s gross %s"%(idx,c["ref"],sorted(c["good"]),sorted(c["bad"])))
    for n in (25000,100000,500000,2000000):
        print("  free",n,*run(c["fen"],"go nodes %d"%n),flush=True)
    for g in sorted(c["good"]):
        print("  only",g,"25k",*run(c["fen"],"go nodes 25000 searchmoves "+g),"| 500k",*run(c["fen"],"go nodes 500000 searchmoves "+g),flush=True)
    print("  ablate@25k:",{k:run(c["fen"],"go nodes 25000",[o])[0:2] for k,o in ABL},flush=True)
