"""Port CorrEvidence and optional aggregate diagnostics to exact frozen G3 handover.
Never touches original source; offline integrity check, no compile/engine run.
Source zip is immutable, physical search.cpp/hpp pins include CRLF; UCI pin includes
previously verified Ram telemetry overlay. No new code/weights fetched.
"""
import argparse,hashlib,json,pathlib,shutil
SOURCE_SHA="1aa15932104caef11a5272cd9f633f4ba3541a2a839426b3fab52ae58b0c1d06"
PINS={"search.cpp":"8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f","search.hpp":"a1b2afcaca793fc979b2c3a34c87bea91dcff627e631ef1de1f2a126c3627737","uci.cpp":"9b7fc61d71bdfd66d890c9ac7463e8c8e205c0947b5e6c80c2bbee6b08a7f53a"}
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
 if s.count(a)!=1:raise ValueError("nonunique anchor "+a[:80])
 return s.replace(a,b)
def port(h,s):
 h=replace(h,'  X(EvalHist, 5, 0, 30) X(CorrPawn, 12, 0, 40)', '  X(CorrEvidence, 0, 0, 1) X(CorrEvidenceDiag, 0, 0, 1)                                                            '+chr(92)+'\n  X(EvalHist, 5, 0, 30) X(CorrPawn, 12, 0, 40)')
 h=replace(h,'  int red_quiet_[256] = {}, red_capt_[256] = {};','''  // reason: 0 none, 1 searched quiet noncheck, 2 searched quiet checking,
  // 3 searched tactical, 4 synthetic futility; phase: opening=0, mid=1,end=2.
  // bound: engine enum; clock: <40,40-79,>=80; depth: <=3,4-7,>=8.
  struct CorrDiag {
    std::uint64_t eligible, applied, abs_residual, positive, negative;
    std::int64_t signed_residual;
  };
  CorrDiag corr_diag_[5][3][4][3][3] = {};
  int red_quiet_[256] = {}, red_capt_[256] = {};''')
 s=replace(s,'  Move best_move, quiets[64], capts[32];','  int corr_evidence = 0;\n  Move best_move, quiets[64], capts[32];')
 s=replace(s,'          if (fv <= alpha) { if (!is_mate(best)) best = std::max(best, std::min(fv, alpha)); continue; }','''          if (fv <= alpha) {
            if (!is_mate(best)) {
              const int candidate = std::min(fv, alpha);
              if (candidate > best) corr_evidence = 4;
              best = std::max(best, candidate);
            }
            continue;
          }''')
 s=replace(s,'    if (root) root_nodes_[m.v & 4095] += nodes_ - before;\n\n    if (s > best) {\n      best = s;\n      if (s > alpha) {','''    if (root) root_nodes_[m.v & 4095] += nodes_ - before;
    
    if (s > best) {
      best = s;
      corr_evidence = tactical ? 3 : checks ? 2 : 1;
      if (s > alpha) {''')
 s=replace(s,'        !(b == BOUND_UPPER && best >= ss->eval))\n      update_correction(ply, best - ss->eval, depth);','''        !(b == BOUND_UPPER && best >= ss->eval)) {
      const bool accepted = !params.CorrEvidence || corr_evidence == 1 || corr_evidence == 2;
      if (params.CorrEvidenceDiag) {
        const int npm = 3 * __builtin_popcountll(pos_.pieces(WHITE, KNIGHT) | pos_.pieces(BLACK, KNIGHT) |
                          pos_.pieces(WHITE, BISHOP) | pos_.pieces(BLACK, BISHOP)) +
                        5 * __builtin_popcountll(pos_.pieces(WHITE, ROOK) | pos_.pieces(BLACK, ROOK)) +
                        9 * __builtin_popcountll(pos_.pieces(WHITE, QUEEN) | pos_.pieces(BLACK, QUEEN));
        const int phase = npm <= 12 ? 2 : ((npm <= 32 && pos_.fullmove >= 12) || pos_.fullmove >= 17 ? 1 : 0);
        const int clock = pos_.halfmove < 40 ? 0 : pos_.halfmove < 80 ? 1 : 2;
        const int dep = depth <= 3 ? 0 : depth <= 7 ? 1 : 2;
        auto& d = corr_diag_[corr_evidence][phase][int(b)][clock][dep];
        const std::int64_t residual = std::int64_t(best) - ss->eval;
        ++d.eligible; d.applied += accepted;
        d.abs_residual += residual < 0 ? -residual : residual;
        d.signed_residual += residual;
        d.positive += residual > 0;
        d.negative += residual < 0;
      }
      if (accepted) update_correction(ply, best - ss->eval, depth);
    }''')
 s=replace(s,'  nodes_ = 0;\n  nmp_min_ply_ = 0;','  nodes_ = 0;\n  if (params.CorrEvidenceDiag) std::memset(corr_diag_, 0, sizeof corr_diag_);\n  nmp_min_ply_ = 0;')
 s=replace(s,'  res.nodes = nodes_;\n  if (!done_pv.empty()', '''  res.nodes = nodes_;
  if (params.CorrEvidenceDiag && info) {
    for (int reason = 0; reason < 5; ++reason)
      for (int phase = 0; phase < 3; ++phase)
        for (int bound = 1; bound < 4; ++bound)
          for (int clock = 0; clock < 3; ++clock)
            for (int dep = 0; dep < 3; ++dep) {
              const auto& d = corr_diag_[reason][phase][bound][clock][dep];
              if (!d.eligible) continue;
              info("info string corr_evidence " + std::to_string(reason) + " " + std::to_string(phase) +
                   " " + std::to_string(bound) + " " + std::to_string(clock) + " " + std::to_string(dep) +
                   " " + std::to_string(d.eligible) + " " + std::to_string(d.applied) +
                   " " + std::to_string(d.abs_residual) + " " + std::to_string(d.signed_residual) +
                   " " + std::to_string(d.positive) + " " + std::to_string(d.negative));
            }
  }
  if (!done_pv.empty()''')
 return h,s
def main():
 p=argparse.ArgumentParser();p.add_argument("--source-dir",required=True);p.add_argument("--source-zip",required=True);p.add_argument("--out-dir",required=True);p.add_argument("--check-only",action="store_true");a=p.parse_args()
 src=pathlib.Path(a.source_dir).resolve();out=pathlib.Path(a.out_dir).resolve()
 if out==src or out.is_relative_to(src) or out.exists():raise ValueError("output must be new separate copy")
 if sha(pathlib.Path(a.source_zip).read_bytes())!=SOURCE_SHA:raise ValueError("source zip pin")
 data={}
 for name,pin in PINS.items():
  b=(src/"src"/name).read_bytes()
  if sha(b)!=pin:raise ValueError("source hash: "+name)
  data[name]=b
 h,s=port(data["search.hpp"].decode().replace("\r\n","\n"),data["search.cpp"].decode().replace("\r\n","\n"))
 def encode(name,x):return x.replace("\n","\r\n").encode() if b"\r\n" in data[name] else x.encode()
 outputs={"search.hpp":encode("search.hpp",h),"search.cpp":encode("search.cpp",s)}
 report={"status":"CHECK_ONLY" if a.check_only else "PATCHED_ISOLATED_SOURCE_ONLY","base_zip_sha256":SOURCE_SHA,"input_sha256":PINS,"patched_sha256":{k:sha(v) for k,v in outputs.items()},"uci":"CorrEvidence=0, CorrEvidenceDiag=0 by default; diagnostics only with Threads=1"}
 if not a.check_only:
  shutil.copytree(src,out)
  for k,v in outputs.items():(out/"src"/k).write_bytes(v)
  (out/"CORR-EVIDENCE-SOURCE-RECEIPT.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
