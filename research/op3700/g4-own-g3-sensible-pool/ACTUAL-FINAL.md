# Actual own G3 sensible opening source pool — quarantine input only

PASS of source quality/legality and cardinality gate, NOT Elo or optimal opening proof. Exact source-only recipe frozen before each tranche. Original random-prefix proxy strict audit only 7/4096. Both fresh tranches used own G3-E04, default Hash16, Threads1, deterministic seed-partitioned restricted root searches, 2k each, randomized among group winners only within45cp; final unrestricted 3k and abs(cp)≤150; intermediate abs(cp)≤180, development/central/rook/king/pawn sanity, final known root/path exclusion from ply12. 3,600 attempts total, 206,375,002 actual native nodes in two explicitly authorized ≤150M tranches, 102,553 raw UCI queries replayed, 49,353 attempted plies, two bounded +1. 1193 unique legal roots, unique first16 openings and synthetic source IDs. No V2 source GIDs; all 3600 synthetic candidate IDs disjoint from 2811 known held source IDs. No labels, production or training launched.

Final stable cloud folder: blackthink-audit/ram72/night/g4-own-g3-sensible-pool-20261230/final-pool/; receipt SHA4319bdc81fdbbcd85aa6c8ed9c776ce492fd9f4b4250702d0ad47e2ffa707f35, pool SHA1c72874bbc7739988b8b37bb89f29cba2811472637aff95df95423060fcedfb9; genuine final union SHA32391ac1bdc5196226025505b0dd9cb3d229803f708d3e5ccd422357316ffdc3. Raw and rejected trajectories retained in sibling raw/ and tranche2/raw/ stable folders, not represented as fully uploaded remote archive. 128MiB total. Exact source archive 4757e41f8e46db3994714aa38bf76d56c22312c8, all6 files exact private connector readback. Adapter 2109168321ca05efe4801c5ff3b677a8f5d7a70b30ed0a3ab94256b2ecd23a9b; do not install without fresh isolated variant + exact final gate and smoke. Existing claim and label rules untouched.

## Exact actual receipts and raw SHA bindings

```
{
  "actual_native_nodes": 206375002,
  "attempts": 3600,
  "duplicate_across_tranches": 0,
  "engine_sha": "2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa",
  "known_digest_sha": "32391ac1bdc5196226025505b0dd9cb3d229803f708d3e5ccd422357316ffdc3",
  "limitations": "Own G3 low-budget controlled near-best source, not opening optimality/strength proof. No source positions emitted as label rows; whole known-protected path exclusion from ply12. Synthetic provenance IDs are not V2 source GIDs. No training release.",
  "net_sha": "73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1",
  "ply_distribution": {
    "16": 238,
    "17": 253,
    "18": 248,
    "19": 247,
    "20": 207
  },
  "pool_count": 1193,
  "pool_sha": "1c72874bbc7739988b8b37bb89f29cba2811472637aff95df95423060fcedfb9",
  "root_orbits": 1193,
  "source_gid_count": 1193,
  "source_kind": "OWN_G3_NEAR_BEST_PREFIX_GENERATION",
  "status": "OWN_G3_MID_PREFIX_POOL_QUARANTINE_ONLY_NO_TRAINING",
  "tranches": [
    {
      "actual_native_nodes": 103537001,
      "attempted_path_plies": 24777,
      "attempts": 1800,
      "conditional_plus_one": 1,
      "duplicate_eligible": 0,
      "engine_sha": "2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa",
      "generator_sha": "bb0abc4f936a327c18bde6172a582fe5f991d2b9041b42570d98efa439d7f386",
      "known_digest_sha": "32391ac1bdc5196226025505b0dd9cb3d229803f708d3e5ccd422357316ffdc3",
      "limit": "Source generation only; own low-budget restricted-root scores proxy, not verified opening optimality; no labels or training. Synthetic source IDs, not V2 GIDs.",
      "net_sha": "73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1",
      "new_union_path_hits": 298,
      "ply_distribution": {
        "16": 113,
        "17": 121,
        "18": 117,
        "19": 124,
        "20": 108
      },
      "pool_count": 583,
      "pool_sha": "2f65202bf50069e41e162ab66b4ff7e2537f57eacaa37299ae102afcacf93343",
      "queries": 51457,
      "receipt_sha": "2022de8f097c3429d3f51f5487447d4ea1f7a57e18dcc3e9f2b64c7fbcb715ec",
      "rejections": {
        "INTERMEDIATE_IMBALANCE": 318,
        "KNOWN_PATH": 298,
        "NO_SENSIBLE_MOVE": 22,
        "OK": 583,
        "ROOT_SANITY": 209,
        "ROOT_SCORE": 40,
        "UNALIGNED": 330
      },
      "root_orbits": 583,
      "setup_sha": "1486772eb908017f20fce0b602bd2118c6d494c3a1b74bc1af68ab2c3ffe93db",
      "source_gid_count": 583,
      "source_kind": "OWN_G3_NEAR_BEST_PREFIX_GENERATION",
      "status": "BLOCK_UNDERFILLED_OWN_G3_POOL",
      "terminal_sha": "d07dcbe8bf60b61887d0fe05cb3b29f153d9c84fe56f9bde7bd6bff38903009d"
    },
    {
      "actual_native_nodes": 102838001,
      "attempted_path_plies": 24576,
      "attempts": 1800,
      "conditional_plus_one": 1,
      "duplicate_eligible": 0,
      "engine_sha": "2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa",
      "generator_sha": "60677333c5eb92722f812c3d2c3bb16544ab7c1c43a6ca0e9126493c00474366",
      "known_digest_sha": "32391ac1bdc5196226025505b0dd9cb3d229803f708d3e5ccd422357316ffdc3",
      "limit": "Source generation only; own low-budget restricted-root scores proxy, not verified opening optimality; no labels or training. Synthetic source IDs, not V2 GIDs.",
      "net_sha": "73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1",
      "new_union_path_hits": 298,
      "ply_distribution": {
        "16": 125,
        "17": 132,
        "18": 131,
        "19": 123,
        "20": 99
      },
      "pool_count": 610,
      "pool_sha": "8d9d4434a127deca43baabe0d149c649a7d1152a707680527ab4527ed521be12",
      "queries": 51096,
      "receipt_sha": "c3fb5abaf7089c71ac776063c8b17135bdc49d46badb50932dc37a8db17db77f",
      "rejections": {
        "INTERMEDIATE_IMBALANCE": 362,
        "KNOWN_PATH": 298,
        "NO_SENSIBLE_MOVE": 19,
        "OK": 610,
        "ROOT_SANITY": 179,
        "ROOT_SCORE": 36,
        "UNALIGNED": 296
      },
      "root_orbits": 610,
      "setup_sha": "9e7224a367f24bd88fc698dc71db61f7bde60afa7c7979752232525a9fdeab56",
      "source_gid_count": 610,
      "source_kind": "OWN_G3_NEAR_BEST_PREFIX_GENERATION",
      "status": "BLOCK_UNDERFILLED_OWN_G3_POOL",
      "terminal_sha": "fe6c577552ce71d0308448a0cf0d49eb88b8b22381ad88ef6ab2b330b084ba5a"
    }
  ],
  "unique_first16_openings": 1193
}
{"codes":[0,0],"failure":null,"files":{"setup.json":"1486772eb908017f20fce0b602bd2118c6d494c3a1b74bc1af68ab2c3ffe93db","worker-4.jsonl":"d2af10b8b30ebaeddce68fe2e0a7e882d11dcfdf7334e249e44de2af8ab0a3d6","worker-4.raw":"a9b88179f7f86bd84152c600d72b1fc474b9363831298405ae81f45a1f3cac3f","worker-5.jsonl":"59f529bedfca6c977f5b35ab1f8c17ad25ce207d19a02c1419ff33f5d9591af5","worker-5.raw":"0cb71adf63c80c9cd7fabb8b59ba7d4824b96a48c28c318a3db78932f774a0e7"},"wall_seconds":128.89070507900033}
{"codes":[0,0],"failure":null,"files":{"setup.json":"9e7224a367f24bd88fc698dc71db61f7bde60afa7c7979752232525a9fdeab56","worker-4.jsonl":"846efb26690d712f92643305f82ce06a00159b0d44e16efb283ea73ee3d6d8d8","worker-4.raw":"3bca66d56680ad4399756ccf0e33a4d261c125741f8f4b600ea7a5098402abbb","worker-5.jsonl":"feb1e9649132da1dd257eb67cf93f7f0906766fce312bdff34c0eed1ccb1171b","worker-5.raw":"9803dd63f0399e4e21caf9eb6e984874227ef63b71398658a7b02dbf829f97aa"},"wall_seconds":100.67032484299853}
128M	blackthink-audit/ram72/night/g4-own-g3-sensible-pool-20261230
900753 blackthink-audit/ram72/night/g4-own-g3-sensible-pool-20261230/final-pool/pool.jsonl
```
