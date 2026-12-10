# Strategy towards 3,600 Elo under fixed hardware (Ryzen 7 5700X, RTX 4070 12 GB, 32 GB, no paid cloud)

Status 2026-12-09. Elo statements are only differences between Blackthink builds, with 95 % CIs. No Elo value below is a promise; "expected" means "plausible
from public engine-dev experience, unverified here". Licences: ideas and published techniques only; no code, nets or data of other engines (Stockfish is GPLv3,
Alexandria/Obsidian/PlentyChess have their own licences, not verified here) are used.

## 0. Where the project stands (branches checked, 2026-12-09)
- `main`, N2 and the Lichess bot: untouched. Codex owns data generation and GPU training (`codex/n3-*`, local N4 campaign); nothing here duplicates it.
- Claude branches: `claude/n3-integration` (generator, SPSA tools, CLAUDE.md), `claude/n4-dev` (BT-A2: king buckets, material buckets, Finny, pairwise, NEON, recipes), `claude/search-n3-se` (S3 + S4 options), `claude/search-n3-s5` (S5/S6 options).
- N3 is Codex' net (+188.5 Elo vs N2 at 5,000 nodes). Search candidates are measured on N3.
- Measured bottleneck of the cloud VM: about 40 SPRT pairs per 45 minutes (4 vCPU, processes die whenever the session idles). One search SPRT therefore takes hours. **The search queue should run on the Ryzen** (8 cores, 3-4x the throughput) via `tools/search_queue.py` (restart-safe); the cloud VM only prepares code and docs.

## 1. Ranking by expected strength gain per compute hour
Search (cheap to test, measured by SPRT, no GPU): all implemented as default-off UCI options, bench with options off = V0.4 (55,472 nodes).
| rank | item | status | how it is validated |
|---|---|---|---|
| 1 | Singular extensions, ProbCut (S4) | coded, compiled, queued | SPRT each, then together (`S4all`), replication on the confirm set, 10+0.1 |
| 2 | S3: IIR, LMP, futility, SEE pruning, razoring | queued; IIR at 220 pairs: +5.5 [-17.7,+28.8], undecided | same |
| 3 | S5: capture history, cut-node LMR, fractional LMR, hindsight depth adjustment | coded, syntax-checked | same; fractional LMR and hindsight are the two techniques the user asked for |
| 4 | S2 (gravity, continuation, LMR-history, correction history, adaptive LMR) | queued | same |
| 5 | SPSA of the S parameters (`tools/spsa_chain.sh`) | tool ready, selftest OK | only after the discrete features are decided (parameters interact); acceptance by independent SPRT |
Net/architecture (needs the GPU, i.e. Codex):
| rank | item | status | note |
|---|---|---|---|
| 1 | King buckets (A2) | engine + trainer + exact widening done | needs the A2 training arm to say anything about Elo; known from the public engine literature as the largest single input-side gain, magnitude here unmeasured |
| 2 | Material output buckets (scheme 1) | done | one factor against scheme 0 |
| 3 | Pairwise multiplication vs SCReLU | engine + trainer + recipes (`A2-*-pairwise`) | bit-exactness test pending (`n4_verify2.sh`) |
| 4 | Width H256/H512 | benchmarked: A2 NPS -8 % at H128/H256 vs A1 | accepted only if it wins at equal time |
| 5 | Feature factorization | **not implemented**: a virtual (un-bucketed) PSQ feature shared by all king buckets, summed into the bucketed row at export. Pure training-side change; export folds it back, so engine and Q3 contract are unchanged. Plan: `--factorize` in `nnue_train.py`, exporter adds the factor row to each bucket row. Test: widen-parity (A1 -> A2 with factor) must stay bit-exact. | most useful with the 25 M budget spread over 8x more weights |
| 6 | Threat inputs, pawn-pair features | **not implemented**; requires a new feature set (v3), new incremental updates and a much larger first layer. Highest long-term upside (Stockfish 18 reports threat inputs as part of an SFNNv10 gain of up to 46 Elo, self-reported), highest cost. Deferred until A2 is trained and measured; a design note comes first. | |
Data/pipeline: adaptive node count and weakness-targeted generation (see section 3) are experiments for after the first A2 results; they change Codex' campaign, so only as proposals.

## 2. Hardware plan
- CPU (Ryzen 5700X, 8c/16t): search SPRT queue, self-play generation. One timing-sensitive job at a time; generation and SPRT never in parallel.
- GPU (4070): one trainer process, never parallel (`--owner-approved-gpu`). Throughput for A2 H256 training is unmeasured; the first recipe run should log samples/s and GPU utilisation (data loader is the usual limit, which `nnue_pack.py` shards address).
- NPS work is secondary: AVX2 A2 kernels already match A1 within 8 %; NEON implemented for the later Ampere target.

## 3. Proposed experiments not yet implemented
1. Early stopping of failing experiments: SPRT already stops at LLR bounds. Add a futility rule to `search_queue.py`: abort when after >= 120 pairs the LLR is below -1.5 AND the point estimate is below -5 Elo (documented as an acceptance-rate/time trade-off; verified by replaying the logged state files).
2. Adaptive node count in generation: raise the node budget for positions where the quick (400-node) and the full (4,000-node) scores disagree by > 100 cp. Needs the generator's two-pass mechanism (already present, `--fast-nodes`); test = training-label noise (Q-metrics) per generation-hour, not Elo.
3. Weakness-targeted positions: collect positions where N3's 5,000-node score and a deep score disagree by > 150 cp from N3-vs-N2 losses (needs replay with a deeper search: `tools/pcr_vref.py` base); only for an additive "hard-position" shard (<= 10 % of the data) and only if an ablation shows a gain.
4. Staged move generation: measured first. Perft-level movegen cost versus the search share (profile) decides; if movegen is < 5 % of search time the expected gain is below measurement noise and it is skipped.
5. Quantisation: the Q3 contract (FID <= 1.1 cp) already holds; larger H would need a re-check.

## 4. Rules for adoption (unchanged)
Candidate and baseline = same binary and net, option-only difference; SPRT H0 0 / H1 +10, then replication on `balanced_8ply_confirm.txt` and at 10+0.1; any significant regression at any time control blocks adoption; negative results are documented in `N3-SEARCH.md`.
