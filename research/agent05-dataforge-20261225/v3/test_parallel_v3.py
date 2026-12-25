import sys,unittest,subprocess,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import source_v3_parallel as v
class T(unittest.TestCase):
 def test_exact_serial_isolated_parity(self):
  cmd=[sys.executable,'-c','import sys,hashlib,time; b=sys.stdin.buffer.read(); time.sleep((3-int(b[:1]))*.02); sys.stdout.buffer.write(hashlib.sha256(b).hexdigest().encode()); sys.stderr.write("OK")'];inputs=[f'{i} state game fixture'.encode()for i in range(4)]
  serial=[subprocess.run(cmd,input=x,capture_output=True,check=True)for x in inputs];self.assertEqual(v.parallel_wave(cmd,inputs),[(q.stdout,q.stderr)for q in serial])
 def test_fail_cancels(self):
  cmd=[sys.executable,'-c','import sys,time; x=sys.stdin.read(); sys.exit(7) if x=="bad" else time.sleep(20)'];t=time.monotonic()
  with self.assertRaises(ValueError):v.parallel_wave(cmd,[b'slow',b'bad',b'slow',b'slow'])
  self.assertLess(time.monotonic()-t,5)
 def test_timeout_and_bound(self):
  with self.assertRaises(ValueError):v.parallel_wave([sys.executable,'-c','pass'],[b'']*5)
  with self.assertRaises(subprocess.TimeoutExpired):v.parallel_wave([sys.executable,'-c','import time;time.sleep(10)'],[b''],timeout=.1)
if __name__=='__main__':unittest.main()
