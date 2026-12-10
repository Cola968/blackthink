import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import n4_teacher_pilot as p


class TeacherPilotTest(unittest.TestCase):
    def test_game_selection_is_deterministic_and_rate_bound(self):
        a = [p.game_selected(i, 7, 10_000) for i in range(20000)]
        self.assertEqual(a, [p.game_selected(i, 7, 10_000) for i in range(20000)])
        self.assertTrue(120 < sum(a) < 280)  # ~1% of 20000
        self.assertNotEqual(a, [p.game_selected(i, 8, 10_000) for i in range(20000)])

    def test_select_keeps_whole_games_even_when_capped(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d, "s"), Path(d, "o")
            src.mkdir()
            rows = [{"position_id": f"{g:04d}{k}", "game_index": g, "phase": "opening", "fen": "x"}
                    for g in range(400) for k in range(3)]
            (src / "train-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            (src / "manifest.json").write_text("{}", encoding="utf-8")
            a = type("A", (), dict(source=str(src), out=str(out), shards=["train-000.jsonl"], seed=1,
                                   rate_ppm=500_000, max_rows=300))
            p.select(a)
            got = [json.loads(x) for x in (out / "pilot.jsonl").read_text(encoding="utf-8").splitlines()]
            per_game = {}
            for r in got:
                per_game[r["game_index"]] = per_game.get(r["game_index"], 0) + 1
            self.assertTrue(all(n == 3 for n in per_game.values()))  # no partial games
            self.assertLessEqual(len(got), 300)
            self.assertGreater(len(got), 150)


    def test_report_manifest_and_domain_audit(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            pilot = out / "pilot.jsonl"
            labels = out / "teacher-n40000.jsonl"
            rows = [{"position_id": "a", "phase": "opening", "score_cp": 70, "bestmove": "e2e4"},
                    {"position_id": "b", "phase": "endgame", "score_cp": 1200, "bestmove": "e2e4"}]
            teacher = [{"position_id": "a", "score_cp": -70, "mate": None, "bestmove": "d2d4", "nodes": 40000, "depth": 10},
                       {"position_id": "b", "score_cp": 100, "mate": None, "bestmove": "e2e4", "nodes": 40000, "depth": 12}]
            def write_rows(path, data):
                path.write_text("".join(json.dumps(r) + "\n" for r in data), encoding="utf-8")
            def write_labels(data):
                write_rows(labels, data)
                labels.with_suffix(".meta.json").write_text(json.dumps({
                    "labels_sha256": p.sha_file(labels), "pilot_sha256": p.sha_file(pilot),
                    "labels": len(data), "nodes_limit": 40000}), encoding="utf-8")
            write_rows(pilot, rows)
            (out / "pilot-manifest.json").write_text(json.dumps({
                "pilot_sha256": p.sha_file(pilot), "rows": len(rows)}), encoding="utf-8")
            write_labels(teacher)
            a = type("A", (), dict(out=str(out), labels=str(labels)))
            p.report(a)
            result = json.loads(labels.with_suffix(".report.json").read_text())
            self.assertEqual(result["by_phase"]["opening"]["strong_sign_flips"], 1)
            self.assertEqual(result["domain_audit"]["by_phase"]["endgame"]["either_over_limit"], 1)
            for bad in ([teacher[0]], [teacher[0], teacher[0]], teacher[::-1]):
                write_labels(bad)
                with self.assertRaises(ValueError):
                    p.validated_report_inputs(out, labels)
            write_labels(teacher)
            with labels.open("a") as f:
                f.write(" ")
            with self.assertRaisesRegex(ValueError, "label hash mismatch"):
                p.validated_report_inputs(out, labels)
            # All-mate report must not divide by zero.
            write_labels([{**t, "mate": 2, "score_cp": None} for t in teacher])
            p.report(a)
            result = json.loads(labels.with_suffix(".report.json").read_text())
            self.assertIsNone(result["bestmove_agreement"])
            self.assertEqual(result["mate_rows"], 2)


if __name__ == "__main__":
    unittest.main()

