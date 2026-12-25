"""Small deterministic tests without model/engine access."""
import tempfile
from pathlib import Path
import unittest

import oracle_qualify as qualify
from night_plan import sha


def row(i):
    return dict(id=str(i), game_id="game-"+str(i), cp20=3*i-700, cp40=3*i-740,
                ref200=3*i-750, bestmove20="a2a3", bestmove="a2a3",
                phase="opening", stm="white", eval_margin20="moderate",
                depth=4, candidate_nodes=40000, group="uniform_dev")


class Qualification(unittest.TestCase):
    def test_primary(self):
        rows=[row(i) for i in range(512)]
        result=qualify.qualify(rows)
        self.assertEqual(result["outcome"],"REVIEW_PHASE_AND_BUCKET_BIAS")
        self.assertEqual(result["metrics"]["paired_ci95_cp"],[-40,-40])
        self.assertEqual(qualify.qualify(rows[:-1])["outcome"],"NO_QUALIFICATION")

    def test_null_effect_and_wrong_pairing(self):
        rows=[dict(row(i),cp40=row(i)["cp20"]) for i in range(512)]
        self.assertEqual(qualify.qualify(rows)["outcome"],"NO_QUALIFICATION")
        with self.assertRaisesRegex(ValueError,"one row"):
            qualify.qualify(rows+[rows[0]])
        with self.assertRaisesRegex(ValueError,"conditional"):
            qualify.qualify([dict(rows[0],group="stable_control")])

    def test_increment_over_40k(self):
        base=[dict(row(i),cp20=500 if i<32 else 400,cp40=380,ref200=360) for i in range(64)]
        extra=[dict(r,cp80=365,group="high_disagreement" if i<32 else "stable_control")
               for i,r in enumerate(base)]
        selection=[dict(id=r["id"],group=r["group"]) for r in extra]
        r=qualify.conditional(base,extra,selection)
        self.assertEqual(r["high_disagreement"]["raw_delta_cp"],-15)
        self.assertEqual(r["stable_control"]["raw_delta_cp"],-15)
        extra[-1]["cp40"]=999
        with self.assertRaisesRegex(ValueError,"changed"):
            qualify.conditional(base,extra,selection)

    def test_invalid_receipt_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"verify.json"
            f.write_text('{"independent_replay":false}')
            with self.assertRaisesRegex(ValueError,"AG05"):
                qualify.read_checked(f,sha(f))
            pin=sha(f)
            f.write_text('{"independent_replay":true}')
            with self.assertRaisesRegex(ValueError,"mismatched"):
                qualify.read_checked(f,pin)


if __name__=="__main__":
    unittest.main()
