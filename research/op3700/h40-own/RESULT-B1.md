# G4 own H40 first 5k, actual complete independent QA (quarantine)

Selection: full 100,000/100,000 fixed own native static evals at
218.536s, ~457.6 rows/s. Static ledger SHA
b2866283800ce51357592807a945e4090d3619e6fdc903e92bf48b3af3951bfa.
Fixed hard20k/random5k selection SHA
adbc8dffcc06e1d0c21588332a686d7d4566e066763061f12b2b3f5ba47e715c.
Independent rank proof SHA282e43f79caf818efa4083478c9068cf7a85b2ff3f3f23cdfb02a3b9408de5e8.
Minimum hard disagreement by fixed batch: 277, 210, 175, 151, 133cp.
No partial pool rank, no selection changes after scores.

Batch1: 5,000 attempted; 4,870 admitted CP replacements
(3,883 hard /4,000; 987 random /1,000). 130 held rejects, zero replacements.
Actual 199,971,494 search nodes /221.930s wall, ~901k nodes/s,
22.53 attempted/s, 21.94 admitted/s, ~79k admitted/hour under measured
conditions only. Every admitted label exact 40,000 nodes (194,800,000
nodes); no depth1 exception accepted. Natural original WDL, feature
bits, STM and source gid untouched; only 2-byte CP replaced, no
rescale/clipping, original immutable. Derived BTDATA1 quarantined,
never append duplicate rows to original training pack.

| Role/source | Attempted | Admitted | Held |
|---|---:|---:|---:|
| Hard 10k |2,089|2,023|66|
| Hard 20k |1,911|1,860|51|
| Random 10k |500|493|7|
| Random 20k |500|494|6|

Rejected actual native reports: 67 aligned mate with exact40k,
47 misaligned CP exact40k, 14 CP40,001 at depth>1 (not source-proven
exception), 1 short mate11,480, 1 misaligned mate exact40k. No
score rewritten. Output exact original row/provenance independently
rechecked; known final union/sealed overlap zero. Source receipts/
raw original game histories independently replayed to actual natural
terminal; no foreign labels or weights, no source changes, no local/paid.

Label-change magnitude among admitted rows:
- Hard mean |new40k−old| 66.02cp, median40; 3,673 changed, 32 strict sign flips.
- Random mean 37.28cp, median24; 946 changed, 9 strict sign flips.
- Old static-vs-search selection discrepancy hard mean404.84cp,
  random92.70cp; this is intentional selection bias, not evidence that
  shallow labels are wrong. New label shift is larger in hard cohort,
  but no proof of improved label accuracy, NNUE or Elo. Actual
  accepted CP range hard[-1751,+1742], random[-1532,+1691];
  no clipping. Train/test only after separate clearance.

Receipt389302d6b7c199325aa5c0df412204e1f8c0c85de796c4e43ba457b1abc6a902,
independent proof6cd90c369c3ce46b882157aed3edb3416eba8c568deb0025d858e1890a6fb98a,
ledger81d95de5f6b33e2e299cb31e8dfd3d2d01fe9a8d16a171c41c4cc5f5935f68f3,
BTDATA1 manifest381e778ad57b9b6138b19c5c21d589897b794d1fb29953d859d9d0a1311d4bca.
All source pins in receipt. Scope quarantine-only, missing historical
holdouts remain, no training or Champion promotion.

Private archive SHA256 b8b861466fc7afa304f4398973cd42437466aa07d4b0476d5493eb9c1462b3ef.
