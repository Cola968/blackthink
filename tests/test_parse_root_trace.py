import csv
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from parse_root_trace import convert, parse_record


SAMPLE = (
    "info string btroot depth 7 alpha -20 beta 20 key 123 move e2e4 rank 1 "
    "picker 5000 hist 120 see na tt 1 ttbound 3 ttdepth 6 ttscore 14 "
    "ttmove e2e4 raw_eval 3 base_eval 4 eval 14 reduction 0 firstdepth 6 "
    "finaldepth 6 researches 0 result 14 resultbound inside nodes 55"
)


class RootTraceParserTest(unittest.TestCase):
    def test_record_aliases_and_fields(self):
        record = parse_record(SAMPLE)
        self.assertIsNotNone(record)
        self.assertEqual(record["window_alpha"], "-20")
        self.assertEqual(record["window_beta"], "20")
        self.assertEqual(record["move"], "e2e4")
        self.assertEqual(record["nodes"], "55")

    def test_malformed_and_non_trace_lines_are_ignored(self):
        self.assertIsNone(parse_record("info depth 7 nodes 55"))
        self.assertIsNone(parse_record("info string btroot depth 7 alpha"))

    def test_csv_conversion(self):
        output = io.StringIO()
        count = convert(io.StringIO("uciok\n" + SAMPLE + "\n"), output)
        self.assertEqual(count, 1)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["window_beta"], "20")


if __name__ == "__main__":
    unittest.main()
