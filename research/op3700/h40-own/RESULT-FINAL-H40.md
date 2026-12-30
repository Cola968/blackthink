# G4 own H40: both fixed segments finished, matched experimental arms only

All planned 75,000 fixed 40k attempts complete, across 15 batches;
all 15 independent proofs passed. No third pool; CPU7 released.
Native G3-E04 H768 own net and teacher used unchanged, book OFF,
one thread, default16MiB hash, cleared TT/search histories for each
new label, exact full legal original source history and natural terminal
result. No source/weights/labels from other engines. No training,
no mass replacement, no main, no Champion, no local/paid resources.
Budget 0 €.

## Actual compute and labels

| Segment | Fixed static candidates | 40k attempts | Admitted exact40k | Search rejects | Attempted native nodes | Search wall sec |
|---|---:|---:|---:|---:|---:|---:|
|1|100,000|25,000|24,544|456|999,971,567|1,153.159|
|2|200,000|50,000|49,027|973|1,999,900,735|2,544.396|
|Total|300,000|75,000|73,571|1,429|2,999,872,302|3,697.554|

Static rank wall 596.112s for complete 300k (segment1 218.536s;
segment2 377.576s), independent rank/row QA additional. Actual node
throughput ~811k nodes/s in the measured search wall; ~19.90
admitted labels/s (~71.6k/h observed, not guaranteed). Search
wall 61.63 min +9.94 min complete static rank; independent
verification/archives additional. Admitted 73,571 exact 40k rows,
no accepted node exception; held rejects not replaced. Segment2
50k unique roots, disjoint *entire* first100k pool; zero initial
known union/sealed/18 smoke source GID/root-depth overlap.
Selection independent random controls reserved before scores:
segment1 20k hard+5k random, segment2 40k hard+10k random.

SEG2 batch1..10 admitted: 4803,4882,4916,4923,4919,
4915,4912,4918,4921,4918. All verified exact source/selection
and output records. Segment2 admission hard39,184/40k,
random9,843/10k. Rejections: 567 exact40k misaligned CP,
232 exact40k aligned mate,168 nonexact node aligned CP,
5 short/nonexact mate,1 nonexact misaligned CP. No conversion
of mate to CP, no clipping/rescaling; original natural WDL
preserved, only CP bytes in H40 arm changed.

Among SEG2 admitted, hard mean abs(new−oldCP)49.53cp,
median34, control35.43cp, median24; strict sign changes476 vs137.
Old static-vs-search discrepancy by deliberate selection:
hard mean229.80cp median191, random90.00/64. This is measured
label-shift magnitude **not evidence that labels are better**.
Independent AG03 diagnostic found actual stored old MAE43.72cp
vs cold H40 MAE44.14cp to own200k ref (gain -0.42cp,
CI includes zero); fresh cold comparisons support deeper search
in a different source context, warm replay further shows context
matters. Therefore do not replace original labels wholesale. Use
only matched OLD vs H40 controlled experimental arms if owner and
holdout requirements permit later.

## Final exact holdout crossjoin and separate matched A/B packs

Actual latest prospective scope:
- Base current post-generated-smoke known union28,848,045 digest
  SHA0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720.
- Combined root-depth+pawn44,487 exact source paths
  SHA3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67.
- Combined depth+warm47,299 exact paths
  SHA56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f.
- Entire18 smoke,128 depth/warm,1,000 sealed sample source GIDs
  SHA d8bb0c49… /64ecac20… /95ecd643… (full pins in receipt).

Independent exact merged digest proof: 91,766 distinct additional
exact orbits, delta90,496 new digests
SHA633fc8696e3eb8a1589189bdb9cdc86836133d74a8f57c7b25c2366b183dfc55;
merged28,938,541 digests
SHAdbfaac272166416d1b9ba2381bc286dbfc932f0edb4b8efe00d81b9c3a52623f.
Equivalent conservative digest masks vs separate exact path checks on
all75,000 unique attempted candidate roots; no digest alias difference.
Proof SHAc89a70017f53b07de599ee856992ff647d5a7e00cce7ddee920f52d9e76a3307.

Actual posthoc held **651** of 73,571 native-admitted rows, without
substitutes:
- Segment1 303: nine known union+whole smoke source GID, 294 combined
  depth/warm path+whole128 source GID; retained24,241.
- Segment2 348 combined depth/warm path+whole128 source GID;
  retained48,679.
- No additional root-depth/pawn or sealed sample hits.
- Total final **72,920 exact matched rows in EACH separate arm**:
  hard58,306, random14,614; original source10k36,709, source20k36,211.
  Each matched board/WDL/STM/GID and source provenance identical;
  new vs old CP changed on69,992 of72,920, other2,928 exact same CP.
  Independent final actual record readback60 shard pairs,
  zero nonCP bytes mismatch, zero duplicate, zero known/path
  overlap, zero whole held GID overlap; all 75k attempts independently
  disposed (1,429 search reject +651 posthoc hold +72,920 matched).
  No training release: historical and any future Opus additions
  must be re-crossjoined before actual use. Never append both arms
  to a single training dataset.

Final receipt SHA8b0e7e94fce160adef5e33d2fc14a552d3e4599e0cbdee7c55f3be02bbdcab92.
Independent terminal proof SHA62e3147353395902194f216dcb883334e8793ba175a9745bf0301dfb216720d8.
H40 manifest SHA5272aa6acd5e79c54e2fd79b8b71cf12319907737fcb34ef5480a0285710abd6.
OLD manifest SHA6ca995f3bbdd896f2374961f7654696f9eaf0d7d78322e63a37b580bd3678ce2.
Final keys SHA071a4dabfd5868aa20487084525ef681ad0fee255213cf97392db6aa2fed408f.
Source replacement IDs SHA840378fa3f9010707f5206531a90c0ac45dfe1aa68b66d98e1ff74acc26e9f7a.
Held sidecar SHA679359a525d482497784f09da01adbee17827bcb71cd04debbb7de63e60bccd5.
Full proof, source verifier, per-batch immutable outputs, separate
matched arms, row provenance and exclusions preserved privately;
OLD is control, H40 is treatment, not a released dataset.

## SEG2 private artifact pins

Pool/score/selection archive SHA8eeb62dea158aefd4c573378f7c46a40d39bbe5d613d0a1f578a2afba7375a13;
fixed pool a4734c5412fc3ae3bd97da592e7672f0b4e65b3222e35d5d473f918735b5a1f0;
static8c09a4155932cdb12d5936eb60b6fee488587628611ee9b2398657d7035e161f;
selection ce673390cdc8749dd4de8f5c25aa44b41cf9d3b404a37572667bb6fcd3e2b5d9.
B1 SHA60360a259774f4b8f7367be41d82f817ee46a855e49b116d94c7f881125927e9;
B2 d95681b7690b09650fb196d064eb1e04671ea8ec1ae172b20da5dd52ab619c54;
B3 ad17d501daa2a88ab6d308c236507629ff3e283143d0f4a36948518cd5597f42;
B4 d41172fe6273f6575d3b1197047bcdb2594c5a9eee4e4b2975d79df10323de57;
B5 7c98a9f4c97ff60522fa7b42ae2577435c769d1b09f56f6e51ab4b73879cec01;
B6 603c121013d614654f1fcfc5b2334afd8bec86957c1c0951278cbe1f08e3448b;
B7 eab78cf66dc2b81f1c95a06c225b3879f1a56ffe523230b702e21b93941eb411;
B8 406c7c36bbb601b5ac9c1c91c371bb17736b41ac37a2149ff188897a2d99a36b;
B9 0e809d3109fb7f00173ddb2650b534aab9d871a4736a0399d6bed0d1134eff98;
B10 2a622e1073bf31d36279f9489bac67622eea4e10792797b9fe1ec9f7c2f35b9e.

Final private matched archive SHA256 1552aae089004a724ef14d96a30c51396fbcc11a563f30cae348ef4523713be4.
