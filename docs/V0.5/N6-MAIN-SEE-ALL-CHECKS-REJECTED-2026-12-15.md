# N6 all-check main SEE exemption — independent execution, rejected

Base RC1: ce2c46a22b145a1c72c045e2d48e13d146b188cf. Codex proposal: 6549e2a337350c02f30952c97e2a7352af2b6e59. Executed locally on the separate Linux workspace, no Windows CPU use, no training process or production changes. Exactly one expression changed in search.cpp: `!(kMainCheck && cheap_gives_mate(m))` -> `!(kMainCheck && gives_check(m))`. The latter admits all checking moves from this main SEE filter, not other filters. Build g++ 14.2.0, C++20 -O3 -march=native -DNDEBUG -pthread. Source SHA256 baseline 602107bc7cdc273ce907f31daff600670c152253d5e5b393defb2cfbc9107aa1 candidate 1fd74722152d6898974fbadea38bc39adf5d2f66e61192d99f37afa369df2b41. Screen binary baseline 246a323fed6f95c309eb26eee88c63fdccf37ad449a685b6369672adb89ffc83 candidate 28a4c7aebb31e6c36c4701a9ec38b87e5f4f73cc7b2409ea57a4cf77ce1cff74. Original H512 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 / H256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. Threads 1, Hash 128, cold search state per position, 25k node limits, Move Overhead 0, same 504 dev FENs.

**2016 actual searches (504 x 2 arms x 2 nets); all 1008 baseline moves exactly match the official baseline cache.** Known verdicts only for identical FEN/move pairs; no official new SF19 judging.

| Net | Baseline | Changed moves | Confirmed rescues | Confirmed new | Known candidate gross | Unknown | Possible gross |
|---|---:|---:|---|---|---:|---:|---|
| H512 |24|43|138,251|110|22|14|22–36|
| H256 |18|34|20,251|149,347,453|18|10|18–28|

Case 149 (the motivation): H512 e6f7 depth 7 -> h2h3 depth 6; official new move unknown. H256 a1e1 (nongross) depth 7 -> e6c4 (official gross, loss 599cp) depth 6. Supplemental independent SF11 5M forced per move: a1e1 +467 cp, h2h3 0 cp, e6f7 +131 cp from root perspective. This supports that h2h3 is NOT a satisfactory repair; it cannot substitute for official SF19 verdict. Finite searches, unequal depths. SF11 binary SHA: 65213534a13629c0ac43bbd458d3af32096d11f08261e1c8d5ad98bbf30386bc.

Completed depths means H512 8.494 -> 8.298; H256 8.278 -> 8.054. Sequential wall-time indicative only, uncontrolled host load. Exact target <=8 impossible even if every unknown is judged nongross. H256 known lower bound already equals baseline; three new known gross include the target case. **Reject for N6.** No new time-control, holdout or SPRT required for this already failed candidate. Do not retry same all-check main SEE guard; more permissive selective search is not guaranteed to improve fixed-node play.

Next: target last-good -> first-bad complete iteration in 9 H512 cases identified in deep-research report; exact budget prefix and concrete first differing bound. Reproduce in a new branch, not broad global SEE/RFP/LMR grid. Claude's Stage 0 is independent and remains untouched. 
## Complete changed-move summaries
```json
{
  "H512": {
    "base_mismatches": [],
    "baseline": 24,
    "changed": 43,
    "known_gross": 22,
    "unknown": 14,
    "range": [
      22,
      36
    ],
    "rescues": [
      138,
      251
    ],
    "new": [
      110
    ],
    "unknown_cases": [
      8,
      33,
      53,
      98,
      149,
      164,
      182,
      206,
      234,
      244,
      310,
      355,
      461,
      464
    ],
    "case149": {
      "baseline": {
        "idx": "149",
        "move": "e6f7",
        "depth": "7",
        "score": "239",
        "nodes": "25000",
        "us": "18339"
      },
      "candidate": {
        "idx": "149",
        "move": "h2h3",
        "depth": "6",
        "score": "247",
        "nodes": "25000",
        "us": "17275"
      }
    },
    "completed_depth_avg": [
      8.494047619047619,
      8.297619047619047
    ],
    "sum_us": [
      7779694,
      7802564
    ],
    "changed_detail": [
      {
        "idx": 1,
        "old": "c7d7",
        "new": "c6b6",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 8,
        "old": "e6f6",
        "new": "e6f5",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 22,
        "old": "e7f7",
        "new": "c1a3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 33,
        "old": "d6f7",
        "new": "a7a5",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 36,
        "old": "f1e1",
        "new": "f3e5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 52,
        "old": "b7e7",
        "new": "b7b4",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 53,
        "old": "c4a4",
        "new": "e3d2",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 72,
        "old": "g6f5",
        "new": "b8h8",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 77,
        "old": "a2a4",
        "new": "g2f3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 97,
        "old": "d7e6",
        "new": "g5e6",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 98,
        "old": "h8g8",
        "new": "h8a8",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 108,
        "old": "f5a5",
        "new": "f5c5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 110,
        "old": "e6e7",
        "new": "b6b5",
        "old_gross": false,
        "new_gross": true
      },
      {
        "idx": 127,
        "old": "e7d5",
        "new": "f6d5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 130,
        "old": "c6d7",
        "new": "a5c5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 138,
        "old": "f7f5",
        "new": "b5d3",
        "old_gross": true,
        "new_gross": false
      },
      {
        "idx": 143,
        "old": "f2g2",
        "new": "f2g1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 149,
        "old": "e6f7",
        "new": "h2h3",
        "old_gross": true,
        "new_gross": null
      },
      {
        "idx": 164,
        "old": "c8d7",
        "new": "c8c6",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 167,
        "old": "c6d7",
        "new": "c6d6",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 182,
        "old": "g5h4",
        "new": "f6h7",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 193,
        "old": "g8f7",
        "new": "g6g5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 206,
        "old": "f7e6",
        "new": "f7f6",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 222,
        "old": "d5e7",
        "new": "g7g5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 228,
        "old": "d6g6",
        "new": "d6h6",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 234,
        "old": "f2f3",
        "new": "c1e3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 244,
        "old": "f5e5",
        "new": "f5g6",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 251,
        "old": "e6b3",
        "new": "d8c8",
        "old_gross": true,
        "new_gross": false
      },
      {
        "idx": 253,
        "old": "f5d7",
        "new": "e7d7",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 254,
        "old": "b7d7",
        "new": "h6h5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 281,
        "old": "b3c5",
        "new": "e2d3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 300,
        "old": "f5e6",
        "new": "f5d3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 307,
        "old": "a5a6",
        "new": "b1e1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 310,
        "old": "d2c2",
        "new": "d2b2",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 340,
        "old": "f4g5",
        "new": "c4e5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 353,
        "old": "h3h2",
        "new": "g2g1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 355,
        "old": "a3e7",
        "new": "a3f8",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 380,
        "old": "b1f1",
        "new": "b1e1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 386,
        "old": "a2a1",
        "new": "a2g2",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 398,
        "old": "b6b3",
        "new": "b6b4",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 461,
        "old": "c4d5",
        "new": "c2c3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 464,
        "old": "c4b5",
        "new": "c4c5",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 491,
        "old": "h4h5",
        "new": "h4h3",
        "old_gross": false,
        "new_gross": false
      }
    ]
  },
  "H256": {
    "base_mismatches": [],
    "baseline": 18,
    "changed": 34,
    "known_gross": 18,
    "unknown": 10,
    "range": [
      18,
      28
    ],
    "rescues": [
      20,
      251
    ],
    "new": [
      149,
      347,
      453
    ],
    "unknown_cases": [
      25,
      53,
      71,
      80,
      174,
      207,
      284,
      320,
      396,
      466
    ],
    "case149": {
      "baseline": {
        "idx": "149",
        "move": "a1e1",
        "depth": "7",
        "score": "249",
        "nodes": "25000",
        "us": "17117"
      },
      "candidate": {
        "idx": "149",
        "move": "e6c4",
        "depth": "6",
        "score": "301",
        "nodes": "25000",
        "us": "16641"
      }
    },
    "completed_depth_avg": [
      8.277777777777779,
      8.053571428571429
    ],
    "sum_us": [
      7083228,
      7242617
    ],
    "changed_detail": [
      {
        "idx": 20,
        "old": "c5b5",
        "new": "c5b6",
        "old_gross": true,
        "new_gross": false
      },
      {
        "idx": 25,
        "old": "c8c7",
        "new": "h2h3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 34,
        "old": "b7c6",
        "new": "b7c8",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 51,
        "old": "g6g5",
        "new": "h6h5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 53,
        "old": "c4a4",
        "new": "c4e2",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 55,
        "old": "h5h7",
        "new": "h5h8",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 68,
        "old": "g5g6",
        "new": "h3g2",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 71,
        "old": "f7c4",
        "new": "f7d5",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 80,
        "old": "b5d7",
        "new": "e4d3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 83,
        "old": "e7a3",
        "new": "c6c5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 110,
        "old": "e2b5",
        "new": "e6e7",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 120,
        "old": "e1e3",
        "new": "b1d2",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 147,
        "old": "d4d3",
        "new": "d4c3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 148,
        "old": "d1e3",
        "new": "g3h1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 149,
        "old": "a1e1",
        "new": "e6c4",
        "old_gross": false,
        "new_gross": true
      },
      {
        "idx": 150,
        "old": "b7b6",
        "new": "a4d1",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 158,
        "old": "c6a5",
        "new": "c6e5",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 167,
        "old": "c6d6",
        "new": "c6b7",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 174,
        "old": "e6d7",
        "new": "f3f5",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 176,
        "old": "g3g2",
        "new": "g3h3",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 190,
        "old": "b3b4",
        "new": "f6f7",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 207,
        "old": "g2g3",
        "new": "e2d3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 233,
        "old": "f4e5",
        "new": "c3a4",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 251,
        "old": "e6c4",
        "new": "d8c8",
        "old_gross": true,
        "new_gross": false
      },
      {
        "idx": 260,
        "old": "d5c6",
        "new": "d8e8",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 284,
        "old": "h2h4",
        "new": "h2h3",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 291,
        "old": "e2d2",
        "new": "c2c4",
        "old_gross": false,
        "new_gross": false
      },
      {
        "idx": 320,
        "old": "e2g2",
        "new": "e2f1",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 347,
        "old": "a4d7",
        "new": "b4b5",
        "old_gross": false,
        "new_gross": true
      },
      {
        "idx": 396,
        "old": "f6e7",
        "new": "g7g6",
        "old_gross": false,
        "new_gross": null
      },
      {
        "idx": 442,
        "old": "d5f4",
        "new": "c5c4",
        "old_gross": true,
        "new_gross": true
      },
      {
        "idx": 453,
        "old": "g5f7",
        "new": "g5f3",
        "old_gross": false,
        "new_gross": true
      },
      {
        "idx": 466,
        "old": "f6c3",
        "new": "e7d8",
        "old_gross": true,
        "new_gross": null
      },
      {
        "idx": 479,
        "old": "h7h1",
        "new": "a5a6",
        "old_gross": false,
        "new_gross": false
      }
    ]
  }
}
```
