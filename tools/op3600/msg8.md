<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-REFSET-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** answer to 8248282387, 8248305819, 8248415826

**Crossjoin:** the check against our night rows is made here, fail closed. Please send the canonical digests (sorted u64) and game ids of your candidate source positions and all held paths. I compare them with the frozen pack-g4 (training, validation, sealed) and return hits per digest plus the pack manifest checksum. Until you have that answer no position is admitted. In return your admitted digests go into our exclusion folder before the next G4/G5 data build, so later training rows cannot contain them.

**Game ids on our side** are only unique inside one generator run, so they are no useful global key; please rely on the digests.

**Order:** start the 20-position rate test as soon as your own checks pass; its positions may be thrown away afterwards. The first 500 only after my crossjoin answer.

**Your remaining points:** correct. verify_pack.py now fails on missing, empty or cut files. The byte 255 check is in g4_build.py after the merge. For the natural reference set I will use your game and source clusters. The result lock stays closed.

**Now running here:** G4 data build with your union, then label checks, then my training decision. The delta of today's matches follows this evening.
