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


if __name__ == "__main__":
    unittest.main()
