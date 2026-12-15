"""No training: verify signed labels, exact/mirror exposure, sampling and provenance with a tiny synthetic pack.
Run from repo root: python tests/test_n6_training_pack_audit.py H256.bnn H512.bnn
"""
import sys,json,hashlib,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_training_reference import pack_fen,Net,sha
from n6_training_pack_audit import targets,scan
if len(sys.argv)!=3:raise SystemExit('usage: script H256.bnn H512.bnn')
with tempfile.TemporaryDirectory() as td:
 p=Path(td);a='4k3/8/8/8/8/8/4P3/4K3 w - - 0 1';b='4k3/4p3/8/8/8/8/8/4K3 b - - 0 1';c='4k3/8/8/8/8/8/3P4/4K3 w - - 0 1'
 (p/'train.btd').write_bytes(pack_fen(a,-123,0,9)+pack_fen(c,234,2,10));(p/'val.btd').write_bytes(pack_fen(b,-321,1,11))
 m={'format':'BTDATA1','record_bytes':32,'rows':{'train':2,'validation':1},'files':[{'file':n,'split':s,'rows':k,'sha256':sha(p/n)} for n,s,k in [('train.btd','train',2),('val.btd','validation',1)]]}
 (p/'manifest.json').write_text(json.dumps(m));(p/'suite.tsv').write_text('0\t'+a+'\n')
 raw=bytearray(Path(sys.argv[2]).read_bytes());raw[88:120]=bytes.fromhex(sha(p/'manifest.json'));raw[56:88]=hashlib.sha256(raw[:56]+raw[88:120]+raw[128:]).digest();(p/'synthetic.bnn').write_bytes(raw)
 n=Net(p/'synthetic.bnn');h=Net(sys.argv[1]);keys=targets(p/'suite.tsv',None,None)
 r=scan(p,n,h,keys,2)
 assert [x['score_stm'] for x in r['exact_or_mirrored_matches']]==[-123,-321]
 assert r['exact_or_mirrored_matches'][1]['targets']==[('0','dev_root','mirror')]
 assert r['scan_counts']['train']['rows']==2 and r['scan_counts']['validation']['rows']==1
 assert r['sampled_records']['train'][1]['score_stm']==234
 try:scan(p,Net(sys.argv[2]),h,keys)
 except ValueError as e:assert 'manifest SHA256' in str(e)
 else:raise AssertionError('unbound pack accepted')
 print('PASS synthetic train/validation label decoding, exact+mirror matching, sampling, provenance fail-closed')
from n6_training_pack_audit import wdl_target_audit
x=[{'score_stm':100,'wdl_stm':0,'h256_stm':100,'h512_stm':-100},
   {'score_stm':-100,'wdl_stm':2,'h256_stm':-100,'h512_stm':100},
   {'score_stm':100,'wdl_stm':255,'h256_stm':100,'h512_stm':-100}]
a=wdl_target_audit(x)
assert a['lambda_sweep']['0.0']['teacher_sign_reversals']==0
assert a['lambda_sweep']['0.25']['teacher_sign_reversals']==2
assert a['lambda_sweep']['0.25']['reversals_abs_score_ge_100']==2
assert a['lambda_sweep']['0.0']['mse']['h256']==0
print('PASS WDL target sign reversals and unknown-label semantics')
