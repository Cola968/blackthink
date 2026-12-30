# QSOrdinaryCapAccounting — final fixed-node screen (EVAL_ONLY)

**Actual COMPLETE_CLEAN; screen FAIL. Park, default OFF, no promotion or timed claim.**

200/200 naturally terminated games, 100 opposite-color pairs, W74 D49 L77, score 49.25%, internal fixed-node Elo-equivalent −5.21, paired bootstrap 95% CI [−31.35,+20.87]. Predeclared point ≥+10 and lower95 ≥−10 failed. Local mechanism passed earlier diagnostic but no strength evidence. No additional retries.

Exact G3 executable 2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa; candidate 1e5f78545a0b7e6e101754df4a520030e08e87b0f8b918dda44a1dd3c1995e66; G3-E04 net 73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1. Private candidate source 3a550d252037c26507f6be14a528a9c0cb9485a1; exact prereg+run+audit source 2aad3082d9584e5a9be36109f4f968804ea37c33. Seed fresh namespace 770037002026125000+i; 158 attempts/100 chosen, excludes failed observed boards after ply1, full Opus diagnosis, distinct full16 openings/root/GIDs, synthetic source IDs only (no V1/V2 production GID).

Actual raw evidence stable cloud workspace (not uploaded as full large archive in this report): blackthink-audit/ram72/endgame/qsordinarycap-20261230/fixed-retry/; all 168 MiB retained, exact key file audit/eval-only-orbits.hex (474481). Identical to online runner provisional union, independently replayed. Prior 15,083 failed-run keys still separate, SHA b3d56ee11a0402864773beb715b4578b0fb9e78eb68c237e23e8c539af34fde7, failed archive commit f625f117c7e6eccfb0ec158bf7ad60a1e34df975. Prior Stage A/B archive c3f4bdd85a49b65784781e7da230fee19bafed59. All audit-only; no training.

## Exact retained manifest and actual receipts

```
8b76654b6949004b6580d647ad22485b53a67841ad0203fdcdaec12d7ed49ce1  audit/eval-only-orbits.hex
10e85c1b383679191ec5e4261b64d8ce3af1b633d1234b3bb09f914a5a5ba315  audit/report.json
09924f6c8247f1f2d9fd93bfeeaefa158d2a27287c314a8f0ffcc51e10a519f3  audit/salvage.json
485e1fb35375969250015078211a2f8e69424febb3a75f62e0a89bba61c4ff46  run/match-4.hex
b8a29d9dd0a9aea44a2ec7fa5d8a857f01b32fd0c470702bbdad26c6bac8c930  run/match-4.jsonl
d22a7b14c875f5747f937de601da41fbcdaaf07ebbb9f722e9ca1ff5b6be1e4f  run/match-4.raw
c34f7f5970653ae91b96b475bda03e0b7f4e116615604f3c376ffe7bc5639682  run/match-5.hex
4cbaa127f953cbcf6b675f0e9c649761b9780da837523623f47fab608b1b7247  run/match-5.jsonl
deb75ce7cd36f3e55505f23c99399cfc90b42b0d49e69e1432e10007f53cd963  run/match-5.raw
6c68eccc5cd352ead2055e97c54b76558b8ef2e41b7324ed9cea89745d764580  run/parity-4.hex
a4e508f9b4db9c614bd8eeb5eb97ebfd5e9b70ae1047a888c4c10d46f92f8d1b  run/parity-4.jsonl
df1b7a4217df9f0de79edace003f215c8f9c57ed9fb7fe07cf9e8f737bd7d0cf  run/parity-4.raw
c411ecdabeffff281e89adbcb2eefe79a6e169ab30279cdecc9aa2a2376bdc07  run/parity-5.hex
d5f5ca65ed6178a1282091a929ca90a11aaa9f97692691316c847a6a3b2b55e2  run/parity-5.jsonl
35f0bc735e6569c7a9c34014c5962f58918be087b0c73dadad378ab82766c976  run/parity-5.raw
14b6342b6753b735e32cbbf9bd8c8bb369c2b4bbe35f66faf281f6e82a4c49de  run/pressure.jsonl
7c17629579191f3aad021450c665e4a26cfa344c2658955dfa977bbc38fe0f8b  run/receipt.json
ceccb0124ab844d30eaf6be80ee0d28d1c0bf385c250fd4268227b5680dadd21  run/setup.json
{
  "scope": "EVAL_ONLY",
  "primary_valid": true,
  "status": "COMPLETE_CLEAN",
  "ledger_native_nodes": 222632106,
  "raw_observed_native_nodes": 222632106,
  "raw_unledgered_native_nodes": 0,
  "raw_max_nodes": 10001,
  "raw_overruns": [],
  "conditional_plus_one_nodes": 29,
  "parity": 8,
  "attempted_games": 200,
  "completed_games": 200,
  "complete_pairs": 100,
  "incomplete_pairs": [],
  "faults": {},
  "wdl": {
    "win": 74,
    "loss": 77,
    "draw": 49
  },
  "penta": {
    "1.0": 67,
    "0.5": 14,
    "0.0": 4,
    "1.5": 11,
    "2.0": 4
  },
  "actual_plies": 22583,
  "played_child_opus_root_hits": 0,
  "primary": {
    "score": 0.4925,
    "elo": -5.21192470064803,
    "score_ci95": [
      0.455,
      0.53
    ],
    "elo_ci95": [
      -31.354042247811993,
      20.87120466602866
    ]
  },
  "screen_pass": false,
  "positive_evidence": false,
  "keys_sha": "8b76654b6949004b6580d647ad22485b53a67841ad0203fdcdaec12d7ed49ce1",
  "eval_keys": 474481,
  "notes": "Fixed-node internal Elo-equivalent only; no timed strength or promotion. Child Opus overlap measured not outcome-filtered."
}
{
  "setup_sha": "ceccb0124ab844d30eaf6be80ee0d28d1c0bf385c250fd4268227b5680dadd21",
  "worker_exitcodes": [
    0,
    0
  ],
  "reason": null,
  "elapsed_seconds": 402.39589313399483,
  "files": {
    "match-4.hex": "485e1fb35375969250015078211a2f8e69424febb3a75f62e0a89bba61c4ff46",
    "match-4.jsonl": "b8a29d9dd0a9aea44a2ec7fa5d8a857f01b32fd0c470702bbdad26c6bac8c930",
    "match-4.raw": "d22a7b14c875f5747f937de601da41fbcdaaf07ebbb9f722e9ca1ff5b6be1e4f",
    "match-5.hex": "c34f7f5970653ae91b96b475bda03e0b7f4e116615604f3c376ffe7bc5639682",
    "match-5.jsonl": "4cbaa127f953cbcf6b675f0e9c649761b9780da837523623f47fab608b1b7247",
    "match-5.raw": "deb75ce7cd36f3e55505f23c99399cfc90b42b0d49e69e1432e10007f53cd963",
    "parity-4.hex": "6c68eccc5cd352ead2055e97c54b76558b8ef2e41b7324ed9cea89745d764580",
    "parity-4.jsonl": "a4e508f9b4db9c614bd8eeb5eb97ebfd5e9b70ae1047a888c4c10d46f92f8d1b",
    "parity-4.raw": "df1b7a4217df9f0de79edace003f215c8f9c57ed9fb7fe07cf9e8f737bd7d0cf",
    "parity-5.hex": "c411ecdabeffff281e89adbcb2eefe79a6e169ab30279cdecc9aa2a2376bdc07",
    "parity-5.jsonl": "d5f5ca65ed6178a1282091a929ca90a11aaa9f97692691316c847a6a3b2b55e2",
    "parity-5.raw": "35f0bc735e6569c7a9c34014c5962f58918be087b0c73dadad378ab82766c976",
    "pressure.jsonl": "14b6342b6753b735e32cbbf9bd8c8bb369c2b4bbe35f66faf281f6e82a4c49de",
    "setup.json": "ceccb0124ab844d30eaf6be80ee0d28d1c0bf385c250fd4268227b5680dadd21"
  },
  "parity_nodes": [
    80000,
    80000
  ]
}
acda491107ddc68db15880f2b11dd6f922e8bfcede6281fe009aab27f3cc89af  blackthink-audit/ram72/endgame/qsordinarycap-20261230/fixed-retry/audit.log

```
