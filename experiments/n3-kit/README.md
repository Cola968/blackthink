# Blackthink N3 research kit — shared handover for Claude and Codex
Repository root is the exact V11 snapshot from commit c75c056f94544a8334d0f404c9c61b213e127593; no experimental changes to root src. All 24 source hashes in V11-SHA256SUMS.txt. The kit contains original independently developed V14/V15/V16 patches, build tools, opening generator, referee, game runners and analysis scripts. The 5,200 opening FENs are generated deterministically and hash-checked. No external networks or labels. No changes to main, live bot, production binaries or original nets.

## First use (Linux or WSL, C++20 with AVX2, Python 3, python-chess)
```bash
git fetch origin codex/n3-research-kit
git worktree add --detach /path/to/NEW-blackthink-kit origin/codex/n3-research-kit
cd /path/to/NEW-blackthink-kit/experiments/n3-kit
bash prepare.sh v14base v14combo v15order v16search
```
For other variants run `bash prepare.sh v14 v15style v16check v16q` as needed, without reusing an existing variant directory. The V11 source is already in the root, and the original CMakeLists.txt remains available for a Windows build with the previously verified LLVM/MinGW toolchain. The paired test runner is Linux/WSL (uses Linux CPU affinity).

## Network transfer (only blocker remaining before real N3 runs)
The OWNER's Windows Codex must locate the actual local file n3-best-verified.bnn and verify the full SHA-256 below. Transfer only that file via a private repository branch or other owner-approved private path; no credentials, no raw data, no other weights. This kit does NOT contain N3 or N2 weights. N2 can be used to smoke-test only. Never substitute N2 when measuring N3. The match runner refuses a wrong hash, verifies the requested UCI options, records the network SHA and refuses to overwrite a saved run tag.

```bash
export BT_NET=/absolute/path/to/n3-best-verified.bnn
export BT_NET_SHA256=ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e
export BT_WORKERS=4
sha256sum "$BT_NET"
# First exercise N3 with a single paired test; NEW tags for each run.
V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python match_v15.py n3-smoke-order nodes 10000 100 1 order
# Root-ordering pilot (same exact binary; only one option differs).
V15_BINARY=v15order/blackthink V15_EXTRA='{"order":{"AttackOrder":1}}' python match_v15.py n3-order-clock clock 3000 1000 40 order
python summarize_v15.py
# BadCapLMR strength pilot: same binary; one option differs, disjoint openings.
V16_BINARY=v16search/blackthink V16_EXTRA='{"badlmr":{"BadCapLMR":1}}' python match_v16.py n3-badcap-clock clock 3000 1200 40 badlmr
python summarize_v16.py
```

N2 SHA-256: 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22. Never mix N2 and N3 results. Time controls in these pilots are 3+0.03 seconds, not 3 minutes. Independent direct 10+0.1 second and longer testing with verified reference engines is required before strength acceptance. Use fresh tags/held-out openings for confirmation. No formal SPRT claim from a small fixed sample.

For the V15 EAS pilot, export completed board games (not unfinished/flagged) to PGN and run official EAS tool V6:
```bash
python export_eas_pgn.py V15-order-vs-V15-base-n3-order-clock.json >n3-order-pilot.pgn
```
This is not a comparable official EAS listing. A common representative opponent pool, same openings/time/hardware, at least 1,000 games per version, and official V6 scoring are needed. Do not mix fixed-node and time tests or cherry-pick wins. Maintain strength first.

## Candidate status
V15 root ordering not confirmed: N2 time +9.1 Elo, wide CI; fixed-node negative. V16 BadCapLMR is stronger priority for Elo: N2 pooled 160 attempted time games +54.3 Elo [7.3,103.3] exploratory, not formally accepted. V14 combined speed and V16 check-hint are experimental; no promotion without N3 and target hardware evidence. No claim of N3 EAS or V11+N3 calibrated Elo yet. Claude's V0.4+N3 matches are separate from new V11 or V14/V16 comparisons.
