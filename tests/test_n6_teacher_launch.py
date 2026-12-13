import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import n6_teacher_launch as t
import n6_scale100 as s

class Teacher(unittest.TestCase):
    def test_log(self):
        e,o=t.match_options("candidate C:/path with spaces/n51.exe ['EvalFile=C:/refs/WDL15.bnn', 'ThreatLMR=true', 'Hash=16']")
        self.assertEqual(e,'C:/path with spaces/n51.exe')
        self.assertEqual(o['EvalFile'],'C:/refs/WDL15.bnn')
        with self.assertRaises(ValueError):t.match_options("candidate engine ['Hash=16']")
        with self.assertRaises(ValueError):t.match_options("candidate engine ['EvalFile=a']\ncandidate engine ['EvalFile=b']")
    def test_resolve_and_reject(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);e=d/'engine';net=d/'net';log=d/'match.log';state=d/'match.jsonl';runner=d/'sprt.py'
            e.write_bytes(b'engine');net.write_bytes(b'net')
            log.write_text("candidate engine ['EvalFile=net', 'Hash=16', 'ThreatLMR=true']\n"
                           "SPRT elo0=-10 elo1=0 alpha=0.05 beta=0.05 min_pairs=30\nverdict: H1 accepted (PASS)\n")
            state.write_text('\n'.join(json.dumps(dict(idx=i,penta=4,game_points=[1,1],forfeits=[])) for i in range(30)))
            runner.write_text("def ordered_decision(rows,*args):\n    return 'H1 accepted (PASS)',30,3.0,len(rows)\n")
            r=t.resolve(log,state,runner,d,t.sha(e),t.sha(net))
            self.assertEqual(r['search_params'],['ThreatLMR=1']);self.assertEqual(r['hash_mb'],16)
            with self.assertRaises(ValueError):t.resolve(log,state,runner,d,t.sha(e),'0'*64)
            log.write_text(log.read_text().replace('H1 accepted (PASS)','INCONCLUSIVE'))
            with self.assertRaises(ValueError):t.resolve(log,state,runner,d,t.sha(e),t.sha(net))
    def test_native_params_in_config(self):
        self.assertEqual(s.teacher_params(['ThreatLMR=1','TM07=1']),{'TM07':1,'ThreatLMR':1})
        with self.assertRaises(ValueError):s.teacher_params(['ThreatLMR=1','ThreatLMR=0'])
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);engine=d/'engine';net=d/'net';engine.touch();net.touch()
            a=SimpleNamespace(engine=engine,net=net,seed=7,hash=16,block_games=4,opening=8,max_plies=240,sample_every=1,profile='spike-narrow',deep_percent=5,root=d,timeout=10,teacher_param=['ThreatLMR=1'])
            c=s.cfg(a);self.assertEqual(c['teacher_params'],{'ThreatLMR':1})
            with patch.object(s.subprocess,'run') as r,patch.object(s,'check_block',return_value={}):
                s.one(a,c,0)
                cmd=r.call_args.args[0]
                self.assertEqual(cmd[-2:],['--param','ThreatLMR=1'])
if __name__=='__main__':unittest.main()
