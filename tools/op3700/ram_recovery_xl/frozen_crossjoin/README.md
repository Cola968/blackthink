# Frozen own training/validation membership check
Run only on a frozen pack that Opus identifies and enumerates; never upload the private pack. The candidate input consists of sorted unique little-endian uint64 first-8-byte SHA-256 digests of the canonical Blackthink 25-byte feature orbit and unique decimal GIDs, including all observed root/source/continuation/PV paths and reserved IDs. File format is Blackthink 32-byte BTD. Generate the manifest from an independently trusted expected complete inventory, not merely files that happen to remain present.

Manifest JSON:
- schema: BT-EVAL-NOVELTY-CROSSJOIN-v1
- candidate_digests: {path,sha256,count}
- candidate_gids: {path,sha256,count}
- pack_root: relative directory; pack_files: array of {path,sha256,rows,role} (relative to pack_root, role train/validation/sealed)
- pack_rows, pack_file_count: exact totals (all positive; train and validation mandatory)
All SHA256 values lowercase hex, independently pin manifest SHA before running:
`python -B opus_frozen_crossjoin.py manifest.json <manifest_sha256>`
Exit 0 = zero overlap only within exact listed frozen pack; exit 1 = overlaps, hold; exit 2 = invalid/incomplete, no release. JSON stdout reports per-file hashes, counts, matched digests, GIDs and row overlap. No file mutations, no WDL label changes, no claim of historical completeness. Do not send the private pack, only manifest/hash and receipt as approved; separately include any newer data and test indices. 
Synthetic test: canonical parity to existing Blackthink codec, 4 BTD rows, overlap / clear / seven invalid manifests and three corrupt rows. No real Opus pack processed. 
