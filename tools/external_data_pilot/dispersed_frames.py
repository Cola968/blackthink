"""Replay the three measured CC0 Lichess frames, research samples only.
No arbitrary offsets, full archive download, BTD output or training admission.
Requires python-zstandard and system libzstd; no automatic installation.
"""
import argparse
import ctypes
import ctypes.util
from dataclasses import dataclass, asdict
import hashlib
import io
import json
from pathlib import Path
import random
import re
import struct
import urllib.request

URL = "https://database.lichess.org/lichess_db_eval.jsonl.zst"
ETAG = '"6b0fc34a-54046f32a"'
LAST_MODIFIED = "Wed, 02 Dec 2026 07:05:46 GMT"
TOTAL = 22553228074
SEED = 20261228
SAMPLE_COUNT = 1000
MAX_RANGE = 12 * 1024**2
MAX_DECODED = 64 * 1024**2
SKIP_HEADER = bytes.fromhex("502a4d1804000000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")

class VerificationError(ValueError):
    pass

def require(test, message):
    if not test:
        raise VerificationError(message)

@dataclass(frozen=True)
class Frame:
    offset: int
    compressed: int
    range_sha: str
    frame_sha: str
    raw_sha: str
    raw_size: int
    interior: int
    next_compressed: int

    @property
    def length(self):
        return 12 + self.compressed + 16

    @property
    def end(self):
        return self.offset + self.length - 1

FRAMES = (
    Frame(0, 5682655,
          "9a2d0ef2de833e92305acf2e0167aa636ce3edb575639173700737c2c2e57c95",
          "1bb8714003c06a97c838e0e2c44691769fd5ea397ffd0a0a56ba121f01e0a9e2",
          "cee75554eecd36b29112ce9c3fd4f1611b13ca8ab623c55970d4abca12c82f3f",
          33554432, 56927, 5829403),
    Frame(1765736460, 6497391,
          "1c1fa0243226ad2965581f6c66e45ad252e8c4a00c2695636d838615f3d6a8f7",
          "1789744380dadf30074e3bd9f4f77cbc1afa937bd7c30c9f2ba63f742ebb10eb",
          "74b11008121bb9548b1750e5250e9162f5483a3310976a5e2e833e91aed36e2f",
          33554432, 101908, 6508666),
    Frame(19719412550, 6666904,
          "e0d3b32a19fc891a1492e838090801112bb3146fa8a3bed8a2033c20066b68cd",
          "92f4067b7264100f725efdfb430402d00f548c2a70e451c79e6ce5b7be2b2fad",
          "e94551d3932d15151844b52953c1da368c90b74bd0618c5307c0d73c567ef044",
          33554432, 140270, 6647993),
)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def validate_http(status, headers, final_url, frame):
    require(frame in FRAMES and 0 < frame.length <= MAX_RANGE, "unpinned range")
    require(final_url == URL and status == 206, "unexpected response URL/status")
    require(headers.get("ETag") == ETAG, "snapshot ETag mismatch")
    require(headers.get("Last-Modified") == LAST_MODIFIED, "snapshot modified")
    require(headers.get("Content-Range") ==
            f"bytes {frame.offset}-{frame.end}/{TOTAL}", "range mismatch")
    require(headers.get("Content-Length") == str(frame.length), "length mismatch")
    require(headers.get("Content-Encoding", "identity") == "identity", "encoded range")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise VerificationError("redirect refused")

def fetch(frame):
    require(frame in FRAMES and frame.length <= MAX_RANGE, "unpinned range")
    req = urllib.request.Request(URL, headers={
        "Range": f"bytes={frame.offset}-{frame.end}",
        "Accept-Encoding": "identity", "If-Range": ETAG,
    })
    # No retry; fail before reading if headers do not exactly match the snapshot.
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as r:
        validate_http(r.status, r.headers, r.geturl(), frame)
        raw = r.read(frame.length + 1)
    require(len(raw) == frame.length, "short/excess range")
    return raw

def frame_size(data):
    path = ctypes.util.find_library("zstd")
    require(path is not None, "libzstd unavailable")
    lib = ctypes.CDLL(path)
    lib.ZSTD_findFrameCompressedSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.ZSTD_findFrameCompressedSize.restype = ctypes.c_size_t
    lib.ZSTD_isError.argtypes = [ctypes.c_size_t]
    lib.ZSTD_isError.restype = ctypes.c_uint
    size = lib.ZSTD_findFrameCompressedSize(data, len(data))
    require(not lib.ZSTD_isError(size), "invalid zstd frame")
    return size

def verify_frame(data, frame):
    import zstandard as zstd
    require(0 < frame.length <= MAX_RANGE, "range cap")
    require(len(data) == frame.length and sha(data) == frame.range_sha, "range hash/size mismatch")
    e = 12 + frame.compressed
    require(data[:8] == SKIP_HEADER and data[12:16] == ZSTD_MAGIC, "header mismatch")
    require(struct.unpack_from("<I", data, 8)[0] == frame.compressed, "compressed length mismatch")
    require(data[e:e+8] == SKIP_HEADER and data[e+12:e+16] == ZSTD_MAGIC, "next header mismatch")
    require(struct.unpack_from("<I", data, e+8)[0] == frame.next_compressed, "next size mismatch")
    compressed = data[12:e]
    require(sha(compressed) == frame.frame_sha, "frame hash mismatch")
    require(frame_size(compressed) == len(compressed), "frame consumption mismatch")
    p = zstd.get_frame_parameters(compressed)
    require(p.has_checksum and p.dict_id == 0 and p.window_size <= 8*1024**2, "unsafe frame parameters")
    require(p.content_size == zstd.CONTENTSIZE_UNKNOWN or p.content_size <= MAX_DECODED, "decoded cap")
    require(0 <= frame.raw_size <= MAX_DECODED, "declared raw cap")
    # libzstd validates the included frame checksum during complete decompression.
    try:
        raw = zstd.ZstdDecompressor().decompress(compressed, max_output_size=MAX_DECODED)
    except zstd.ZstdError as exc:
        raise VerificationError("frame decompression/checksum failure") from exc
    require(len(raw) == frame.raw_size and sha(raw) == frame.raw_sha, "decoded hash/size mismatch")
    return raw

def valid_fen4(fen):
    if not isinstance(fen, str) or len(fen.split()) != 4:
        return False
    board, stm, rights, ep = fen.split()
    ranks = board.split("/")
    return (len(ranks) == 8 and
            all(re.fullmatch(r"[prnbqkPRNBQK1-8]+", r) and
                sum(int(c) if c.isdigit() else 1 for c in r) == 8 for r in ranks)
            and board.count("K") == board.count("k") == 1
            and stm in ("w", "b") and bool(re.fullmatch(r"-|K?Q?k?q?", rights))
            and bool(re.fullmatch(r"-|[a-h][36]", ep)))

def validate_row(row):
    require(isinstance(row, dict) and valid_fen4(row.get("fen")), "invalid FEN4 syntax")
    evals = row.get("evals")
    require(isinstance(evals, list) and bool(evals), "missing grouped evals")
    # Preserve all original PV order. No chess legality or protected-test clearance.
    for e in evals:
        require(isinstance(e, dict) and type(e.get("depth")) is int and e["depth"] >= 0
                and type(e.get("knodes")) is int and e["knodes"] >= 0, "invalid eval metadata")
        pvs = e.get("pvs")
        require(isinstance(pvs, list) and bool(pvs), "missing grouped pvs")
        for pv in pvs:
            require(isinstance(pv, dict) and ("cp" in pv) != ("mate" in pv)
                    and type(pv.get("cp", pv.get("mate"))) is int
                    and isinstance(pv.get("line"), str), "invalid score/PV")
    return row

def sample_interior(raw, frame, rng):
    require(len(raw) <= MAX_DECODED, "raw cap")
    # Data frames are independent compression chunks, not record boundaries.
    lines = raw.split(b"\n")[1:-1]
    require(len(lines) == frame.interior, "interior record count mismatch")
    indices = set(rng.sample(range(len(lines)), min(SAMPLE_COUNT, len(lines))))
    chosen = []
    for i, line in enumerate(lines):
        try:
            row = validate_row(json.loads(line))
        except (ValueError, TypeError) as exc:
            raise VerificationError(f"invalid interior row {i}") from exc
        if i in indices:
            chosen.append({"source_offset": frame.offset, "interior_row_index": i, "record": row})
    return chosen

def phase(fen):
    n = sum({"n":1, "b":1, "r":2, "q":4}.get(c.lower(), 0) for c in fen.split()[0])
    return "opening_like" if n >= 18 else "middle" if n >= 8 else "end"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-pinned-public-ranges", action="store_true", required=True,
                        help="opt in to exactly three pinned range requests (18,847,034 bytes)")
    parser.add_argument("--output-dir", required=True, type=Path, help="new local directory only")
    args = parser.parse_args()
    require(not args.output_dir.exists(), "output directory already exists")
    # Verify dependency before network fetch; never install automatically.
    import zstandard
    require(ctypes.util.find_library("zstd") is not None, "libzstd unavailable")
    require(sum(f.length for f in FRAMES) <= 36*1024**2, "aggregate range cap")
    rng = random.Random(SEED)
    samples = []
    receipts = []
    for frame in FRAMES:
        body = fetch(frame)
        raw = verify_frame(body, frame)
        chosen = sample_interior(raw, frame, rng)
        samples.extend(chosen)
        receipts.append({**asdict(frame), "end":frame.end, "range_bytes":frame.length,
                         "sample_rows":len(chosen)})
    # No file is written until every frame validates. Never emit training binary.
    args.output_dir.mkdir(parents=False, exist_ok=False)
    sample = b"".join((json.dumps(x, separators=(",", ":"), sort_keys=True)+"\n").encode() for x in samples)
    (args.output_dir/"grouped_sample.jsonl").write_bytes(sample)
    receipt = {"status":"RESEARCH_ONLY_NOT_TRAINING_ADMISSION", "source":URL, "etag":ETAG,
               "last_modified":LAST_MODIFIED, "archive_size":TOTAL, "seed":SEED,
               "range_bytes":sum(f.length for f in FRAMES), "frames":receipts,
               "sample_rows":len(samples), "sample_sha256":sha(sample),
               "boundary_policy":"drop first and last split line unconditionally",
               "protected_exclusions_clear":False, "legal_moves_verified":False,
               "sample_is_iid":False, "python_seed_version":2}
    (args.output_dir/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")

if __name__ == "__main__":
    main()
