import pathlib,sys,tempfile,unittest
from supervise_bot import exclusive_lock
from run_exclusive import run
class ExclusiveTests(unittest.TestCase):
 def test_conflict(self):
  with tempfile.TemporaryDirectory() as d:
   r=pathlib.Path(d);(r/'lichess-bot.py').touch()
   marker=r/'ran'
   command=[sys.executable,'-c',f'from pathlib import Path; Path({str(marker)!r}).touch()']
   with exclusive_lock(r/'.blackthink-supervisor.lock'):
    with self.assertRaises(OSError):run(r,command)
   self.assertFalse(marker.exists())
   self.assertEqual(run(r,command),0)
   self.assertTrue(marker.exists())
 def test_bad_checkout(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):run(d,[sys.executable,'-c','pass'])
if __name__=='__main__':unittest.main()
