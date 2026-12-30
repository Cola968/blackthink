# OP3700 historical holdout recovery, checked 30 December 2026

Private filter-only audit, no training or source data promotion. Cloud only, zero budget. The immutable original snapshot is 2,744,065 retained rows; membership checks refer to pre-N4/N3 research-1143 gate and original A+B+C sorted u64 digests. All orbit IDs are four-symmetry piece/side canonical identities; they intentionally ignore castling/EP/clocks for conservative contamination exclusion. Per-file counts overlap, do not add them as unique.

## Results

| Scope | Archived records / sources | Legal plies | Distinct orbits | In prior ABC | In current 1143 | New not covered | Exact original row matches (new) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen source ZIP 58 PGNs | 24,218 games | 3,127,994 | 2,583,678 | 2,583,678 | 2,583,678 | 0 | 0 (0) |
| N4 orphan checkpoint 2 state/2 ckpt JSON | 320 games /160 pairs | 52,098 | 46,219 | 3,694 | 3,801 | 42,418 | 111 (108) |
| N3/v04 calibration + diagnostic 29 files | 517 PGN records; 1,198 opening paths;49 FEN rows | 77,068 | 62,468 | 4,421 | 4,487 | 57,981 |34 (31) |
| N6 diagnostic 2 files |540 FEN rows| 0 |540|540|540|0|0 (0)|

All audited moves legal; zero PGN parser, illegal-move or post-automatic-terminal flags. N3 includes one byte-identical duplicate PGN file (one game); all key sets globally deduplicated. Source PGN records not globally deduplicated by game, and recorded result/adjudication accuracy is not asserted merely by legal move replay. N3 historical PGNs contain six time forfeits; keep their actually played trajectories EVAL_ONLY, never use their WDL as teacher labels. Root independently reconstructs actual gate union; N3/N4 counts above are both against same older reference and may overlap. Do not sum new-key or row counts without exact union.

- Source ZIP actual SHA256 1aa15932104caef11a5272cd9f633f4ba3541a2a839426b3fab52ae58b0c1d06. Full sorted hex+LF key set SHA5ff65f4cf846b731c3c44a76b773cea3e74a92db6929d66447021952d0cd1bfe; 27,272 parity checks against exact reference encoder. Private reproducible script `tools/ram72/night/audit_historical_source_pgns.py` commitdf0721a0989c8462a2b31cc6b989629862751023.
- N4 private commit40b9e3b9becfebf0b85e5f15452049174bb8df96; checkpoint state SHA and per-game verification in prior holdout followup 666db1918b84dde44d72c4c5db1c3d23c7450765. Full key SHA d4219639d94fcaea7a771f65e276560d024357dbdd8124ae71c9fa4dd9eecf6f; current-gate missing-only SHA8eccdf1197b943c1331f014475f1559e8461684bd251805f14f6daeab52c9e92. Script61accee68316366f354684c328d76360d497dd66. Scope explicitly partial; final campaign beyond checkpoint not recovered.
- N3/v04 paths pinned to commits10884c1785c55b010c1733b178bbef627bfa5892 and b7978fc4381f367347351bd287ad3f7ff91ffe19. Exact per-blob SHA1 verification and bytes before PGN/FEN processing; 641 independent fast/reference encoder parity checks. Full key SHA b3f674a318700a9f8c0c56e2a1d0115a9b05e65c0264e26b87a187e5229da8d8; missing-only SHA b32cf071d0d47a5348935ca5842e0cdd0551a211441b89f4b67d668580fbfce7. Exact manifest inline and reproducible script `tools/ram72/night/audit_n3_v04_historical_holdouts.py` commit525f1a0afcda539204d4bf829da4f9d8d1de1d40. All12 dedicated N3 endgame holdout root orbits were missing from old ABC and 1143; three frozen complete opening lists were already covered. Input PGNs and FENs remain private, filter-only.
- N6 exact study512 commit74592dfaecb4110ca39b646e90dc2f90a3079eb3, path docs/V0.5/artifacts/n6-budget-study/study512.jsonl, SHA7b097b72cfb8ce7ebc98c125e295e61981d7c21e716c2db1cf7f373d0df0a325 (512 distinct roots); n6-diagnosis positions commit46451bbbc0beea144baac4f26750f65519c2568f, path docs/V0.5/n6-diagnosis/positions.jsonl.gz, SHAa27ba36f52104f4059cbfd88e12d168152f32bdd42b57cf8acf1121f024cf2df (28 distinct roots). All540 already covered, zero original exact hits. Full key SHA80ddbe112ff26ff00f9d143288a7cb752ee6435675852047bb6481c4f855183d; script1268ee7ad9a690e5728e01bb9ac0a9b15a34ddf5. No foreign labels or model imported.

## Current hard unresolved list (do not promote training)

1. Exact independent unfinished December23 test set: explicit missing entry in historic holdout manifest at 8f4f6dd4d44cad9e86868fb6b72f8fb9e12c93f2 (docs/holdout/20261223/manifest.json blob ffbea33146979695b6770a614168e4d1c67dbbbb) and Claude private issue57 comment8181234511. Later broad empty missing_local_holdouts field does not enumerate that set, and no bytes/hash/identity or credible empty-set receipt. The December23 private Library metadata date search returned42 items and only1 non-image generic markdown title, no identified test set/archive. December24 metadata returned GEN17 files and Nachtbericht, no independently identified Dec23 set. Do not conclude it was empty, lost, or recovered.
2. Historical UHO exact file identity: candidate official UHO_Lichess_4852_v1 verified 2,632,036 EPD records and 2,609,759 exact orbits/zero original matches, but historical source-book filename/hash not confirmed. EPD cannot recover trajectories of old lost match PGNs. Need authoritative exact old book hash/version or signed equality receipt.
3. Historical PGNs no longer stored and unenumerated local or branch evaluations: new N4 and N3/v04 gaps prove absence of explicit older state paths matters; N4 two checkpoint sources stop at25 and135 pairs, not complete final runs. Remaining Gen16 / R0 / R3, older release/SPRT raw records, unknown local evaluations and later matches need exact provenance or explicit source loss receipt. The 58 covered source PGNs and two N6 diagnostic sets are now proven, not a substitute for missing sources.
4. Op3600 continued calibration: Claude issue57 #8216632712 exact requested actual playon.jsonl with 343 original PGN indices and continuation UCI sequences, SHA/config/time/fault receipt. Last inspected issue comments through8218229368 show no new Claude source handoff. The report-generated games-real-end.pgn only edits Result header, no real continuation move path. Original 512-game PGN reassembled earlier is covered but does not supply new played paths.
5. Any additional post-Dec29 10:00 evaluation games and independent earlier private cloud test paths not in current digest release. Historical Blackthink night report from24 Dec (private Library markdown) explicitly mentions exact final2,048 game records retained in private Kaggle notebook `maxsedel/blackthink-private-h512-40k-confirm-2048`, plus prior seed and adaptive cohorts, but no raw verified files in current GitHub/Library inventory. Require exact protected fingerprints or read-only approved existing output materialization and path replay; do not infer absent from gate simply because raw not currently available.
6. Tier C owner-PC inventory claims 271 match PGNs/143,271 games and named sealed600, positions512, set.npy, own label study, endgame suites and opening lists via digest receipts; known-scope digests remain protected. Missing file-level roster and no full source identity proof for all historical games. Local PC access explicitly prohibited here; no local action. Claude/user may deliver exact private per-source manifests and bytes/hashes. N6 512/28 actual covered proof above is specific and does not prove all historical source files.

Separate provenance integrity and full holdout gates, do not confuse known-scope quarantine with training approval. Even if independent test cohort can be newly frozen, it cannot retroactively replace missing historical scope without an explicit changed owner protocol. No KZ-Lite/P0 training or Champion promotion.

## Exact audited frozen-source per-file checksum and coverage receipt

Paths relative to ZIP member root `blackthink-n7-3c6515c8/docs/test-logs/`. All individual feature keys present in ABC and 1143. Each row lists full source member SHA256 and counts.

| Relative path | SHA256 | Games | Plies | Exact distinct keys |
|---|---|---:|---:|---:|
| v0.2/match_vs_sf16_elo1320.pgn | f9b465fa1d00cf065aa00a4fe02aec3a4db9f1bd1bb91de34bba2df9ed5bfdad | 10 |727|701|
| v0.2/match_vs_sf16_skill0.pgn | b5e1bfdb903b9311aa1089b6af8c0b2805a0c9cfafd839e7db60b0f5d0d240b4 | 10 |685|663|
| v0.2/selfplay_ponder.pgn | 245e8224ad3f020eeb9e4348fec727bb19cf43222bb2002f77c118a0a8ebc4cb | 4 |472|426|
| v0.3/matches/A_s1_vs_v02.pgn | d49bc72ac5caa7b2dd3997ca98f8d6b553f58b24046e33a3d0312a9b8f613ce5 | 200 |22310|17091|
| v0.3/matches/A_s2_vs_v02.pgn | ddf96963714e0082499c15119b2822a662854157698e040546731acf20cf740a | 200 |21588|19380|
| v0.3/matches/A_s3_vs_v02.pgn | b9ba98c8aff2d8488f2a86730be9e40837b154ee01107a26220e96e9775f3a8f | 200 |23430|21521|
| v0.3/matches/A_s4_vs_v02.pgn | a8fff83118f2681ff17d0306fd55f1872db735468de4f26395db1be7b986356e | 200 |23240|21285|
| v0.3/matches/A_s5_vs_v02.pgn | 44e68eb6c020c6bb68842680037065d52b47002d4d4058cdae8350c927696741 | 200 |23678|22074|
| v0.3/matches/A_s6_vs_v02.pgn | f0cd71bde0e53756aef4b3260e667b36d0adca5eb5063d678ac6a5d13d2c3328 | 200 |23525|22072|
| v0.3/matches/B_s1_vs_v02.pgn | 4070abd22666c42c3355b4eb82ed639b39096d4953b62b443d3bd8f1e4047e5f | 800 |90346|65732|
| v0.3/matches/B_s2_vs_s1.pgn | b0a23b1b72a6171fcae85919585e1ae0ea32f153d852977fb1e26f5ea8f0860e | 182 |19689|17552|
| v0.3/matches/B_s3_vs_s2.pgn | ea77e39ea2bc08318474d0fcb4089746ea31da667427905927de211824e5d3d4 | 422 |46621|40179|
| v0.3/matches/B_s4_vs_s3.pgn | 216c982d9ca2187af195501215a893a7736f75b6e8b44bd3e201207b65fbaf81 | 768 |91141|78224|
| v0.3/matches/B_s5_vs_s4.pgn | b587c2457cb8e1c18a91f840bdbf1700666a495f1f8ced9156b99046c3e35823 | 464 |55273|50313|
| v0.3/matches/B_s6_vs_s5.pgn | 6e50882861d5c7921c89d48170d5ace54ad0da041475711a8e131f3d418d1a21 | 82 |9859|9219|
| v0.4/matches/C1_rfp_vs_ref.pgn | 41675b095171faae1d9446deca7f21dc48af9c10abec6cf5aa807f0872da31aa | 318 |40333|37013|
| v0.4/matches/C2_seeq_vs_ref.pgn | 885e778ab3adc512e5c5409db993923f0ec309df52cea03b7403fbd4178f329f | 114 |15233|14253|
| v0.4/matches/C3_seeo_vs_ref.pgn | fdf201af569d36d8cb28a1afa7af2eccf623e919e872be146ea7c5d6073d1cc0 | 140 |17431|16279|
| v0.4/matches/C4_hist_vs_ref.pgn | f410433df65cd8cdd69f3f66ed2bafc73f0e11659a29c99180ad88feb2ff549e | 96 |12336|11516|
| v0.4/matches/C5_cont_vs_ref.pgn | 79184e94a49eb4c89a11b6cdb42b5fa17a14e1bf7ca45a88fed946f15de06838 | 82 |10975|10340|
| v0.4/matches/C6_lmrh_vs_ref.pgn | 7344ad18bca6e4bb1590df4dcb97a8a6e56ecd932c81d84d45556432ef5e3b79 | 144 |18642|17481|
| v0.4/matches/C7_sing_vs_ref.pgn | 0b1432610d285132d707f1581515d7e8f4e923cb091448c81a5b3adb6820baf7 | 24 |3072|2905|
| v0.4/matches/F1L_f1_vs_ref_10s_fresh.pgn | 5a3f7c5b8613b7f98f5ab42c5e332681c3cf6b02f082f2409cff3ba4ef6e713f | 96 |11596|10796|
| v0.4/matches/K1_rfp_vs_ref_fresh.pgn | 53ff6fe73e22adec65561a4b571529fdd6b2b092fbfed001255a068288b1476d | 618 |79331|72471|
| v0.4/matches/K2_seeq_vs_rfp_fresh.pgn | 473b6084d8b42d03a64abd38be74f5df7655bfccb890c3d60d2c70bf4d96bc13 | 800 |103952|95462|
| v0.4/matches/K4_hist_vs_seeo_fresh.pgn | fa2d0da4622f4942ab263c432fa1432f8dc748eec2e1707c5b180750c6a348bd | 800 |104226|95965|
| v0.4/matches/K5_cont_vs_hist_fresh.pgn | e13786ba16751b7286170e9892f9b86a7e11aebdb4ecda0f7f9bf72218d1f708 | 800 |105964|97193|
| v0.4/matches/K6_lmrh_vs_cont_fresh.pgn | 744e51c63548e002d85b7ec7048881a8ca7064c520553725f7b9232e0658971b | 800 |104799|95587|
| v0.4/matches/M1_rfp_vs_ref.pgn | 07dc34018704d78371a5d441e802b348d5eeb2308ea46fedc8e0e3a441bdbee4 | 322 |41564|38201|
| v0.4/matches/M2_seeq_vs_rfp.pgn | a173e7898933f6781ec301b30a94f3080c5d949008cb8872c757eb75f76208ca | 520 |69563|64151|
| v0.4/matches/M3_seeo_vs_seeq.pgn | 48905305720af175c5c4c89bd54d2cedb3412f2a139a9bd6845f00a9bcfbdb0e | 800 |105270|96620|
| v0.4/matches/M4_hist_vs_seeo.pgn | dec7c53f7f12e6994c685f292f3bcb19d55f8bfdffaaef77a9f6eab10358104c | 800 |102898|94644|
| v0.4/matches/M5_cont_vs_hist.pgn | 51c6f983dfcf9d3acaa73da93bd416116b1c4bb46230a06b9e8f0e95c2c984c0 | 772 |100597|92228|
| v0.4/matches/M6_lmrh_vs_cont.pgn | a1b0563c0a825098d9046346944227a5a599160d734cde49d17855059af04198 | 800 |103954|94123|
| v0.4/matches/M7_sing_vs_lmrh.pgn | b282ebe05be24491515982e04d6edc273b8f4fdaf536ec7a1036ab2d9dd7099d | 800 |105292|94625|
| v0.4/matches/M8_corr_vs_sing.pgn | 3c9b4aa1327c163356b7a7781b149f43b145f0053dc0899c244e580ee14b946c | 800 |104072|94094|
| v0.4/matches/P1_base5_vs_f1.pgn | d2fd015c67d7ae3ef9d83dc62f3a497ec345057ec77fcdda42c0f6136aa64afb | 800 |105761|96881|
| v0.4/matches/P2_base5_vs_f1_fresh.pgn | ab97e5c86c54c452cd0470467e129fbc87c5a2d3fd2db2386b9d9205c9db5d03 | 800 |105573|96793|
| v0.4/matches/P3_f1_vs_ref.pgn | ce0c0aaeb4947072855b749b8c72aa84fbf417e7d80c0bd1038fa9d56903ec4e | 116 |14024|13084|
| v0.4/matches/R1_base5_vs_ref.pgn | 6f5f8fd96ccd0bb194b55a0721936e14d387e93610584e48754c23ad01796e21 | 200 |25525|23834|
| v0.4/matches/R3_capt5_vs_base5.pgn | d4fb2cd3e6183afd7dbc893324834b7e2470edd04037c9b5fb06d26dea88b7ed | 800 |105695|96344|
| v0.4/matches/R4b_cnt6_vs_base5.pgn | a8500dde7432a073734a596d6a741203f62cc20c4ccdcb1dfeaa4e4b68068b05 | 800 |103879|95000|
| v0.5/matches/N1_n1_vs_seeq.pgn | c757d9f5367e02c9c12f0958ef5222dd2b5019a5ddbfd5e0709c3b0aafc303b6 | 230 |30600|28962|
| v0.5/n3-selfplay-pilot/n2-fixednodes.pgn | 1c7d17d7792c1ab4c15f2751fab1208089ec4861f069f9d8c4bc92afa4de0095 | 200 |23256|21890|
| v0.5/pcr/B0_vs_seeq_10p0.1.pgn | 3b3e9549385af57a7b000cb81cbb9e96bad8eefdc119b93128eb61aa3f5918bd | 240 |34489|32725|
| v0.5/pcr/B0_vs_seeq_3p0.03.pgn | deea5814d8df555296f8944abf045380626f159f781756fc2b0e981e30b64c84 | 490 |65782|61758|
| v0.5/pcr/D2000_vs_seeq_3p0.03.pgn | a89e646e9e686b525b6a46858fae35dcb68c45020e6eb31b788c261940fad3f0 | 342 |44738|42307|
| v0.5/pcr/D8000_vs_D2000_3p0.03.pgn | a85e86791d481dd6d0a7d2c22d0384349a6adec825454c1b5c973d35b96cca85 | 800 |113526|106538|
| v0.5/pcr/D8000_vs_seeq_3p0.03.pgn | 271c55ebe72f0618395a74b115c798924951faf9f3a9a55b00cbe3c3bd860d45 | 474 |62670|59136|
| v0.5/pcr/N2_vs_seeq_10p0.1.pgn | 4560a67e1fa59c133c4ccbf2672c78fa5de6306f07ec26bc61dcbb3773816a15 | 166 |23156|21879|
| v0.5/pcr/N2_vs_seeq_1p0.01.pgn | 6823270ea4421c90db027e22824ee5b893294d45557f01f21bfdfff5a19eed34 | 380 |49995|47064|
| v0.5/pcr/N2_vs_seeq_3p0.03.pgn | f2514e700b913b2efaf51613172e0423c94d1ba6023b142d86bb35adb0d165d9 | 256 |33995|32066|
| v0.5/pcr/P3_vs_B0_3p0.03.pgn | 0187742624e398a9daf5aa98882c025934c0c4f6847436f837cc7ef3d44ed1ac | 800 |112722|105963|
| v0.5/pcr/P3_vs_seeq_10p0.1.pgn | 8342bc3f0793efdcfd3e87d88dadd84f556aa63ccfabc9da1db612e22fabbcbc | 240 |33788|31990|
| v0.5/pcr/P3_vs_seeq_3p0.03.pgn | aca6311249602ef7e8973a30f15da3c77ae119b9a4d7ca0d6875624a6620117a | 800 |104443|97942|
| v0.5/replication/R1_ptq_best_vs_seeq.pgn | 42d7196c89cb2816c6f648b9dc0db1799b5d02f22eedd0bf6a9226689134b8ab | 212 |28041|26575|
| v0.5/replication/R2_qat_best_vs_seeq.pgn | bd8948838591c2bbedc54b9ac923544402f15f12e4fffbd28b634db075618a0c | 420 |56596|53224|
| v0.5/replication/R3_qat_wd0_ep25_vs_seeq.pgn | fad2bb03246a8903571df3c236369f2ae81483e03e2e01491bdab6828520b28f | 264 |36056|34089|

## Exact audited N3/v04 per-file receipt

Counts before cross-file dedup. PGN records, opening paths, FEN rows distinct fields; plies include opening paths. Scope is EVAL_ONLY.

| Path | SHA256 | PGN | Openings | FEN | Plies | Distinct keys | In ABC | In1143 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| artifacts/n3-direct-calibration-20261209/corrected/games-01.pgn | f0a39d1cae11198c2c74cb2f5167662473e3e04566e99632ce4ff0670f4e546a | 40 | 0 | 0 | 5663 | 5314 | 202 | 212 |
| artifacts/n3-direct-calibration-20261209/corrected/games-02.pgn | be0a0a2b3dd472b3f8e54e3f148b437335afe4d82308ad828d51b9ee32ab2d29 | 40 | 0 | 0 | 5919 | 5555 | 278 | 290 |
| artifacts/n3-direct-calibration-20261209/corrected/games-03.pgn | 5828c31aaed7b1bb25223883cf8d23681403c7d7a4c277d48f15c92887e16104 | 40 | 0 | 0 | 5683 | 5290 | 247 | 260 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-100000.pgn | 6b0167cf6baa9321f19309948718117094a55f51cddbf60beedf9d9ef3503046 | 1 | 0 | 0 | 100 | 90 | 2 | 2 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-20000.pgn | 2c52f047d1e1da29b015aa5fbce5f14cb115e28f8444dbd47a0a0d3ead7f8507 | 1 | 0 | 0 | 100 | 95 | 4 | 4 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-4000.pgn | 4af4de512d03869ed023f855aedb94afbb7c64d33e675c44425a4540179d56f1 | 1 | 0 | 0 | 101 | 93 | 1 | 1 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition.json | 92e7afd9107072d0f6d15e775eb13850a94fc5459f9072a073a326ca82347968 | 0 | 0 | 3 | 0 | 3 | 1 | 1 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-100000.pgn | e14fd95f8cdd003cf59546cee70087e738415166248f571963d61fec14f14a5b | 1 | 0 | 0 | 15 | 14 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-20000.pgn | 4b696021085369b23f1218410926299a67e3f3187d191a554e2c66804520efb0 | 1 | 0 | 0 | 99 | 94 | 4 | 4 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-4000.pgn | ede95bc295fa0d39c9d84d164d56fb9a9f3d2e3c2bd9f31615b5f3873ed7664b | 1 | 0 | 0 | 65 | 61 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline.json | 7246113840b0c6f1ed81ea3b7a0861552ad74018c1d0d58d485932648401a2e9 | 0 | 0 | 3 | 0 | 3 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout-fens.json | dcb75ae4fb84d18efe168be660bc94d176f97994f968ac2355f8542b66a0e7cf | 0 | 0 | 12 | 0 | 12 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout.json | e2f1a5f107e4e5915effde89e4168aae204c7d94eb29d17e7df7e82a29f2835e | 0 | 0 | 24 | 0 | 12 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout.pgn | abe5785ef35e562bfa29cd8b9f102f56668ee21e34900e2267e1baa90e38d45d | 24 | 0 | 0 | 1430 | 1173 | 57 | 57 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-offline-corrected.pgn | 746d211bdd31174b972c3ba9b7533f243257881e2a6030d809eb290218a6765a | 1 | 0 | 0 | 30 | 31 | 2 | 2 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-offline-solution.pgn | 746d211bdd31174b972c3ba9b7533f243257881e2a6030d809eb290218a6765a | 1 | 0 | 0 | 30 | 31 | 2 | 2 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-regression.pgn | a8d3fa7f308ac2ebd82bb7fc8f1398da1e74345aae1250d77817fb51d116a87a | 1 | 0 | 0 | 238 | 235 | 21 | 21 |
| artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-tablebase.json | d62c84d70aaa6ee505657cca03f84e56b2072937b04eca045312c28c2670d0ad | 0 | 0 | 7 | 0 | 7 | 0 | 0 |
| artifacts/n3-direct-calibration-20261209/games-01.pgn | 200a115085ba543cfac0b9865e25079a4e7cdc10850c569844d3479b022415d8 | 40 | 0 | 0 | 4754 | 4412 | 149 | 158 |
| artifacts/n3-direct-calibration-20261209/games-02.pgn | 363118eba7eba71f2d7a94784f996b633bdcf179807d369d696a9d5b534f906c | 40 | 0 | 0 | 5586 | 5259 | 222 | 230 |
| artifacts/n3-direct-calibration-20261209/games-03.pgn | f6586b77d86f0e9b3ab517e180125338d0e90a1b06e8900a762b51b4574bfa3b | 40 | 0 | 0 | 5488 | 5130 | 212 | 231 |
| artifacts/n3-direct-calibration-20261209/longer/games-01.pgn | 9bb49765da020e698c2e731bdb813449c7a324703c0117c9bc4e46a2b1aa20b3 | 40 | 0 | 0 | 5008 | 4670 | 159 | 165 |
| artifacts/n3-direct-calibration-20261209/longer/games-02.pgn | b4cbe4295ddd712dc7d868b2e233135e226b183ee2af2fce9576846adc978770 | 40 | 0 | 0 | 5278 | 4940 | 192 | 209 |
| artifacts/n3-direct-calibration-20261209/longer/games-03.pgn | 0508a3fe9168daac7af8c21b00911f67eb3090724b8f0757903af99f478626ed | 40 | 0 | 0 | 5459 | 5103 | 170 | 177 |
| artifacts/n3-direct-calibration-20261209/openings.txt | b8615e556f710fe0948e84fedea0df223547a316f076c7c0a8dc739fe7466304 | 0 | 400 | 0 | 3200 | 1782 | 1782 | 1782 |
| docs/test-logs/calibration/pilot-20261207/games.pgn | ece572a7033d93bfcb42425fb05c461b60f5f9e3c5823ba68fcf4b59f6f6e7c2 | 24 | 0 | 0 | 3037 | 2771 | 67 | 80 |
| docs/test-logs/calibration/pilot-20261207/openings.txt | 0ed2abc9243280fdb5d88b0b6ae25b6888b9a4e93cc79de15ab1217595d28245 | 0 | 400 | 0 | 3200 | 1811 | 1811 | 1811 |
| docs/test-logs/calibration/v04-seeq-20261207/games.pgn | 276389dd24d5a7bf1f244e73f10ba50ff915c3d810520e8dd716228ce7e3811d | 100 | 0 | 0 | 13401 | 12217 | 445 | 449 |
| docs/test-logs/calibration/v04-seeq-20261207/openings.txt | 2e85768012ba7268f67822d1312251dfbbeff125d32bc3b5e75c7f62de409584 | 0 | 398 | 0 | 3184 | 1802 | 1802 | 1802 |
