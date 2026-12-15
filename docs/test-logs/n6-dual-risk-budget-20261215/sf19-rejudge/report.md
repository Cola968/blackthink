# N6 SF19 re-adjudication: actual original embedded net (2026-12-15)

User-supplied Windows universal executable reconstructed from four parts:
- 103046300 bytes, SHA256 45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0.
- PE unavailable natively on Linux; Wine not installed. Do not claim same binary executed.
- Embedded NNUE offset 0x30ac20, little-endian uint32 size at offset 0x30ac00, size 98511183.
- Extracted SHA256 1a298aa575a085434d29027978dc36867fe9c5bcea9376654b7a8eba1e52dfc2, official filename nn-1a298aa575a0.nnue.
- Official Stockfish sf_19 tag edb0d9db6731067ec50ce619ff372b463bc4dd5d. All 71 used source and build files matched Git blob SHAs. Native Linux build `make -j6 build ARCH=x86-64-avx512icl`, G++ 14.2.0, SHA256 1f374c34efcc48326ee5b2d611803cedfd1a10fa253c046daec7a11c5e01a63e. Exact same network, different binary/compiler/platform.

## Results
436 fresh SF19-Linux 500k-node searches (1T, Hash128, Move Overhead0, ucinewgame before each). All 93 missing move pairs scored. Re-judged all 89 affected positions and all 33 other positions with any archived arm loss >=100cp. For each of these 122 positions fresh common reference = max(unrestricted score, the six forced candidate scores). Mate scores use signed (10000 - distance); exact/upperbound/lowerbound output retained. Gross if reference >= -150 and loss >= 150 cp. Other 382 positions retain archived Windows labels; no previous gross or loss >=100 among these six arms. Distinct from a complete 504-position native Linux run. The same original two-net comparison, with references computed only over those two arms, yielded 250/250 matching original gross labels and 118/250 exactly matching losses; cross-platform CP differences are real.

| Arm | fresh gross (122) | archived gross (382) | hybrid total /504 |
|---|---:|---:|---:|
| H256 25k | 19 | 0 | 19 |
| H512 25k | 25 | 0 | 25 |
| H512 adaptive ~231548 nominal | 8 | 0 | 8 |
| H512 uniform 231548 | 8 | 0 | 8 |
| H512 balanced ~231548 nominal | 8 | 0 | 8 |
| H512 uniform 500k | 6 | 0 | 6 |

H512 uniform 500k cuts hybrid gross rate from 4.96% to 1.19%, 76% relative reduction. Uniform 231548 is similarly useful with lower node budget; adaptive does not beat uniform on gross, and prior matched historical practical reference recovery favored uniform (69/120 vs 63/120). This is **not** a fix at the original 25k node limit, not a pure all-Linux 504 rerun, not a time-matched or Elo test. No production or Lichess deployment authorized. All six remaining errors of 500k and all 25 baseline errors are directly verified using SF19 Linux on the 122 subset. See rejudge-rows.csv, rejudge-summary.json, linux-scores.jsonl and parity.csv.

## Endgame mechanism, sample 442
At 2 million SF19 nodes, d5f6 is approximately equal (forced 0 cp), while d5f4 -471 and c5c4 -531. At 100k forced nodes H256 rates d5f6 -315, H512 -320. After d5f6 a4c2, SF19 finds defense f6e4 (-5 cp forced at 500k); H512 forced f6e4 -333, H256 -302. After d5f6 a4c2 f6e4, SF19 forced c2e4 -2 cp from White's side, while H512 +340 and H256 +199. This demonstrates incorrect evaluation/search of that exchange into a pawn ending, not merely root move ordering. It does not alone identify whether leaf eval or selective search causes the defect. Two million node SF19 rechecks on 196 also included; see deep-confirm.jsonl and forced-common.jsonl. No training on audit positions.

## Reproduction
```sh
cat stockfish19.part00 stockfish19.part01 stockfish19.part02 stockfish19.part03 > stockfish-windows-x86-64-universal.exe
# From verified official Stockfish sf_19 sources, copy extracted NNUE into src:
python -c "import struct,hashlib,pathlib; b=pathlib.Path('stockfish-windows-x86-64-universal.exe').read_bytes(); assert hashlib.sha256(b).hexdigest()=='45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0'; n=struct.unpack_from('<I',b,0x30ac00)[0]; net=b[0x30ac20:0x30ac20+n]; assert hashlib.sha256(net).hexdigest()=='1a298aa575a085434d29027978dc36867fe9c5bcea9376654b7a8eba1e52dfc2'; pathlib.Path('src/nn-1a298aa575a0.nnue').write_bytes(net)"
cd src && make -j6 build ARCH=x86-64-avx512icl
```
Portable runner tools/n6_sf19_rejudge.py accepts suite JSONL, move CSV, explicit engine hash, optional JSON index set. For complete consistent 504 screening omit --ids. Use original Windows judge on Windows if exact executable identity is required. 
