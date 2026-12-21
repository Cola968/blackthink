# Lichess audit output 2026-12-21 (tools/n7_lichess_audit.py; clocks from PGN %clk, 1 s resolution)
```
archived 357; with result 346; no result 11; opponent rating missing 0
bot-reported total on Lichess profile: 350 (see doc)

version | games | no result | W/D/L | score | avg opp | performance (opp avg +400log10) | note
0.4 n4b-v5a (3140311f+0f7ad3ea) | 128 | 2 | 46/9/71 | 40.1% | 2477 | 2407 | n>=30 but opp strength mixed; CI wide (+-36 Elo approx)
0.4 n4b-v5 (2916de56+0f7ad3ea) | 45 | 2 | 19/3/21 | 47.7% | 2402 | 2386 | n>=30 but opp strength mixed; CI wide (+-61 Elo approx)
0.2 (30bccc09, no net) | 48 | 1 | 20/0/27 | 42.6% | 2127 | 2075 | n>=30 but opp strength mixed; CI wide (+-58 Elo approx)
V11+N3/0.4 (b6358abb+ae2d213b) | 98 | 2 | 49/9/38 | 55.7% | 2147 | 2187 | n>=30 but opp strength mixed; CI wide (+-41 Elo approx)
Gen13-c0 0.6.0 (197abac0+134fc41c) | 19 | 0 | 13/2/4 | 73.7% | 2315 | 2493 | SMALL SAMPLE (n<30)
no header (not assigned) | 19 | 4 | 15/0/0 | 100.0% | 1454 | 2039 | SMALL SAMPLE (n<30)

Gen13-c0 games:
  2026.12.20 10:43:37 900+5 rated Raven030 1865 black 0-1 Normal
  2026.12.20 11:12:26 300+5 rated simpleEval 2138 white 1-0 Normal
  2026.12.20 11:28:50 600+1 rated TroutBot 2275 black 0-1 Normal
  2026.12.20 11:48:56 180+0 rated KirinChessBot 2430 black 1-0 Normal
  2026.12.20 11:55:01 900+2 rated chengine_rookery 1883 black 0-1 Normal
  2026.12.20 12:11:03 300+1 rated varunswaika-engine 2359 black 0-1 Normal
  2026.12.20 16:38:24 180+0 rated PeachFruit 2215 white 1-0 Normal
  2026.12.20 16:46:49 900+5 rated dala-2000 1952 black 0-1 Normal
  2026.12.20 17:46:44 180+0 rated icarus-bot 2933 white 0-1 Normal
  2026.12.20 17:52:07 180+0 rated SkyBotinok 2394 black 1-0 Normal
  2026.12.20 17:58:04 180+0 rated PonderBot 2185 white 1-0 Normal
  2026.12.20 18:02:03 900+0 rated stickshark99 2151 black 0-1 Normal
  2026.12.20 18:29:51 600+5 rated compact256 2201 white 1-0 Normal
  2026.12.20 19:32:44 180+1 rated TonyEngine 2990 black 1-0 Normal
  2026.12.20 20:10:12 900+1 rated guitarfish-engine 2674 white 1/2-1/2 Normal
  2026.12.20 20:39:03 300+5 rated PonderBot 2306 black 0-1 Normal
  2026.12.20 20:48:31 180+1 rated DeepBecky 2649 black 0-1 Normal
  2026.12.21 08:01:05 300+0 rated KebneBot 2409 black 1/2-1/2 Normal
  2026.12.21 08:11:58 900+1 rated Angela_eng 1967 white 1-0 Normal

games with clock data: 339

final own clock (s) by category and result
bullet won: n=49 mean 38.9 median 37.0 p10 17 p25 26 p75 45 p90 60
bullet drawn: n=6 mean 81.5 median 45.0 p10 10 p25 25 p75 52 p90 312
bullet lost: n=56 mean 45.6 median 36.0 p10 16 p25 28 p75 65 p90 71
blitz won: n=47 mean 106.5 median 89.0 p10 41 p25 56 p75 145 p90 207
blitz drawn: n=10 mean 25.0 median 23.0 p10 5 p25 12 p75 37 p90 59
blitz lost: n=60 mean 79.8 median 63.5 p10 31 p25 43 p75 103 p90 154
rapid+ won: n=59 mean 223.5 median 196.0 p10 72 p25 142 p75 298 p90 377
rapid+ drawn: n=7 mean 95.4 median 110.0 p10 11 p25 72 p75 123 p90 138
rapid+ lost: n=45 mean 155.6 median 120.0 p10 42 p25 89 p75 203 p90 274

final own clock by exact TC (all results)
120+1: n=56 mean 41.5 median 39.0 p10 21 p25 28 p75 51 p90 68
600+0: n=42 mean 136.5 median 111.5 p10 38 p25 76 p75 180 p90 279
180+2: n=33 mean 78.2 median 64.0 p10 33 p25 50 p75 118 p90 141
300+3: n=20 mean 105.3 median 92.0 p10 63 p25 80 p75 122 p90 188
60+0: n=16 mean 22.1 median 22.5 p10 6 p25 11 p75 32 p90 36
180+0: n=13 mean 29.0 median 27.0 p10 5 p25 15 p75 46 p90 56
600+1: n=12 mean 158.2 median 141.5 p10 76 p25 112 p75 192 p90 316
60+5: n=12 mean 86.6 median 67.5 p10 34 p25 52 p75 110 p90 133
1800+0: n=11 mean 363.8 median 287.0 p10 190 p25 192 p75 565 p90 636
180+1: n=10 mean 39.9 median 41.0 p10 28 p25 37 p75 46 p90 56

final own clock by version (bullet/blitz only)
0.2 (30bccc09, no net): n=43 mean 72.4 median 56.0 p10 26 p25 35 p75 87 p90 157
0.4 n4b-v5 (2916de56+0f7ad3ea): n=24 mean 49.2 median 45.0 p10 19 p25 24 p75 77 p90 84
0.4 n4b-v5a (3140311f+0f7ad3ea): n=70 mean 57.6 median 44.0 p10 13 p25 28 p75 71 p90 128
Gen13-c0 0.6.0 (197abac0+134fc41c): n=11 mean 51.9 median 42.0 p10 12 p25 20 p75 56 p90 112
V11+N3/0.4 (b6358abb+ae2d213b): n=69 mean 63.4 median 47.0 p10 25 p25 34 p75 75 p90 122
none: n=11 mean 155.6 median 145.0 p10 100 p25 104 p75 222 p90 227

clock after own move N as fraction of base (median) | bullet / blitz / rapid+
  move 10: 0.81 (n=109) | 0.79 (n=115) | 0.75 (n=111)
  move 20: 0.63 (n=105) | 0.59 (n=105) | 0.55 (n=109)
  move 30: 0.49 (n=89) | 0.46 (n=97) | 0.40 (n=103)
  move 40: 0.38 (n=71) | 0.34 (n=88) | 0.29 (n=88)
  move 60: 0.24 (n=37) | 0.22 (n=53) | 0.16 (n=41)

losses with remaining fraction of BASE time (final clock / base) above 20/30/50 %  (result by mate/resign: unused time)
  bullet: losses 56; >20%: 48; >30%: 34; >50%: 22
  blitz: losses 60; >20%: 46; >30%: 29; >50%: 11
  rapid+: losses 45; >20%: 17; >30%: 12; >50%: 0

final fraction vs game length / opponent strength (bullet+blitz, median fraction)
  own moves 0-40: n=69 median 0.62
  own moves 40-70: n=98 median 0.31
  own moves 70-1000: n=61 median 0.21
  opp 0-2200: n=101 median 0.42
  opp 2200-2600: n=55 median 0.29
  opp 2600-4000: n=72 median 0.33

per-move clock use (bullet, first 30 own moves): median clock drop per move incl. increment, in ms, per TC
  60+0: n=405 moves, median 1000 ms, p90 2000 ms
  120+1: n=1540 moves, median 3000 ms, p90 5000 ms
  180+0: n=364 moves, median 3000 ms, p90 6000 ms
  180+2: n=801 moves, median 4000 ms, p90 9000 ms
```
