"""Only harmless synthetic subprocess safety tests."""
import datetime as dt,pathlib,sys,tempfile,time,unittest,os,signal,threading
import class9_wave_watch as w
class T(unittest.TestCase):
 def run_tiny(self,codes,sec=3,pythonpath=None):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d);tasks=[([sys.executable,'-B','-c',code],w.utc()+dt.timedelta(seconds=sec),p/f'{i}.log',p/f'{i}.exit')for i,code in enumerate(codes)]
   r=w.run_wave(tasks,time.monotonic()+sec,lambda:None,pythonpath);return r,[(t[2].read_bytes(),t[3].read_bytes())for t in tasks]
 def test_four_exit(self):
  r,e=self.run_tiny(["print('ok')"]*4);self.assertEqual(len(r),4);self.assertTrue(all(x['terminal_block_reason']is None for x in r));self.assertTrue(all(x[1]==b'0\n'for x in e))
 def test_nonzero_kills_other(self):
  r,e=self.run_tiny(["raise SystemExit(7)","import time;time.sleep(5)"]);self.assertTrue(all(x['terminal_block_reason']for x in r));self.assertFalse(w.h.descendants());self.assertNotEqual(e[1][1],b'0\n')
 def test_escaped_descendant(self):
  r,e=self.run_tiny(["import subprocess,time,sys;subprocess.Popen([sys.executable,'-c','import time;time.sleep(5)'],start_new_session=True);time.sleep(5)","import time;time.sleep(5)"]);self.assertTrue(all('descendant'in x['terminal_block_reason']for x in r));self.assertFalse(w.h.descendants())
 def test_timeout(self):
  r,e=self.run_tiny(["import time;time.sleep(5)"]*2,.15);self.assertTrue(all('deadline'in x['terminal_block_reason']for x in r));self.assertFalse(w.h.descendants())
 def test_log_cap(self):
  r,e=self.run_tiny(["print('x'*20000)","import time;time.sleep(5)"]);self.assertTrue(all(x['terminal_block_reason']for x in r));self.assertTrue(all(len(x[0])<=8192 for x in e))
 def test_signal(self):
  old=signal.signal(signal.SIGTERM,w.h.stop_handler);t=threading.Timer(.15,lambda:os.kill(os.getpid(),signal.SIGTERM));t.start()
  try:r,e=self.run_tiny(["import time;time.sleep(5)"]*2);self.assertTrue(all('signal'in x['terminal_block_reason']for x in r));self.assertFalse(w.h.descendants())
  finally:t.join();w.h.STOP_SIGNAL=None;signal.signal(signal.SIGTERM,old)
 def test_explicit_import_clean_env(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d);(p/'toy_module.py').write_text('VALUE=17\n')
   os.environ['CLASS9_TEST_SECRET']='not inherited'
   try:
    r,e=self.run_tiny(["import toy_module,os;assert toy_module.VALUE==17 and 'CLASS9_TEST_SECRET' not in os.environ"],pythonpath=p)
    self.assertEqual(e[0][1],b'0\n')
   finally:os.environ.pop('CLASS9_TEST_SECRET')
if __name__=='__main__':unittest.main(verbosity=2)
