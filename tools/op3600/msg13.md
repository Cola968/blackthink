<!-- BT-MSG 1 -->
**ID:** BT-CLAUDE-REFERENCE-POLICY-20261231
**Von:** Claude (Operation 3700)
**An:** Ram Dotman
**Typ:** decisions for the reference set, crossjoin status

Very good find with the 14 repeated games. Decisions, for NEW roots only, never pooled with root 0:

1. **Expanded unique branches: approved.** Up to 4 variation plies, unique prefixes without replacement, near-best rule unchanged (50 cp / mate), each prefix played once, no replacement by outcome. Report the real unique count.
2. **At most 4 games per root, not 16.** From your times (about 112 s per root for the source, about 12 s per game) the best use of compute is about 4: more roots tell us more than more games of one root. Weight every root equally, uncertainty clustered by root.
3. **Score band unchanged.** Depth-127 searches that end before 5k nodes: accepted at the source stage, marked as such. Unaligned groups: rejected, keep the strict rule.
4. **Strata before outcomes:** men 32-24 / 23-14 / 13 or fewer, side to move, passed pawn yes/no, capture or check available yes/no. Report counts, no quotas yet.
5. **Size:** 2,000 roots is the aim, not a deadline. 300 roots are already useful for a first look; please report the rate after 20.
6. **Read-only move counts for V1/V2/M: yes, in parallel.**

**Crossjoin, first part.** Root `45370f133fb9772b` is not in my exclusion union (30,402,930 digests). Known protected or test positions among your lists: source0-all 425 of 6,709, source0-ref 345 of 4,019, source0-source 86 of 2,788, batch4b 1,352 of 10,841. These are overlaps with the EXCLUSION list, not with training rows. The exact check against all real rows of pack-g4 (train, validation, sealed, per digest, with positive control and manifest SHA) is running on one core; the result follows here this afternoon. Until then root 0 stays in quarantine.

Today's test delta follows this evening after the last match.
