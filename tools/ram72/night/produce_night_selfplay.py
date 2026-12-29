"""One-worker UCI producer. Only launch after verified P0 receipt + actual release.
Own chess trajectories start at standard position, then a deterministic random legal
prefix; every searched move has 10k or 20k budget. Separate independent seed ranges.
Complete retained legal game traces only; rejected attempts separately inventoried.
No actual model is built/loaded by importing this module.
"""
import argparse, datetime, hashlib, json, os, random, re, time
from pathlib import Path
import chess, chess.engine
import numpy as np
from verify_night_selfplay import sha, require, phase, game_rows, DEPTHS, orbit

def prefix_moves(seed):
    rng=random.Random(seed); b=chess.Board(); result=[]
    for _ in range(rng.randint(8,16)):
        if b.is_game_over(claim_draw=False): return None
        # Reject checks/captures only as soft prefix preference; still diverse.
        legal=sorted(b.legal_moves,key=lambda m:m.uci())
        quiet=[m for m in legal if not b.is_capture(m) and not b.gives_check(m)]
        move=rng.choice(quiet if quiet and rng.random()<.75 else legal)
        result.append(move.uci()); b.push(move)
    return result if not b.is_game_over(claim_draw=False) else None

def telemetry(info, best, budget):
    msg=info.get("string","")
    m=re.fullmatch(r"ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)",msg)
    require(m is not None,"missing instrumented UCI receipt")
    n,cp,depth,completed,played,hidden=m.groups()
    n,cp,depth,hidden=map(int,(n,cp,depth,hidden))
    require(hidden==768,"NNUE H768 not loaded; reject classical fallback")
    require(played==best.uci() and 0<n<=budget+max(64,budget//100),"bad instrumented UCI receipt")
    return n,cp,depth,completed==played

def digest_hit(b,digests):
    x=np.uint64(int.from_bytes(hashlib.sha256(orbit(b)).digest()[:8],"little"))
    i=int(np.searchsorted(digests,x))
    return i<len(digests) and digests[i]==x

def generate(engine, seed,gid,budget,deadline,digests):
    prefix=prefix_moves(seed)
    if prefix is None: return None,0,"terminal prefix"
    b=chess.Board(); moves=[]; actual=0
    for m in prefix:b.push_uci(m)
    rng=random.Random(seed^0x9E3779B97F4A7C15)
    for _ in range(400):
        if time.monotonic()>=deadline: return None,actual,"deadline"
        if b.is_game_over(claim_draw=False): break
        r=engine.play(b,chess.engine.Limit(nodes=budget),game=gid,info=chess.engine.INFO_ALL)
        move=r.move; require(move is not None and move in b.legal_moves,"invalid bestmove")
        n,cp,depth,aligned=telemetry(r.info,move,budget);actual+=n
        # The frozen candidate may play a newer move with a previous score
        # on iteration abort; preserve actual move but never train its label.
        quiet=not b.is_check() and not b.is_capture(move) and move.promotion is None and b.halfmove_clock<80
        ph=phase(b)
        sel=(quiet and aligned and depth>0 and abs(cp)<4000 and n>=budget and ph in ("mid","end")
             and (ph=="end" or rng.random()<.55)
             and (abs(cp)<=1000 or rng.random()<.3))
        blocked=bool(sel and digest_hit(b,digests))
        moves.append(dict(uci=move.uci(),cp=cp if abs(cp)<31999 else None,nodes=n,sel=bool(sel and not blocked),protected_rejected=blocked,completed_depth=depth,aligned=aligned)); b.push(move)
    outcome=b.outcome(claim_draw=False)
    if outcome is None: return None,actual,"unresolved"
    g=dict(budget=budget,game_id=gid,seed=seed,prefix=prefix,search=moves,result=outcome.result())
    game_rows(g)
    return g,actual,"terminal"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--gate",required=True);p.add_argument("--gate-sha256",required=True);p.add_argument("--run-dir",required=True)
    p.add_argument("--budget",type=int,choices=DEPTHS,required=True);p.add_argument("--seed-base",type=int,required=True);p.add_argument("--game-id-base",type=int,required=True)
    p.add_argument("--attempts",type=int,required=True);p.add_argument("--seconds",type=int,required=True)
    a=p.parse_args(); gate=Path(a.gate).resolve(); require(sha(gate)==a.gate_sha256,"gate hash mismatch"); cfg=json.loads(gate.read_text())
    require(cfg["schema"]=="RAM72_G3_NIGHT_PRODUCTION_GATE_V1" and cfg["owner_release"]=="Sentinel_9009e17de000819198a0c555cf370384" and cfg["own_only"] is True,"gate not approved")
    quarantine=cfg.get("quarantine_only") is True
    if quarantine:
        require(cfg.get("p0_pass") is False and cfg.get("quarantine_production_approved") is True and re.fullmatch(r"Sentinel_[0-9a-f]+",cfg.get("quarantine_owner_message","")) and cfg["quarantine_owner_message"]!=cfg["owner_release"],"no separate owner quarantine approval")
    else:require(cfg["p0_pass"] is True,"P0 not complete")
    def checked(k):
        q=(gate.parent/cfg[k]["path"]).resolve(); require(q.is_relative_to(gate.parent),"artifact path escape")
        require(sha(q)==cfg[k]["sha256"],"artifact hash mismatch "+k);return q
    exe=checked("engine"); net=checked("network"); checked("p0_receipt")
    if quarantine: checked("known_exact_exclusion");checked("known_abc_digests"); digest_path=checked("known_all_digests")
    else: checked("full_checkpoint"); checked("complete_exclusion"); digest_path=checked("known_all_digests")
    require(digest_path.stat().st_size>0 and digest_path.stat().st_size%8==0,"invalid digest union")
    digests=np.memmap(digest_path,dtype="<u8",mode="r")
    require(cfg["network"]["sha256"].startswith("73fa6381fed50374"),"not G3-E04")
    require(0<a.attempts<=10000 and 0<a.seconds<=1800 and 0<=a.game_id_base and a.game_id_base+a.attempts<2**32,"bounded shard required")
    out=Path(a.run_dir);out.mkdir(exist_ok=False)
    started=time.monotonic(); deadline=started+a.seconds; cpu0=os.times().children_user+os.times().children_system
    records=0; nodes=0; games=0; attempts=0; protected_rejected=0; misaligned=0
    try:
        with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as eng:
            require("EvalFile" in eng.options and "Threads" in eng.options and "Hash" in eng.options,"required UCI options missing")
            eng.configure({"EvalFile":str(net),"Threads":1,"Hash":64})
            for i in range(a.attempts):
                if time.monotonic()>=deadline:break
                g,n,reason=generate(eng,a.seed_base+i,a.game_id_base+i,a.budget,deadline,digests)
                attempts+=1;nodes+=n
                if g:
                    games+=1; records+=sum(m["sel"] for m in g["search"]); protected_rejected+=sum(m["protected_rejected"] for m in g["search"]); misaligned+=sum(not m["aligned"] for m in g["search"])
                    with (out/"games.jsonl").open("a") as f:f.write(json.dumps(g,separators=(",",":"))+"\n"); f.flush(); os.fsync(f.fileno())
                with (out/"attempts.jsonl").open("a") as f:
                    f.write(json.dumps(dict(gid=a.game_id_base+i,seed=a.seed_base+i,nodes=n,reason=reason))+"\n");f.flush();os.fsync(f.fileno())
    finally:
        wall=time.monotonic()-started; child=os.times().children_user+os.times().children_system-cpu0
        (out/"receipt.json").write_text(json.dumps(dict(gate_sha256=a.gate_sha256,budget=a.budget,attempts=attempts,terminal_games=games,candidates=records,native_nodes=nodes,protected_rejected=protected_rejected,misaligned=misaligned,wall_seconds=wall,child_cpu_seconds=child,source_sha256=sha(__file__),status="PRODUCED_QUARANTINE_ONLY",ledger_sha256=sha(out/"games.jsonl") if (out/"games.jsonl").exists() else None),indent=2)+"\n")
if __name__=="__main__": main()
