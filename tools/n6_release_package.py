#!/usr/bin/env python3
"""Reproducible Windows release-candidate package for the N6 (H512-25M) engine. Needs a released exclusive CPU slot (--cpu-released-confirmed).
Steps: (1) build blackthink.exe with the production recipe (clang++ -O3 -march=znver3 -mavx2 -flto -static, PGO trained with --train-net),
(2) copy the frozen net as blackthink.bnn next to the exe, (3) verify: UCI handshake transcript, default options, autoload == explicit
EvalFile (same bestmove/nodes/score/PV on 8 FENs at 25k nodes), parity against the productive reference exe (5f101e92...) with the same net
(eval + fixed-node search on the given suite), no output before the handshake, (4) write README/BUILD/SHA256SUMS/package-manifest.json and a zip.
It never submits, uploads, tags or merges anything; release_approved stays false in the manifest."""
import argparse, hashlib, json, subprocess as sp, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve(); ROOT = HERE.parents[1]; WORK = HERE.parents[2]
FENS = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "rnbq1rk1/pp2ppbp/3p1np1/2p5/2P5/2N2NP1/PP1PPPBP/R1BQ1RK1 w - - 0 8", "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
        "r2q1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9"]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require_clean_source(root):
    root = Path(root).resolve()
    commit = sp.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True, text=True)
    if commit.returncode or not commit.stdout.strip():
        raise SystemExit("source commit could not be resolved")
    status = sp.run(["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=root, capture_output=True, text=True)
    if status.returncode:
        raise SystemExit("source worktree status could not be verified")
    if status.stdout.strip():
        raise SystemExit("source worktree is dirty; build from a clean detached worktree")
    return commit.stdout.strip()


def _wait_or_kill(p, grace=10):
    """Wait for a UCI child; if it ignores quit, kill it and still reap it.

    Returns False when a kill was needed. Raises if the process cannot be reaped.
    """
    try:
        p.wait(timeout=grace)
        return True
    except sp.TimeoutExpired:
        try:
            p.kill()
        except OSError:
            # The child may have exited in the timeout/kill race; still reap it below.
            pass
        try:
            p.wait(timeout=grace)
        except sp.TimeoutExpired as exc:
            raise RuntimeError("UCI child could not be reaped after kill") from exc
        return False


def _send_quit(p, commands):
    try:
        p.stdin.write(commands)
        p.stdin.flush()
    except (BrokenPipeError, OSError, ValueError):
        # The child may already have exited; wait/reap below is authoritative.
        pass


def _write_commands_or_reap(p, cmds):
    try:
        for command in cmds:
            p.stdin.write(command + "\n")
        p.stdin.flush()
    except (BrokenPipeError, OSError, ValueError) as exc:
        _send_quit(p, "stop\nquit\n")
        _wait_or_kill(p)
        raise RuntimeError("UCI child exited while receiving commands") from exc


def uci(exe, cmds, cwd=None, timeout=180):
    """Require the UCI terminal response before graceful quit and reaping."""
    import queue, threading, time
    p = sp.Popen([str(exe)], stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1, cwd=cwd)
    q = queue.Queue(); threading.Thread(target=lambda: [q.put(l.rstrip("\n")) for l in p.stdout] + [q.put(None)], daemon=True).start()
    _write_commands_or_reap(p, cmds)
    want = "bestmove" if any(c.startswith("go") for c in cmds) else ("readyok" if "isready" in cmds else "uciok")
    out = []; t0 = time.time(); terminal_seen = False
    while time.time() - t0 < timeout:
        try: l = q.get(timeout=1)
        except queue.Empty: continue
        if l is None: break
        out.append(l)
        if l.startswith(want):
            terminal_seen = True
            break
    if not terminal_seen:
        _send_quit(p, "stop\nquit\n")
        _wait_or_kill(p)
        raise RuntimeError(f"UCI exchange timed out or ended before required {want} response")
    _send_quit(p, "quit\n")
    if not _wait_or_kill(p):
        raise RuntimeError("UCI child ignored quit and had to be killed")
    return "\n".join(out) + "\n"
def uci_option_default(transcript, name):
    prefix = "option name " + name + " type "
    for line in transcript.splitlines():
        if line.startswith(prefix) and " default " in line:
            return line.split(" default ", 1)[1].split()[0]
    return None


def required_gate_failures(checks):
    required = (
        "handshake_first_line_is_id",
        "handshake_ends_uciok",
        "handshake_ends_readyok",
        "singular_default_is_1",
        "autoload_equals_explicit_on_8_fens",
        "nnue_eval_parity_pass",
        "classical_empty_returns_bestmove",
        "classical_empty_eval_confirmed",
        "missing_evalfile_reports_rejection",
        "missing_evalfile_returns_bestmove",
        "missing_evalfile_eval_confirmed",
    )
    return [name for name in required if checks.get(name) is not True]


def search(exe, fen, extra=(), cwd=None):
    out = uci(exe, ["uci", *extra, "isready", "ucinewgame", f"position fen {fen}", "go nodes 25000"], cwd)
    info = [l for l in out.splitlines() if l.startswith("info") and " pv " in l][-1]
    best = [l for l in out.splitlines() if l.startswith("bestmove")][-1].split()[1]
    g = lambda k: info.split(f" {k} ")[1].split()[0]
    return best, g("depth"), g("nodes"), " ".join(info.split(" score ")[1].split()[:2]), info.split(" pv ")[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True); ap.add_argument("--net-sha256", required=True); ap.add_argument("--train-net", required=True)
    ap.add_argument("--ref-exe", required=True); ap.add_argument("--ref-exe-sha256", required=True); ap.add_argument("--suite", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--version-label", default="N6-candidate")
    ap.add_argument("--cpu-released-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.cpu_released_confirmed: raise SystemExit("build + parity need a released exclusive CPU slot")
    source_commit = require_clean_source(ROOT)
    out = Path(a.out).resolve()
    if out == ROOT.resolve() or ROOT.resolve() in out.parents:
        raise SystemExit("output directory must be outside the source worktree")
    if sha(a.net) != a.net_sha256 or sha(a.ref_exe) != a.ref_exe_sha256: raise SystemExit("net or reference exe hash mismatch")
    pkg = out / "package"; pkg.mkdir(parents=True, exist_ok=False)
    sp.run([sys.executable, str(ROOT / "tools/n6_pgo_build_release.py"), "--src-root", str(ROOT), "--out", str(out / "build"), "--name", "blackthink", "--train-net", a.train_net, "--cpu-released-confirmed"], check=True)
    exe = pkg / "blackthink.exe"; exe.write_bytes((out / "build/blackthink/blackthink.exe").read_bytes()); (pkg / "blackthink.bnn").write_bytes(Path(a.net).read_bytes())
    build_meta = json.loads((out / "build/blackthink/build.json").read_text(encoding="utf-8"))
    exe_sha, net_sha = sha(exe), sha(pkg / "blackthink.bnn")
    if exe_sha != build_meta.get("exe_sha256"): raise SystemExit("packaged exe differs from the build manifest")
    if net_sha != a.net_sha256: raise SystemExit("packaged net differs from the verified input hash")
    rep = {"label": a.version_label, "exe_sha256": exe_sha, "net_sha256": net_sha, "ref_exe_sha256": a.ref_exe_sha256,
           "source_commit": source_commit, "source_worktree_clean": True, "build_metadata": build_meta, "checks": {}}
    hs = uci(exe, ["uci"], cwd=str(pkg)); (pkg / "uci-handshake.txt").write_text(hs, encoding="utf-8")
    ready = uci(exe, ["uci", "isready"], cwd=str(pkg)); (pkg / "ready-handshake.txt").write_text(ready, encoding="utf-8")
    rep["checks"]["handshake_first_line_is_id"] = hs.splitlines()[0].startswith("id name")
    rep["checks"]["handshake_ends_uciok"] = hs.rstrip().splitlines()[-1].startswith("uciok")
    rep["checks"]["handshake_ends_readyok"] = ready.rstrip().splitlines()[-1].startswith("readyok")
    rep["checks"]["singular_default_is_1"] = uci_option_default(hs, "Singular") == "1"
    explicit = ["setoption name EvalFile value " + str(pkg / "blackthink.bnn")]
    diffs = []
    for f in FENS:   # autoload from exe dir (cwd elsewhere) == explicit EvalFile, and == productive reference exe
        auto = search(exe, f, cwd=str(out)); exp = search(exe, f, explicit, cwd=str(out))
        if auto != exp: diffs.append({"fen": f, "autoload": auto, "explicit": exp})
    rep["checks"]["autoload_equals_explicit_on_8_fens"] = not diffs; rep["checks"]["autoload_diffs"] = diffs
    r = sp.run([sys.executable, str(ROOT / "tools/n6_nnue_opt_parity.py"), "--base-exe", a.ref_exe, "--opt-exe", str(exe), "--net", str(pkg / "blackthink.bnn"), "--positions", a.suite, "--eval-only",
                "--out", str(out / "nnue-eval-parity-vs-reference.json"), "--cpu-released-confirmed"], capture_output=True, text=True)
    rep["checks"]["nnue_eval_parity_vs_productive_reference_exe"] = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
    rep["checks"]["nnue_eval_parity_pass"] = r.returncode == 0
    r2 = sp.run([sys.executable, str(ROOT / "tools/n6_nnue_opt_parity.py"), "--base-exe", a.ref_exe, "--opt-exe", str(exe), "--net", str(pkg / "blackthink.bnn"), "--positions", a.suite, "--nodes", "25000",
                "--out", str(out / "search-diff-vs-reference.json"), "--cpu-released-confirmed"], capture_output=True, text=True)
    rep["checks"]["search_diff_vs_reference_info_only_(search_changed_by_design)"] = r2.stdout.strip().splitlines()[-1] if r2.stdout.strip() else r2.stderr[-300:]
    empty_eval = uci(exe, ["uci", "setoption name EvalFile value <empty>", "isready", "position startpos", "eval", "go nodes 1000"], cwd=str(pkg))
    rep["checks"]["classical_empty_returns_bestmove"] = any(line.startswith("bestmove ") for line in empty_eval.splitlines())
    rep["checks"]["classical_empty_eval_confirmed"] = any(line.startswith("info string eval ") and "(side to move, classical)" in line for line in empty_eval.splitlines())
    missing_path = str(out / "blackthink-intentionally-missing-test-net.bnn")
    missing_eval = uci(exe, ["uci", "setoption name EvalFile value " + missing_path, "isready", "position startpos", "eval", "go nodes 1000"], cwd=str(pkg))
    rep["checks"]["missing_evalfile_reports_rejection"] = "EvalFile rejected, using classical evaluation" in missing_eval
    rep["checks"]["missing_evalfile_returns_bestmove"] = any(line.startswith("bestmove ") for line in missing_eval.splitlines())
    rep["checks"]["missing_evalfile_eval_confirmed"] = any(line.startswith("info string eval ") and "(side to move, classical)" in line for line in missing_eval.splitlines())
    failed_checks = required_gate_failures(rep["checks"])
    if failed_checks:
        rep["release_approved"] = False
        rep["required_gate_failures"] = failed_checks
        (pkg / "package-manifest.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
        raise SystemExit("release package blocked by failed gates: " + ", ".join(failed_checks))
    (pkg / "README.txt").write_text(f"""Blackthink {a.version_label} - UCI chess engine (Windows x64, AVX2/Zen3+ build: -march=znver3)
Files: blackthink.exe, blackthink.bnn (neural net, must stay next to the exe), SHA256SUMS.txt, uci-handshake.txt, BUILD.txt
Start: any UCI GUI. The net blackthink.bnn is loaded automatically from the exe folder; setoption EvalFile overrides (empty = classical eval).
Defaults: Hash 16 MB, Threads 1, Move Overhead 30, Ponder off, OwnBook off, no online access, no learning, no tablebase files bundled.
Requires a CPU with AVX2 (Zen 3 / Haswell or newer). NOT approved for release: owner approval and license decision outstanding.
""", encoding="utf-8")
    (pkg / "CHANGES.txt").write_text("""Changes relative to the frozen N6 match build (4e362db), all with regression tests, net unchanged (H512-25M):
1. qsearch: a cached mate score is no longer reused when the repetition history can differ (false mate-in-5 / missed mate-in-3 fixed).
2. SEE: absolutely pinned pieces cannot recapture except along the pin line; promotion by capture inside the exchange is valued.
3. Pruning never discards a capture/move that is checkmate (qsearch SEE/delta pruning, search SEE pruning).
4. Rule 50: reverse futility and null-move pruning are disabled close to the 100-halfmove boundary.
5. Dead positions: bishops only, all on one square colour, are recognised as insufficient material.
6. Search from a root position with halfmove >= 100 no longer returns the first generated move without searching.
7. The network blackthink.bnn is loaded automatically from the executable's folder.
""", encoding="utf-8")
    (pkg / "LICENSE-NOTICE.txt").write_text("License of the engine source: decision by the project owner outstanding - do not redistribute before it is made.\nNo third-party source code is bundled. The network was trained on the project's own data (no foreign nets or labels).\n", encoding="utf-8")
    (pkg / "BUILD.txt").write_text("Build: llvm-mingw clang++ 23 (see tools/n6_pgo_build_release.py): -std=c++20 -O3 -DNDEBUG -march=znver3 -mavx2 -flto -static -pthread, 32 MiB stack, PGO trained with `bench 9 <net>`.\nSource: git commit recorded in package-manifest.json.\n", encoding="utf-8")
    if require_clean_source(ROOT) != source_commit: raise SystemExit("source changed during the release build")
    rep["release_approved"] = False
    (pkg / "package-manifest.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    (pkg / "SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(pkg.iterdir()) if p.name != "SHA256SUMS.txt"), encoding="utf-8")
    with zipfile.ZipFile(out / f"blackthink-{a.version_label}-win64.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(pkg.iterdir()): z.write(p, p.name)
    print(json.dumps(rep["checks"], indent=1)); print("zip sha256", sha(out / f"blackthink-{a.version_label}-win64.zip"))


if __name__ == "__main__":
    main()
