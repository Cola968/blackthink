#!/usr/bin/env python3
"""Morning report of the N3 overnight pipeline: collects whatever exists (also after a failure) and writes one compact Markdown file.

  n3_morning_report.py --out N3_MORNING_REPORT.md
Reads /home/user/nnue-data/n3 (gen log, sanity/QC json, mix manifest, training metrics, export report, sprt logs). Invents nothing: a missing item says so.
"""
import argparse
import json
import re
import time
from pathlib import Path

S = Path("/home/user/nnue-data/n3")
ST = S / "overnight.state"
R = S / "results"


def jl(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return None


def tail(p, n):
    try:
        return Path(p).read_text(errors="replace").splitlines()[-n:]
    except Exception:
        return []


def sprt_line(name):
    p = R / f"{name}.txt"
    if not p.exists():
        return f"| {name} | not run | | | |"
    lines = p.read_text(errors="replace").splitlines()
    verdict = next((l for l in reversed(lines) if l.startswith("verdict:")), None)
    elo = next((l for l in reversed(lines) if re.search(r"Elo [+-]\d", l)), "")
    m = re.search(r"Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]", elo)
    pairs = re.search(r"(\d+) pairs", elo)
    e = f"{m.group(1)} [{m.group(2)}, {m.group(3)}]" if m else "n/a"
    return f"| {name} | {verdict.split('wall')[0].strip() if verdict else 'unfinished'} | {e} | {pairs.group(1) if pairs else '?'} | {elo.strip()[:110]} |"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    o = ["# N3 morning report", "", f"Written {time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime())} by `tools/n3_overnight.sh` (step markers in `{ST}`).", ""]
    failed = (ST / "FAILED").read_text().strip() if (ST / "FAILED").exists() else None
    done = sorted(p.stem for p in ST.glob("*.done")) if ST.exists() else []
    o += ["## Status", f"- finished steps: {', '.join(done) or 'none'}", f"- failure: {failed or 'none recorded'}", ""]
    g = tail(S / "gen_N3.log", 3)
    o += ["## 1. Generation", "```", *[l[:200] for l in g], "```", ""]
    san = jl(S / "sanity_pack.json")
    o += ["## 2. Data check (new pack, N2 teacher)"]
    if san:
        o += [f"- ok: **{san['ok']}**, problems: {san['problems'] or 'none'}"]
        for sp, s in san["splits"].items():
            o += [f"- {sp}: {s['rows']:,} rows, black to move {s['black_to_move_fraction']:.3f}, |cp|>500 {s['score_abs_gt500']:.3f}, |cp|>900 {s['score_abs_gt900']:.3f}, "
                  f"invalid boards {s['invalid_sampled']}/{s['sampled']}, unknown results {s['unknown_result_fraction']:.4f}"]
    else:
        o += ["- not run"]
    for tag, f in (("pack QC (D1-D6)", "dataqc.md"), ("mix QC (D1-D6)", "dataqc_mix.md")):
        t = tail(S / f, 400)
        gl = [l for l in t if l.startswith("gates:") or l.startswith("**all gates")]
        o += [f"- {tag}: " + (" ".join(x[:300] for x in gl) if gl else "not run")]
    mm = jl(S / "mix" / "manifest.json")
    if mm:
        o += [f"- mix rows: {json.dumps(mm.get('rows', mm.get('counts', '?')))[:300]}"]
    o += [""]
    pr = jl(R / "probe.json")
    o += ["## 3. Training (CPU, base recipe = N2's: warm start, QAT, H128, lr 1e-4 cosine, wd 0.1, batch 16384, lambda 0, seed 2; NOT ablated)"]
    if pr:
        o += [f"- CPU probe: {pr['seconds_per_step']:.3f} s/step, {pr['steps_per_epoch']} steps/epoch, estimate {json.dumps({k: round(v) for k, v in pr['est_seconds'].items()})} s, chosen epochs **{pr['epochs']}** (budget {pr['budget_s']} s)"]
    m = S / "train" / "N3-base" / "metrics.jsonl"
    if m.exists():
        rows = [json.loads(l) for l in m.read_text().splitlines() if l.strip()]
        vals = [r for r in rows if "val_loss" in r]
        if vals:
            best = min(vals, key=lambda r: r["val_loss"])
            o += [f"- epochs validated: {len(vals)}; best epoch {best['epoch']} val_loss {best['val_loss']:.6f}; last epoch {vals[-1]['epoch']} val_loss {vals[-1]['val_loss']:.6f}"]
            o += ["", "| epoch | val_loss |", "|---|---|"] + [f"| {r['epoch']} | {r['val_loss']:.6f} |" for r in vals[:: max(1, len(vals) // 12)]]
        tr = [r for r in rows if "train_loss" in r]
        if tr:
            o += [f"- last train_loss {tr[-1]['train_loss']:.6f} (epoch {tr[-1]['epoch']}), elapsed {tr[-1].get('elapsed_s', '?')} s"]
    else:
        o += ["- no training metrics"]
    ex = jl(S / "N3-base.export.json")
    if ex:
        o += ["", f"- exported net `{S / 'N3-base.bnn'}` SHA-256 `{ex.get('file_sha256')}`", f"- integer val_score_mse (mix validation): {ex.get('integer_val_score_mse')}, FID max |cp|: {ex.get('fidelity_export_grid', {}).get('max_abs_cp')}, engine mismatches: {ex.get('engine_cross_check', {}).get('mismatches')}"]
    o += [""]
    o += ["## 4. N3 vs N2 (same binary, EvalFile differs; SPRT H0 0 / H1 +10, alpha=beta=0.05; Elo = relative, 95 % CI)", "", "| test | verdict | Elo [95 % CI] | pairs | last line |", "|---|---|---|---|---|"]
    for n in ("N3_vs_N2_nodes5000", "N3_vs_N2_3p0.03", "N3_vs_N2_10p0.1", "N3_vs_N2_nodes2000", "N3_vs_N2_3p0.03_confirmset", "N3_vs_seeq_3p0.03"):
        o.append(sprt_line(n))
    o += ["", "N3 counts as better only if 3+0.03 and 10+0.1 both accept H1 (or lower bound > 0 at >= 100 pairs) and fixed-node is not negative (N3-PLAN section 6). Nothing is adopted automatically.", ""]
    o += ["## 5. Files", f"- data: `{S / 'data/N3'}` (raw games), `{S / 'set'}` (export), `{S / 'pack'}`, `{S / 'mix'}` (training pack)",
          f"- training run: `{S / 'train/N3-base'}` (checkpoint.pt, best.pt, metrics.jsonl); net `{S / 'N3-base.bnn'}`", f"- logs: `{S / 'overnight.log'}`, `{R}`",
          "- branch `n3-overnight-results`: report, script, small logs/configs only", ""]
    o += ["## 6. Recommendation", "- (filled from the facts above; see below)"]
    rec = []
    if failed:
        rec.append(f"Pipeline stopped at `{failed}`: read the last 30 lines of `overnight.log`, fix, rerun `setsid nohup /home/user/nnue-data/overnight_n3.sh >/dev/null 2>&1 &` (restart-safe).")
    if pr and pr["epochs"] == 0:
        rec.append("CPU training would take > 6 h: train on the RTX 4070 with `docs/V0.5/N3-GPU-RUN.md` (pack from `mix`, split with `tools/n3_pack_split.py`), only with the owner's go-ahead.")
    if (R / "N3_vs_N2_3p0.03.txt").exists():
        v = [l for l in (R / "N3_vs_N2_3p0.03.txt").read_text().splitlines() if l.startswith("verdict:")]
        rec.append(f"3+0.03 verdict: {v[-1].split('wall')[0].strip() if v else 'unfinished'} (see table).")
    if not rec:
        rec.append("Pipeline did not reach the games yet; see status.")
    o = o[:-1] + [f"- {x}" for x in rec]
    a.out.write_text("\n".join(o) + "\n")
    print(f"report written: {a.out}")


if __name__ == "__main__":
    main()
