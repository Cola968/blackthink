# G3 root-only post-alpha depth shrink — actual diagnostic FAIL

Exact original G3 search.cpp 592 decreases current depth on every non-mate alpha improvement at depths3..11, even at root, so later root alternatives start with reduced base depth before ordinary LMR. Isolated default-OFF switch only suppresses that root decrement; all nonroot search, LMR policy, aspiration, move ordering unchanged. No overlap with Opus LmrLearn or FhKeep; root runner-up ordering parked separately.

Actual closed predefined diagnostic: 48 fresh EVAL_ONLY source histories, 48/48 original/OFF exact semantic parity, 47/48 activated, 13,825 completed affected root moves nominal≥4, 491 shrink events. Stage B only8 changed moves, 0 forced improvements≥50cp, 2 harms≤−50cp, mean −1.375cp over48, reference agreement net−2, median completed depth delta0, no mate loss, no unaligned forced. **FAIL**, default OFF, no paired match or timed evidence. All 1912 raw queries independent legal replay; measured36,312,002 native nodes (≤50M), 2 proven +1, zero raw/ledger discrepancy. Source synthetic seeds, no historical/production GIDs, panel full Opus and ≥12 current union/1193 production path exclusion. Raw retained stable local; not full external archive. All EVAL_ONLY protection 35,406 keys SHAe189316d1564c573fc981a1fa58e3c41b5e5328b32ff7c43b870a0bec1a34b7d at blackthink-audit/ram72/endgame/root-depth-stability-20261230/audit/eval-only-orbits.hex. Candidate SHAaa78005f84ea43da91d5a62162941157296e144091d7adb59ed5ba50016636b1, patch 3a14e8ce93278bc3d6452cd04426303df18d825a73aa5c32ab094d67da6c60a6, run29430a6a2590b12d3b12abc0f0e154ec2a8b5e1e12736078cfe2d6617e941ab6, audit088f256f3381b88fea1985bf873560fd248c38038c52ce2593f50cb46a42de49.

## Exact actual receipts

```
{"attempts":96,"baseline_sha":"2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa","candidate_sha":"aa78005f84ea43da91d5a62162941157296e144091d7adb59ed5ba50016636b1","cap":50000000,"gate":"48 panel: 12 per ply stratum; A \u226524 activated roots and \u2265100 completed affected root moves nominal\u22654; B net reference agreement\u22653, \u22654 forced gains\u226550cp and \u22641 forced harm\u2264\u221250cp, mean signed advantage all48\u22655cp, ref aligned\u226544, median paired depth delta\u2265\u22121, no mate loss. Own CP proxy not Elo.","known_union":"0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720","net_sha":"73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1","opus":"e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab","production_pool":"1c72874bbc7739988b8b37bb89f29cba2811472637aff95df95423060fcedfb9","seed":202612309930000000,"source_sha":"29430a6a2590b12d3b12abc0f0e154ec2a8b5e1e12736078cfe2d6617e941ab6","targets":[20,21,28,29]}
{
  "disagreements": 8,
  "forced_gain_ge50": 0,
  "forced_harm_le_minus50": 2,
  "forced_unaligned": 0,
  "mate_loss": 0,
  "mean_forced_gain_all48_clamped_cp": -1.375,
  "median_paired_depth_delta": 0.0,
  "net_reference_agreement": -2,
  "pass": false,
  "phase_A": {
    "affected_moves": 13825,
    "affected_roots": 47,
    "nodes": 29112002,
    "off_parity": 48,
    "pass": true,
    "reference_aligned": 48,
    "shrinks": 491
  },
  "source_nodes": 5112000,
  "status": "COMPLETE",
  "total_native_nodes": 36312002
}
{
  "all_eval_keys": 35406,
  "error_count": 0,
  "errors": [],
  "files": {
    "A-4.jsonl": "9cc88629db3d96704449f076097f436348b09352d41747611095f4ccae090345",
    "A-4.raw": "946850b721b0728fe5fc6dfadad0559e85c515a7cfce274446325cdc3a91b35f",
    "A-5.jsonl": "d6481da8f4bdd69b59f4b741a1cdef46ac80873313b10ddb199a1a32349e6ea5",
    "A-5.raw": "0d2eda33c9a83aec279f08804374b5b9611e2a1a061b0de22a2cfc5ed73e5b4c",
    "B-4.jsonl": "c17ce37e683cead4254f3df50d6adf4f69d14d765c76c4138e0825db0e3cdae4",
    "B-4.raw": "4854bc026582eacfe7b832079db23803356e4ba5161b77b86ad3885e60b3c85c",
    "B-5.jsonl": "bbc30bea1ed666c6387ec874f6047a9607e678b3349a4709a2e2a728fc3129cb",
    "B-5.raw": "ef94b82ed7e270ec5ec6899500e9de528573b9e3f1b5076b36feb446015fa555",
    "manifest.json": "15d0a420de12e02b2c2ff65136dff26cb1012518398719eae5fea2757ff8cb82",
    "source-4.jsonl": "ee6ff725c85b8421195863d143d1d8cbaf58655c75bd3639d9460508ac34e4f9",
    "source-4.raw": "2fb8bc8fb86f9b40bd7e7eb7bc80198c817c503b8918cff8cd95b8be9300f916",
    "source-5.jsonl": "c6509e2b04cf24e456d64d8f5148c9d3b8c194d8739395054aef0936653cda9e",
    "source-5.raw": "cc30a914a6a04356c535c5ec122f4c0bb4a1de8891aa78b8fa7995c643588f76"
  },
  "keys_sha": "e189316d1564c573fc981a1fa58e3c41b5e5328b32ff7c43b870a0bec1a34b7d",
  "result_sha": "55788973ee89dbecb4b0dd76fa90d8c54473345fb89d10b30201d0cd68b95bc6",
  "runner_keys": 33933,
  "stats": {
    "completed_queries": 1912,
    "ledger_nodes": 36312002,
    "panel_roots": 48,
    "plus_one": 2,
    "raw_nodes": 36312002,
    "raw_queries": 1912,
    "root_observed_moves": 78190,
    "source_ends": 96
  },
  "status": "COMPLETE_CLEAN"
}
14M	blackthink-audit/ram72/endgame/root-depth-stability-20261230/run
1694df68d0f198feec7db02927a3f17e2377ed53ebcb3b61637b1ec11b72b61d  blackthink-audit/ram72/endgame/root-depth-stability-20261230/run.log

```
