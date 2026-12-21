#!/usr/bin/env python3
"""Create a function-preserving wide BT-A3 network from a quantised H512 A3 parent.

The output uses experimental BTNN version 3 / arch_id 3 when H > 512. It contains
no trained new capacity: the added neurons are zeroed and must be trained by the
owner's pipeline. The input file is never modified.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path

HEADER = 128
QA, QB, SCALE, BUCKETS, ACTIVATION = 255, 64, 400, 8, 1
OLD_VERSION, OLD_ARCH, A3_FEATURE_SET = 2, 2, 3
WIDE_VERSION, WIDE_ARCH = 3, 3
MAX_HIDDEN = 1024
HEADER_FMT = "<4sIIIIIIIiiiIQ"
DENOM = QA * QA * QB


def _checksum(header: bytes, payload: bytes) -> bytes:
    return hashlib.sha256(header[:56] + header[88:120] + payload).digest()


def _parse(data: bytes):
    if len(data) < HEADER:
        raise ValueError("short BTNN header")
    (magic, version, arch, feature_set, nf, hidden, buckets, activation,
     qa, qb, scale, flags, payload_bytes) = struct.unpack_from(HEADER_FMT, data)
    if magic != b"BTNN":
        raise ValueError("wrong BTNN magic")
    if (version, arch, feature_set) not in ((OLD_VERSION, OLD_ARCH, A3_FEATURE_SET),
                                               (WIDE_VERSION, WIDE_ARCH, A3_FEATURE_SET)):
        raise ValueError("expected BT-A3 feature-set 3 version 2 or 3 file")
    if nf != 6144 or buckets != BUCKETS or activation != ACTIVATION:
        raise ValueError("unsupported BT-A3 dimensions or activation")
    if (qa, qb, scale) != (QA, QB, SCALE) or flags not in (0, 1):
        raise ValueError("unsupported quantisation constants or output bucket scheme")
    if hidden < 16 or hidden % 16:
        raise ValueError("hidden width must be a positive multiple of 16")
    if (version == OLD_VERSION and hidden > 512) or (version == WIDE_VERSION and not 512 < hidden <= MAX_HIDDEN):
        raise ValueError("hidden width is outside the range for this BT-A3 format version")
    if hidden != 512 and version == OLD_VERSION:
        raise ValueError("neutral widening currently requires an H512 parent")
    expected = (2 * nf + 34) * hidden + 32
    if payload_bytes != expected or len(data) != HEADER + expected:
        raise ValueError("payload/file size mismatch")
    if any(data[120:128]):
        raise ValueError("reserved header bytes are nonzero")
    payload = data[HEADER:]
    if _checksum(data[:HEADER], payload) != data[56:88]:
        raise ValueError("checksum mismatch")
    # Keep the loader's accumulator/output limits as preconditions.
    w0_bytes = nf * hidden * 2
    b0_bytes = hidden * 2
    w1_bytes = BUCKETS * 2 * hidden * 2
    b0_off = w0_bytes
    w1_off = b0_off + b0_bytes
    b1_off = w1_off + w1_bytes
    b0 = struct.unpack_from("<%dh" % hidden, payload, b0_off)
    max_abs = [0] * hidden
    for row in range(nf):
        vals = struct.unpack_from("<%dh" % hidden, payload, row * hidden * 2)
        for i, v in enumerate(vals):
            av = abs(v)
            if av > max_abs[i]:
                max_abs[i] = av
    if any(abs(b0[i]) + 40 * max_abs[i] > 32767 for i in range(hidden)):
        raise ValueError("parent accumulator bound rejected")
    w1 = struct.unpack_from("<%dh" % (BUCKETS * 2 * hidden), payload, w1_off)
    if max(map(abs, w1), default=0) > 128:
        raise ValueError("parent output weight bound rejected")
    return {"flags": flags, "payload": payload, "nf": nf, "hidden": hidden,
            "w0_bytes": w0_bytes, "b0_off": b0_off, "w1_off": w1_off, "b1_off": b1_off}


def expand_bytes(data: bytes, target_hidden: int = 768) -> bytes:
    meta = _parse(data)
    old = meta["hidden"]
    if target_hidden <= old or target_hidden > MAX_HIDDEN or target_hidden % 16:
        raise ValueError("target H must be a multiple of 16 in 528..1024")
    nf, payload = meta["nf"], meta["payload"]
    row_old, row_new = old * 2, target_hidden * 2
    out = bytearray((2 * nf + 34) * target_hidden + 32)
    # Feature rows: retain H512 bit-for-bit and zero-pad the additional units.
    for f in range(nf):
        src = f * row_old
        dst = f * row_new
        out[dst:dst + row_old] = payload[src:src + row_old]
    # Accumulator bias.
    out[nf * row_new:nf * row_new + old * 2] = payload[meta["b0_off"]:meta["b0_off"] + old * 2]
    # Output: rebase the nstm half from old offset H512 to new offset Htarget.
    old_l1 = meta["w1_off"]
    new_l1 = nf * row_new + row_new
    for bucket in range(BUCKETS):
        src = old_l1 + bucket * 2 * old * 2
        dst = new_l1 + bucket * 2 * target_hidden * 2
        out[dst:dst + old * 2] = payload[src:src + old * 2]
        out[dst + target_hidden * 2:dst + target_hidden * 2 + old * 2] = payload[src + old * 2:src + 2 * old * 2]
    # Output biases are independent of H.
    new_b1 = new_l1 + BUCKETS * 2 * target_hidden * 2
    out[new_b1:new_b1 + 32] = payload[meta["b1_off"]:meta["b1_off"] + 32]

    header = bytearray(data[:HEADER])
    struct.pack_into("<I", header, 4, WIDE_VERSION)
    struct.pack_into("<I", header, 8, WIDE_ARCH)
    struct.pack_into("<I", header, 20, target_hidden)
    struct.pack_into("<Q", header, 48, len(out))
    digest = _checksum(bytes(header), bytes(out))
    header[56:88] = digest
    return bytes(header) + bytes(out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--hidden", type=int, default=768)
    args = p.parse_args()
    if args.output.exists():
        p.error("output already exists; choose a new path")
    expanded = expand_bytes(args.input.read_bytes(), args.hidden)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(expanded)
    print("wrote H%d BTNN v3/arch3 A3 candidate (%d bytes, sha256=%s)" %
          (args.hidden, len(expanded), hashlib.sha256(expanded).hexdigest()))


if __name__ == "__main__":
    main()
