#!/usr/bin/env python3
"""Arm D relabelling (CPU only, no GPU): the same 415k training positions as arm B of the label-budget experiment, labelled by the FROZEN N4b-B1 net at 40k nodes.

Safety contract (owner's audit DATA02/DATA03), enforced BEFORE the first shard and written to armD/teacher-preflight.json:
  * the teacher is the frozen B1 net: file sha256 must equal B1_SHA, loaded through UCI `EvalFile` (engine answers 'info string EvalFile loaded: hidden 256'),
    `EvalMode nnue` is set explicitly, `Threads 1` is set when the engine has the option (the labelling engine is single-threaded by construction otherwise),
    the node limit is 40000 (the engine must stop within a small overshoot of it);
  * proof that the net really is B1, not a silent fallback: B1 and N4 must give different scores on probe positions;
  * pipeline parity: 100 arm-B positions relabelled with N4 through the same code path must reproduce the EXISTING arm-B labels exactly;
  * the engine is the one that produced the arm-B labels (candidate-v5, sha256 355ab337...), so the net is the only changed variable.
Resume manifest armD/resume-manifest.json holds teacher_engine_sha256 / teacher_network_sha256 / nodes / threads / eval mode / hash and one entry per finished
chunk (sha256 of the source chunk and of the label file). A resume with different teacher hashes aborts (SystemExit). After labelling: a 200-position raw-UCI
re-check of the finished labels, a log of the discarded mate positions (mate-discards.jsonl), the position-set intersection with arm B (must be identical), the pack
build (packA/packB with the N3/D1-D6 gates) and a checksum validation of the packs. Then it writes armD/READY and STOPS: no nnue_train.py, no CUDA.
Starts only after every time-based test chain has finished (gate6 'end search option SPRTs' and no sprt.py / fastchess process running)."""
import hashlib, json, os, random, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import n5_label_arms as la
from n4_teacher_pilot import _label_chunk
m = la.m
B1_SHA = "0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f"
N4_SHA = "f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"
ENGINE_SHA = "355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3"
NODES, HASH_MB, WORKERS, FRAC = 40_000, 16, 12, 415_000
PROBES = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
          "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP2BPPP/R1BQ1RK1 w - - 0 9",
          "2r3k1/pp3ppp/3q4/3p4/3P4/2P2Q2/PP3PPP/2R3K1 w - - 0 1", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"]
D = la.ROOT / "armD"; MAN = D / "resume-manifest.json"; LOG = la.ROOT / "chain-D.log"


def log(msg):
    la.ROOT.mkdir(exist_ok=True); line = f"{time.strftime('%H:%M:%S')} {msg}"; print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(line + "\n")


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Raw:
    """Raw UCI session (no python-chess), used for the independent checks."""
    def __init__(self, engine, net, threads_opt=True):
        self.p = subprocess.Popen([str(engine)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.send("uci"); self.options = []; self.lines = []
        for l in self.p.stdout:
            if l.startswith("option name "): self.options.append(l.split(" type ")[0][len("option name "):])
            if l.startswith("uciok"): break
        self.send(f"setoption name Hash value {HASH_MB}"); self.send(f"setoption name EvalFile value {net}"); self.send("setoption name EvalMode value nnue")
        self.threads_set = "Threads" in self.options
        if self.threads_set: self.send("setoption name Threads value 1")
        self.send("isready"); self.loaded = []
        for l in self.p.stdout:
            l = l.rstrip()
            if l.startswith("info string EvalFile loaded"): self.loaded.append(l)
            if l.startswith("readyok"): break
    def send(self, s): self.p.stdin.write(s + "\n"); self.p.stdin.flush()
    def label(self, fen, nodes=NODES):
        self.send("ucinewgame"); self.send("isready")
        for l in self.p.stdout:
            if l.startswith("readyok"): break
        self.send(f"position fen {fen}"); self.send(f"go nodes {nodes}"); last = None
        for l in self.p.stdout:
            l = l.rstrip()
            if l.startswith("info ") and " score " in l and " pv " in l: last = l
            if l.startswith("bestmove"): best = l.split()[1]; break
        t = last.split(); i = t.index("score"); kind, val = t[i + 1], int(t[i + 2])
        return {"score_cp": val if kind == "cp" else None, "mate": val if kind == "mate" else None, "bestmove": best,
                "nodes": int(t[t.index("nodes") + 1]), "bound": ("lowerbound" in t or "upperbound" in t)}
    def close(self):
        try: self.send("quit"); self.p.wait(timeout=20)
        except Exception: self.p.kill()


def preflight():
    f = D / "teacher-preflight.json"
    if sha(la.B1_NET) != B1_SHA: raise SystemExit("teacher net is not the frozen B1 (sha256 mismatch)")
    if sha(la.N4_NET) != N4_SHA: raise SystemExit("reference net is not the frozen N4 (sha256 mismatch)")
    if sha(m.ENGINE) != ENGINE_SHA: raise SystemExit("labelling engine differs from the engine that produced the arm-B labels")
    if f.exists():  # the hash checks above run on every start; the probe/parity part is not repeated
        cached = json.loads(f.read_text())
        if cached["teacher_network_sha256"] == B1_SHA and cached["teacher_engine_sha256"] == ENGINE_SHA and cached["nodes"] == NODES: return cached
    rep = {"teacher_network": str(la.B1_NET), "teacher_network_sha256": B1_SHA, "teacher_engine": str(m.ENGINE), "teacher_engine_sha256": ENGINE_SHA,
           "nodes": NODES, "hash_mb": HASH_MB, "eval_mode": "nnue", "node_limit_check": "last info nodes <= limit+2000 and 10x limit searches >= 2x more"}
    b1 = Raw(m.ENGINE, la.B1_NET); n4 = Raw(m.ENGINE, la.N4_NET)
    for tag, s in (("B1", b1), ("N4", n4)):
        if not any("EvalFile loaded" in x for x in s.loaded): raise SystemExit(f"{tag}: engine did not confirm 'EvalFile loaded'")
    rep["engine_options_has_Threads"] = b1.threads_set; rep["threads"] = 1
    rep["evalfile_loaded_line"] = b1.loaded[-1]
    rows = []; same = 0
    for fen in PROBES:
        a, b = b1.label(fen), n4.label(fen)
        if a["bound"] or b["bound"]: raise SystemExit("inexact probe result")
        big = b1.label(fen, NODES * 10)  # the last 'info' line is the last completed iteration, so check the limit by scaling: <= limit, and 10x limit searches clearly more
        if a["mate"] is None and (not (0.2 * NODES <= a["nodes"] <= NODES + 2000) or not (2 * a["nodes"] <= big["nodes"] <= NODES * 10 + 2000)):
            raise SystemExit(f"node limit not honoured: {a['nodes']} nodes for limit {NODES}, {big['nodes']} for {NODES * 10}")
        same += (a["score_cp"] == b["score_cp"] and a["mate"] == b["mate"]); rows.append({"fen": fen, "B1": a, "N4": b})
    b1.close(); n4.close()
    if same == len(PROBES): raise SystemExit("B1 and N4 give identical results on every probe: the net was not switched")
    rep["probes"] = rows; rep["probes_with_identical_score"] = same
    # pipeline parity on existing arm-B labels
    train, dv, old = la.load_pool(); sub = train[:FRAC]
    rng = random.Random(5); pick = rng.sample(sub, 100)
    with ProcessPoolExecutor(WORKERS) as pool:
        chunks = [(str(m.ENGINE), str(la.N4_NET), NODES, HASH_MB, pick[i::WORKERS]) for i in range(WORKERS)]
        got = {t["position_id"]: t for part in pool.map(_label_chunk, chunks) for t in part}
    diff = [pid for pid, t in got.items() if t != old[pid]]
    rep["parity_vs_arm_B_existing_labels"] = {"positions": len(got), "different": len(diff)}
    if diff: raise SystemExit(f"pipeline does not reproduce the existing arm-B labels ({len(diff)} of {len(got)} differ)")
    D.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(rep, indent=1)); log(f"preflight ok: {rep['probes_with_identical_score']}/{len(PROBES)} identical probes, parity {len(got)}/{len(got)}")
    return rep


def manifest(rep):
    if MAN.exists():
        man = json.loads(MAN.read_text())
        for k in ("teacher_engine_sha256", "teacher_network_sha256", "nodes"):
            if man[k] != rep[k]: raise SystemExit(f"resume manifest says {k}={man[k]} but the teacher is now {rep[k]}: refusing to mix label sources")
        return man
    man = {"teacher_engine_sha256": rep["teacher_engine_sha256"], "teacher_network_sha256": rep["teacher_network_sha256"], "nodes": NODES, "threads": 1,
           "eval_mode": "nnue", "hash_mb": HASH_MB, "workers": WORKERS, "chunk_size": la.CHUNK, "arm": "D", "chunks": {}}
    save(man); return man


def save(man):
    D.mkdir(parents=True, exist_ok=True); t = Path(str(MAN) + ".tmp"); t.write_text(json.dumps(man, indent=1, sort_keys=True)); os.replace(t, MAN)


def busy():
    # the powershell that runs this query must not count itself (its own command line contains the pattern)
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ? {$_.ProcessId -ne $PID -and $_.CommandLine -match 'tools.sprt\\.py|fastchess|n5_search_sprt|n5_q43_sprt|n5_chain2|n4_fast_gate'} | measure | % Count"],
                         capture_output=True, text=True).stdout.strip()
    return out not in ("0", "")


def wait_for_quiet(handover=None):
    """Normal start: the search chain ended by itself ('end search option SPRTs') and nothing of it runs. Documented early hand-over (--handover REASON): the gate6 chain log
    must carry the explicit marker 'CONTROLLED STOP (REASON)' written by the controlled stop, and no SPRT process may run. No success marker is ever faked."""
    g6 = la.NB / "gate6/chain.log"
    while True:
        txt = g6.read_text(encoding="utf-8", errors="replace") if g6.exists() else ""
        ok = ("end search option SPRTs" in txt) or (handover is not None and f"CONTROLLED STOP ({handover})" in txt)
        if ok and not busy(): break
        time.sleep(120 if handover is None else 15)
    log(f"hand-over accepted: {'explicit documented early stop ' + handover if handover else 'search chain finished regularly'}; no SPRT process running; start arm-D relabelling (CPU only)")


def label_stage(man):
    train, dv, old = la.load_pool(); sub = train[:FRAC]
    ids_B = {r["position_id"] for r in sub if r["position_id"] in old}
    d_ids = {r["position_id"] for r in sub}
    inter = {"positions_D": len(d_ids), "positions_B_with_existing_labels": len(ids_B), "intersection": len(d_ids & ids_B), "D_only": len(d_ids - ids_B), "B_only": len(ids_B - d_ids)}
    if inter["D_only"] or inter["B_only"]: raise SystemExit(f"arm D and arm B position sets differ: {inter}")
    man["position_intersection"] = inter; save(man); log(f"position sets identical: {inter}")
    (D / "S").mkdir(parents=True, exist_ok=True); (D / "L").mkdir(exist_ok=True); (D / "R").mkdir(exist_ok=True)
    mates = D / "mate-discards.jsonl"
    with ProcessPoolExecutor(WORKERS) as pool:
        for k in range(0, len(sub), la.CHUNK):
            name = f"s-{k // la.CHUNK:04d}.jsonl"; chunk = sub[k:k + la.CHUNK]
            s_text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in chunk)
            if not (D / "S" / name).exists(): (D / "S" / name).write_text(s_text, encoding="utf-8")
            if name in man["chunks"] and (D / "L" / name).exists():
                if sha(D / "L" / name) != man["chunks"][name]["labels_sha256"]: raise SystemExit(f"{name}: label file changed since the manifest entry")
                continue
            step = max(1, len(chunk) // (WORKERS * 4))
            jobs = [(str(m.ENGINE), str(la.B1_NET), NODES, HASH_MB, chunk[i:i + step]) for i in range(0, len(chunk), step)]
            t0 = time.monotonic(); labs = [x for part in pool.map(_label_chunk, jobs) for x in part]
            if [x["position_id"] for x in labs] != [r["position_id"] for r in chunk]: raise SystemExit(f"{name}: label order/ids differ from the source chunk")
            tgt = D / "L" / name; tmp = Path(str(tgt) + ".tmp")
            tmp.write_text("".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in labs), encoding="utf-8"); os.replace(tmp, tgt)
            nm = [x for x in labs if x["mate"] is not None]
            with mates.open("a", encoding="utf-8") as f:
                for x in nm: f.write(json.dumps({"chunk": name, "position_id": x["position_id"], "teacher_B1_mate": x["mate"], "arm_B_N4_label": {k2: old[x["position_id"]][k2] for k2 in ("score_cp", "mate")},
                                                 "action": "dropped from the pack (pack builder drops mate labels)"}) + "\n")
            man["chunks"][name] = {"rows": len(labs), "source_sha256": sha(D / "S" / name), "labels_sha256": sha(tgt), "mate_labels": len(nm)}; save(man)
            log(f"labelled {name}: {len(labs)} rows, {len(nm)} mate labels, {len(labs) / (time.monotonic() - t0):.0f} pos/s")
    # independent re-check of 200 finished labels with a fresh raw-UCI session
    rng = random.Random(9); allL = {}
    for p in sorted((D / "L").glob("s-*.jsonl")):
        for l in p.open(encoding="utf-8"): t = json.loads(l); allL[t["position_id"]] = t
    pos = {r["position_id"]: r["fen"] for r in sub}; pick = rng.sample(sorted(allL), 200); s = Raw(m.ENGINE, la.B1_NET); bad = []
    for pid in pick:
        r = s.label(pos[pid]); t = allL[pid]
        if (r["score_cp"], r["mate"], r["bestmove"], r["nodes"]) != (t["score_cp"], t["mate"], t["bestmove"], t["nodes"]): bad.append(pid)
    s.close(); man["recheck_200_raw_uci"] = {"checked": len(pick), "different": len(bad)}
    nm_all = sum(1 for t in allL.values() if t["mate"] is not None); mb = sum(1 for pid in allL if old[pid]["mate"] is not None)
    both = sum(1 for pid, t in allL.items() if t["mate"] is not None and old[pid]["mate"] is not None)
    man["mate_labels"] = {"B1_teacher": nm_all, "N4_teacher_arm_B": mb, "both": both, "B1_only": nm_all - both, "N4_only": mb - both}
    man["labelled"] = len(allL); save(man); log(f"labels done: {len(allL)} rows; re-check differences {len(bad)}/200; mates {man['mate_labels']}")
    if bad: raise SystemExit(f"{len(bad)} of 200 re-checked labels differ from a fresh raw-UCI session")


def pack_stage(man):
    if (D / "stage-pack.done.json").exists() and (D / "stage-qc.done.json").exists(): return
    m.OUT = D; m.LOG = D / "runner.log"
    m.N4_NET = la.B1_NET; m.NODES = NODES  # the pack manifest records the teacher through these globals: it must say B1
    m.stage_pack(); m.stage_qc()


def validate_packs(man):
    out = {}
    for arm in ("A", "B"):
        pk = D / f"pack{arm}"; mf = json.loads((pk / "manifest.json").read_text()); bad = []
        for f in mf["files"]:
            if sha(pk / f["file"]) != f["sha256"]: bad.append(f["file"])
        out[arm] = {"rows": mf["rows"], "files": len(mf["files"]), "sha256_mismatches": bad, "manifest_sha256": sha(pk / "manifest.json")}
        if arm == "B":
            te = mf["derived"]["teacher"]
            out[arm]["teacher_in_manifest"] = te
            if te is None or te["net_sha256"] != B1_SHA or te["engine_sha256"] != ENGINE_SHA or te["nodes"] != NODES:
                raise SystemExit(f"pack manifest teacher block does not match the verified B1 teacher: {te}")
        if bad: raise SystemExit(f"pack{arm}: checksum mismatch in {bad}")
    qc = json.loads((D / "stage-qc.done.json").read_text())
    if not qc.get("ok"): raise SystemExit("QC gates did not pass")
    out["qc"] = {"ok": qc["ok"], "A": qc["A"]["all_gates_pass"], "B": qc["B"]["all_gates_pass"]}
    man["packs"] = out; save(man); return out


if __name__ == "__main__":
    wait_for_quiet(sys.argv[sys.argv.index("--handover") + 1] if "--handover" in sys.argv else None)
    la.ROOT.mkdir(exist_ok=True); D.mkdir(parents=True, exist_ok=True)
    rep = preflight(); man = manifest(rep)
    label_stage(man); pack_stage(man); res = validate_packs(man)
    (D / "READY").write_text(json.dumps({"pack": str(D / "packB"), "train_rows": res["B"]["rows"]["train"], "teacher_network_sha256": B1_SHA, "gpu_training_started": False}, indent=1))
    log(f"READY: arm-D pack {D / 'packB'} ({res['B']['rows']['train']} train rows, checksums + QC ok). Stopped before nnue_train.py; no GPU job was started.")
