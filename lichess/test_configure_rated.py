import unittest, copy
from configure_rated import configure
class TestConfig(unittest.TestCase):
    def setUp(self):
        self.base={'token':'dummy-secret','engine':{'name':'unchanged','uci_options':{'Threads':1}},'challenge':{'block_list':['a'],'allow_list':['b']},'matchmaking':{'block_list':['a']}}
    def test_casual(self):
        c=configure(copy.deepcopy(self.base),False)
        self.assertEqual(c['challenge']['modes'],['casual']); self.assertFalse(c['matchmaking']['allow_matchmaking']); self.assertEqual(c['engine'],self.base['engine']); self.assertEqual(c['token'],self.base['token'])
    def test_rated(self):
        c=configure(copy.deepcopy(self.base),True)
        self.assertEqual(c['challenge']['modes'],['casual','rated']); self.assertFalse(c['challenge']['only_bot']); self.assertTrue(c['challenge']['accept_bot']); self.assertEqual(c['challenge']['concurrency'],1); self.assertEqual(c['matchmaking']['challenge_mode'],'rated'); self.assertEqual(c['challenge']['block_list'],['a']); self.assertEqual(c['challenge']['allow_list'],['b'])
    def test_overrides(self):
        self.base['matchmaking']['overrides']={'other':{'challenge_mode':'casual'}}
        with self.assertRaises(ValueError): configure(self.base,True)
if __name__=='__main__': unittest.main()
