import copy
import unittest
from configure_autoplay import CHALLENGE, MATCHMAKING, configure

class TestAutoplay(unittest.TestCase):
    def setUp(self):
        self.base = dict(token="dummy", engine=dict(protocol="uci", name="blackthink.exe", uci_options={"threads": 8, "EvalFile": "N3.bnn", "Hash": 128}),
                         challenge=dict(block_list=["blocked"], concurrency=1, max_base=900, min_increment=0, max_increment=15),
                         matchmaking=dict(block_list=["other"], opponent_rating_difference=300))
        self.schema = dict(challenge=CHALLENGE.copy(), matchmaking=MATCHMAKING.copy())
    def test_values(self):
        candidate = configure(self.base, self.schema)
        for key, value in CHALLENGE.items():
            self.assertEqual(candidate["challenge"][key], value)
        for key, value in MATCHMAKING.items():
            self.assertEqual(candidate["matchmaking"][key], value)
    def test_preservation(self):
        before = copy.deepcopy(self.base)
        candidate = configure(self.base, self.schema)
        self.assertEqual(self.base, before)
        self.assertEqual(candidate["token"], before["token"])
        self.assertEqual(candidate["engine"]["name"], before["engine"]["name"])
        self.assertEqual(candidate["engine"]["uci_options"], {"Threads": 1, "EvalFile": "N3.bnn", "Hash": 128})
        self.assertEqual(candidate["challenge"]["block_list"], ["blocked"])
        self.assertEqual(candidate["matchmaking"]["block_list"], ["other"])
        self.assertEqual(candidate["matchmaking"]["opponent_rating_difference"], 300)
    def test_idempotent(self):
        once = configure(self.base, self.schema)
        self.assertEqual(once, configure(once, self.schema))
    def test_old_schema(self):
        del self.schema["challenge"]["games_reserved_for_humans"]
        with self.assertRaises(ValueError):
            configure(self.base, self.schema)
    def test_override(self):
        self.base["matchmaking"]["overrides"] = {"x": {"challenge_mode": "casual"}}
        with self.assertRaises(ValueError):
            configure(self.base, self.schema)
    def test_allow_list(self):
        self.base["challenge"]["allow_list"] = ["one"]
        with self.assertRaises(ValueError):
            configure(self.base, self.schema)
    def test_conflict(self):
        self.base["challenge"]["max_base"] = 120
        with self.assertRaises(ValueError):
            configure(self.base, self.schema)

if __name__ == "__main__":
    unittest.main()
