#!/usr/bin/env python3
"""Small standard-library test for function-preserving BT-A3 width expansion."""
import hashlib
import importlib.util
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("nnue_expand", ROOT / "tools" / "nnue_expand.py")
EXP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXP)


def make_a3_h512():
    nf, h = 6144, 512
    payload = bytearray((2 * nf + 34) * h + 32)
    b0_off = nf * h * 2
    for i in range(h):
        struct.pack_into("<h", payload, b0_off + i * 2, i % 7 - 3)
    # Only a few active feature rows are nonzero; values remain well inside loader bounds.
    for feature in (10, 55, 900, 3072):
        for i in range(h):
            struct.pack_into("<h", payload, feature * h * 2 + i * 2, (feature + i) % 5 - 2)
    w1_off = b0_off + h * 2
    for bucket in range(8):
        for i in range(2 * h):
            struct.pack_into("<h", payload, w1_off + (bucket * 2 * h + i) * 2, (bucket + i) % 5 - 2)
    b1_off = w1_off + 8 * 2 * h * 2
    for bucket in range(8):
        struct.pack_into("<i", payload, b1_off + bucket * 4, (bucket - 4) * 30000)

    header = bytearray(128)
    struct.pack_into(EXP.HEADER_FMT, header, 0, b"BTNN", 2, 2, 3, nf, h, 8, 1, 255, 64, 400, 0, len(payload))
    header[88:120] = bytes(range(32))
    header[56:88] = EXP._checksum(bytes(header), bytes(payload))
    return bytes(header) + bytes(payload)


def evaluate(img, hidden, stm, nstm, bucket):
    payload = img[128:]
    nf = 6144
    b0_off = nf * hidden * 2
    w1_off = b0_off + hidden * 2
    b1_off = w1_off + 8 * 2 * hidden * 2
    bias = struct.unpack_from("<%dh" % hidden, payload, b0_off)
    a, b = list(bias), list(bias)
    for f in stm:
        row = struct.unpack_from("<%dh" % hidden, payload, f * hidden * 2)
        a = [x + y for x, y in zip(a, row)]
    for f in nstm:
        row = struct.unpack_from("<%dh" % hidden, payload, f * hidden * 2)
        b = [x + y for x, y in zip(b, row)]
    weights = struct.unpack_from("<%dh" % (2 * hidden), payload, w1_off + bucket * 4 * hidden)
    s = sum(max(0, min(255, x)) ** 2 * weights[i] for i, x in enumerate(a))
    s += sum(max(0, min(255, x)) ** 2 * weights[hidden + i] for i, x in enumerate(b))
    bias_out = struct.unpack_from("<i", payload, b1_off + bucket * 4)[0]
    value = (s + bias_out) * 400
    cp = abs(value) // (255 * 255 * 64)
    cp = cp if value >= 0 else -cp
    return max(-20000, min(20000, cp))


class ExpansionTests(unittest.TestCase):
    def test_h512_to_h768_is_exact_and_uses_v3(self):
        parent = make_a3_h512()
        wide = EXP.expand_bytes(parent, 768)
        self.assertEqual(struct.unpack_from("<III", wide, 4), (3, 3, 3))
        self.assertEqual(struct.unpack_from("<I", wide, 20)[0], 768)
        self.assertEqual(wide[88:120], parent[88:120])
        self.assertEqual(EXP._parse(wide)["hidden"], 768)

        cases = [([10, 55], [900], 0), ([3072, 10], [55, 900], 5), ([], [10], 7)]
        for stm, nstm, bucket in cases:
            self.assertEqual(evaluate(parent, 512, stm, nstm, bucket),
                             evaluate(wide, 768, stm, nstm, bucket))

        meta = EXP._parse(wide)
        self.assertEqual(meta["payload"][512 * 2:768 * 2], bytes(256 * 2))  # bias extension is neutral
        row = 10 * 768 * 2
        self.assertEqual(meta["payload"][row + 512 * 2:row + 768 * 2], bytes(256 * 2))
        l1 = meta["w1_off"]
        for bucket in range(8):
            base = l1 + bucket * 2 * 768 * 2
            self.assertEqual(meta["payload"][base + 512 * 2:base + 768 * 2], bytes(256 * 2))
            self.assertEqual(meta["payload"][base + 768 * 2 + 512 * 2:base + 2 * 768 * 2], bytes(256 * 2))
        corrupted = bytearray(wide)
        corrupted[-1] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            EXP._parse(bytes(corrupted))

    def test_rejects_non_a3_and_bad_targets(self):
        parent = bytearray(make_a3_h512())
        with self.assertRaisesRegex(ValueError, "BT-A3"):
            EXP.expand_bytes(bytes(parent[:12] + bytes([2]) + parent[13:]), 768)
        good = make_a3_h512()
        for h in (512, 520, 1040):
            with self.assertRaises(ValueError):
                EXP.expand_bytes(good, h)


if __name__ == "__main__":
    unittest.main()
