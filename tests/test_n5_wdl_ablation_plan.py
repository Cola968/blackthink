import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import n5_wdl_ablation_plan as p

class Plan(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup); self.root=Path(t.name)
        self.pack=self.root/'pack';self.pack.mkdir(); self.m={'format':'BTDATA1','record_bytes':32,'rows':{'train':100,'validation':20}}
        (self.pack/'manifest.json').write_text(json.dumps(self.m)); h=p.digest(self.pack/'manifest.json')
        self.a=self.root/'audit.json';self.audit={'pack_manifest_sha256':h,'splits':{'train':{'rows':100,'wdl_loss_draw_win_unknown':[35,20,35,10]},'validation':{'rows':20,'wdl_loss_draw_win_unknown':[5,10,5,0]}}};self.a.write_text(json.dumps(self.audit))
        self.cfg=self.root/'config.json';self.config={'arch':'BT-A2','hidden':256,'bucket_scheme':1,'qat':True,'batch':16,'weight_decay':.1,'lr_final_ratio':.01,'pack_manifest_sha256':h};self.cfg.write_text(json.dumps(self.config))
        self.init=self.root/'init.pt';self.init.write_bytes(b'fake checkpoint for plan tests');self.trainer=self.root/'train.py';self.trainer.write_text('raise RuntimeError("never execute")')
        self.kw=dict(pack=self.pack,audit=self.a,init=self.init,init_sha=p.digest(self.init),reference_config=self.cfg,trainer=self.trainer,python=sys.executable,output_root=self.root/'new',epochs=6,device='cpu')
    def test_only_lambda_and_output_differ(self):
        r=p.plan(**self.kw);self.assertEqual(r['status'],'PLAN_ONLY');self.assertEqual([x['lambda'] for x in r['arms']],[0,.15,.25]);self.assertFalse(Path(self.kw['output_root']).exists());self.assertEqual(r['known_wdl_fraction']['train'],.9)
        baseline=r['arms'][0]['argv'][:-4]; self.assertTrue(all(x['argv'][:-4]==baseline for x in r['arms']))
        self.assertNotIn('--owner-approved-gpu',baseline)
    def test_init_hash_mismatch(self):
        self.kw['init_sha']='wrong'
        with self.assertRaisesRegex(ValueError,'checkpoint hash'):p.plan(**self.kw)
    def test_audit_hash_mismatch(self):
        self.audit['pack_manifest_sha256']='bad';self.a.write_text(json.dumps(self.audit))
        with self.assertRaisesRegex(ValueError,'audit does not bind'):p.plan(**self.kw)
    def test_no_outcomes(self):
        self.audit['splits']['train']['wdl_loss_draw_win_unknown']=[0,0,0,100];self.a.write_text(json.dumps(self.audit))
        with self.assertRaisesRegex(ValueError,'no known outcomes'):p.plan(**self.kw)
    def test_bad_arch(self):
        self.config['hidden']=512;self.cfg.write_text(json.dumps(self.config))
        with self.assertRaisesRegex(ValueError,'expected N4b'):p.plan(**self.kw)
    def test_existing_output(self):
        Path(self.kw['output_root']).mkdir()
        with self.assertRaisesRegex(ValueError,'must not exist'):p.plan(**self.kw)
    def test_bad_reference_pack(self):
        self.config['pack_manifest_sha256']='bad';self.cfg.write_text(json.dumps(self.config))
        with self.assertRaisesRegex(ValueError,'reference training config'):p.plan(**self.kw)
if __name__=='__main__':unittest.main()
