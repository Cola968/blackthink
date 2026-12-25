#!/usr/bin/env python3
"""Create a local-only, fixed-mode experimental patch against pinned MAX-A2 nnue.cpp."""
from pathlib import Path
import hashlib,difflib
P=Path(__file__).resolve().parent
B=P.parent/'BT-C-001/base/src/nnue.cpp'
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(B)=='382b1337279250241d0f28ed111196a8b98bd60dc90c10374db898dc58b152ba'
s=B.read_text()
old='''  const std::int64_t T = S + net.l1b[bucket];
  std::int64_t cp = T * SCALE / (std::int64_t(QA) * QA * QB);  // truncation toward zero (CONTRACT.md section 1)
  return std::clamp<std::int64_t>(cp, -EVAL_LIMIT, EVAL_LIMIT);'''
new='''  const std::int64_t T = S + net.l1b[bucket];
#if !defined(BT_RESEARCH_AFFINE_MODE) || BT_RESEARCH_AFFINE_MODE == 0
  std::int64_t cp = T * SCALE / (std::int64_t(QA) * QA * QB);  // truncation toward zero (CONTRACT.md section 1)
#else
  // Isolated research control of the unrounded dense output; compiled into a
  // distinct experimental binary (never switch a live search/TT between modes).
  // Intended exclusively for direct NNUE (not residual Hybrid) in A005 follow-up.
  // k and offset are the exact decimal rationals given in A014. They act on the
  // numerator before integer truncation, not on quantized weight tensors.
  constexpr std::int64_t D = std::int64_t(QA) * QA * QB;
  constexpr std::int64_t DEN = 10000;
#if BT_RESEARCH_AFFINE_MODE == 1   // B500 affine reverse
  constexpr std::int64_t K = 9334, O = -239000;
#elif BT_RESEARCH_AFFINE_MODE == 2 // Gen13 affine forward
  constexpr std::int64_t K = 10713, O = 256000;
#elif BT_RESEARCH_AFFINE_MODE == 3 // Gen13 offset only
  constexpr std::int64_t K = 10000, O = 256000;
#else
#error "Invalid BT_RESEARCH_AFFINE_MODE (allowed: 0,1,2,3)"
#endif
  // Validated network loader guarantees H <= MAX_HIDDEN, |w1| <= L1_MAX_ABS,
  // b1 is int32, and SCReLU is clamped to [0,QA]. Bound all products in int64.
  constexpr std::int64_t T_BOUND = std::int64_t(2)*MAX_HIDDEN*QA*QA*L1_MAX_ABS + 2147483648LL;
  constexpr std::int64_t O_ABS = (O < 0 ? -O : O);
  static_assert(K > 0 && K <= 20000 && O_ABS <= 1000000);
  static_assert(T_BOUND*SCALE <= (9223372036854775807LL - O_ABS*D)/K);
  const std::int64_t cp = (K * T * SCALE + O * D) / (DEN * D);
#endif
  return std::clamp<std::int64_t>(cp, -EVAL_LIMIT, EVAL_LIMIT);'''
assert s.count(old)==1
n=s.replace(old,new)
(P/'build/nnue.candidate.cpp').write_text(n)
(P/'nnue-affine-research.patch').write_text(''.join(difflib.unified_diff(s.splitlines(True),n.splitlines(True),fromfile='a/src/nnue.cpp',tofile='b/src/nnue.cpp')))
print('base',sha(B),'candidate',sha(P/'build/nnue.candidate.cpp'),'patch',sha(P/'nnue-affine-research.patch'))
