"""Harmless synthetic root-controller process witness tests only; no archive files or code invoked."""
import datetime as dt,pathlib,sys,tempfile,time,unittest
import zip_root_sequence_controller as c
class Test(unittest.TestCase):
 def run_tiny(self,code,seconds=3):
  with tempfile.TemporaryDirectory()as tmp:
   d=pathlib.Path(tmp);out=c.run_process([sys.executable,'-B','-c',code],c.utc()+dt.timedelta(seconds=seconds),time.monotonic()+seconds,d/'log',d/'exit')
   return out,(d/'log').read_bytes(),(d/'exit').read_bytes()
 def test_exit0_exact(self):
  r,l,e=self.run_tiny("print('synthetic')")
  self.assertEqual(e,b'0\n');self.assertEqual(l,b'synthetic\n');self.assertTrue(r['no_active_process_group']);self.assertIsNone(r['terminal_block_reason'])
 def test_nonzero(self):
  r,l,e=self.run_tiny("raise SystemExit(7)")
  self.assertEqual(e,b'7\n');self.assertEqual(r['actual_exit'],7);self.assertEqual(r['terminal_block_reason'],'nonzero actual process exit')
 def test_timeout_cleanup(self):
  r,l,e=self.run_tiny("import time;time.sleep(5)",seconds=.15)
  self.assertNotEqual(e,b'0\n');self.assertTrue(r['no_active_process_group']);self.assertIn('deadline',r['terminal_block_reason'])
 def test_log_cap(self):
  r,l,e=self.run_tiny("import sys,time;sys.stdout.write('x'*20000);sys.stdout.flush();time.sleep(1)")
  self.assertLessEqual(len(l),c.LOG_CAP);self.assertEqual(r['terminal_block_reason'],'stdout/stderr cap');self.assertTrue(r['no_active_process_group'])
 def test_child_group_cleanup(self):
  r,l,e=self.run_tiny("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(5)']);time.sleep(5)",seconds=.2)
  self.assertNotEqual(e,b'0\n');self.assertTrue(r['no_active_process_group'])
 def test_escaped_session_cleanup(self):
  r,l,e=self.run_tiny("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(5)'],start_new_session=True);time.sleep(5)")
  self.assertIn('descendant',r['terminal_block_reason']);self.assertTrue(r['no_active_process_group']);self.assertFalse(c.descendants())
 def test_stop_signal_cleanup(self):
  import signal,threading,os
  old=signal.signal(signal.SIGTERM,c.stop_handler)
  timer=threading.Timer(.15,lambda:os.kill(os.getpid(),signal.SIGTERM));timer.start()
  try:
   r,l,e=self.run_tiny("import time;time.sleep(5)")
   self.assertEqual(r['terminal_block_reason'],'external stop signal');self.assertFalse(c.descendants())
  finally:timer.join();c.STOP_SIGNAL=None;signal.signal(signal.SIGTERM,old)
 def test_clean_environment(self):
  import os
  os.environ['AG05_SYNTHETIC_PROTECTED_TEST']='not inherited'
  try:
   r,l,e=self.run_tiny("import os;assert 'AG05_SYNTHETIC_PROTECTED_TEST' not in os.environ")
   self.assertEqual(e,b'0\n')
  finally:os.environ.pop('AG05_SYNTHETIC_PROTECTED_TEST')
if __name__=='__main__':unittest.main(verbosity=2)

