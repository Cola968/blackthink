import copy,random,unittest,hashlib,sys,pathlib,tempfile
from unittest.mock import patch
import chess
import early_prefix as p
sys.path.insert(0,str(pathlib.Path.cwd()/'bt-feature-audit/asp-kaggle-source'))
import opening_keys as original
class Test(unittest.TestCase):
 def fixture(self):
  cfg={'seed':42,'random_plies':10,'sample_every':3,'max_plies':22};b=chess.Board();i=0;rng=random.Random(int(p.sha(b'42:game:0')[:16],16));moves=[];samples=[];chosen={}
  for ply in range(22):
   opts=sorted(b.legal_moves,key=lambda m:m.uci());m=rng.choice(opts)if ply<10 else next((m for m in opts if not b.is_capture(m)and not m.promotion),opts[0]);u=m.uci()
   if ply>=10 and (ply-10)%3==0:
    s=dict(ply=ply,fen=b.fen(),position_id=p.position(b),score_cp=10,mate=None,bestmove=u);samples.append(s)
    if ply>=18 and not b.is_check() and not b.is_capture(m)and not m.promotion:chosen[ply]={**s,'game_index':i,'split':p.split(i,cfg['seed']),'result_stm':None,'phase':p.phase(b),'network_symmetry_sha256':p.sha(p.canonical(b))}
   moves.append(u);b.push(m)
  g=dict(schema=1,index=0,engine_name='Blackthink synthetic',config_sha256=p.sha(p.canon(cfg)),moves=moves,samples=samples,result='*',termination='PLY_LIMIT');return cfg,g,chosen
 def test_full_history_and_keys(self):
  c,g,x=self.fixture();self.assertTrue(x);z=p.verify_game(g,c,0,x,lambda:None);self.assertEqual(z['plies'],22);self.assertEqual(z['post_ply9_paths'],13);self.assertEqual(z['selected_samples'],len(x))
  b=chess.Board();h=hashlib.sha256()
  for i,u in enumerate(g['moves']):
   b.push_uci(u);self.assertEqual(p.canonical(b),original.canonical(b))
   if i+1>=10:h.update(original.canonical(b))
  self.assertEqual(z['ordered_25B_paths_sha256'],h.hexdigest())
 def test_bad_history(self):
  c,g,x=self.fixture()
  for mut in [lambda g:g['moves'].__setitem__(0,'a1a8'),lambda g:g['moves'].__setitem__(0,'a2a3' if g['moves'][0]!='a2a3'else'b2b3'),lambda g:g['samples'][0].__setitem__('fen',chess.STARTING_FEN),lambda g:g['samples'][0].__setitem__('position_id','0'*64),lambda g:g['samples'][0].__setitem__('ply',True),lambda g:g['samples'].pop(),lambda g:g.__setitem__('result','1-0'),lambda g:g.__setitem__('index',True)]:
   z=copy.deepcopy(g);mut(z)
   with self.assertRaises((ValueError,chess.IllegalMoveError)):p.verify_game(z,c,0,x,lambda:None)
 def test_bad_selected(self):
  c,g,x=self.fixture();z=copy.deepcopy(x);z[next(iter(z))]['network_symmetry_sha256']='0'*64
  with self.assertRaises(ValueError):p.verify_game(g,c,0,z,lambda:None)
 def test_fallback_short(self):
  cfg,g,_=self.fixture();cfg['max_plies']=6;g['config_sha256']=p.sha(p.canon(cfg));g['moves']=g['moves'][:6];g['samples']=[];z=p.verify_game(g,cfg,0,{},lambda:None);self.assertEqual((z['plies'],z['samples'],z['post_ply9_paths']),(6,0,0))
 def test_label_join(self):
  c,g,x=self.fixture();x=[next(iter(x.values()))];head=b'position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n';body=f'0\t40000\t2\t{x[0]["bestmove"]}\t15\t123\n'.encode();labels=p.label_rows([head+body]+[head]*5,1);out=[{**x[0],'source_score_cp':x[0]['score_cp'],'source_bestmove':x[0]['bestmove'],'score_cp':15,'bestmove':x[0]['bestmove'],'teacher_actual_nodes':40000,'teacher_depth':2,'teacher_requested_nodes':40000}];self.assertEqual(p.linked_labels(x,labels,out,lambda:None)[1],40000)
  for bad in ([head]+[head+body]+[head]*4,[head+body+body]+[head]*5,[head]*6):
   with self.assertRaises(ValueError):p.label_rows(bad,1)
  with self.assertRaises(ValueError):p.linked_labels(x,labels,[],lambda:None)
  bad=copy.deepcopy(labels);bad[0]['bestmove']='a1a8'
  with self.assertRaises(ValueError):p.linked_labels(x,bad,out,lambda:None)
 def test_duplicate_json_and_receipt_bool(self):
  with self.assertRaises(ValueError):p.parse(b'{"a":1,"a":2}')
  self.assertFalse(p.identical({'a':1},{'a':True}));self.assertFalse(p.identical({'a':1},{'a':1.0}))
 def test_after_fsync_exit_guard(self):
  # Actual tiny files only. Inject expiry exactly at final guard, after durable receipt and complete input recheck.
  for scenario in ('ok','expiry','input_drift','lease_drift'):
   with self.subTest(scenario=scenario),tempfile.TemporaryDirectory()as d:
    root=pathlib.Path(d);source=root/'in';source.write_bytes(b'input');lease=root/'lease';lease.write_bytes(b'lease');out=root/'receipt';calls=[0];active=[False]
    def guard():
     if not active[0]:return
     calls[0]+=1
     if calls[0]==2 and scenario=='input_drift':source.write_bytes(b'drift')
     if calls[0]==2 and scenario=='lease_drift':lease.write_bytes(b'changed')
     if calls[0]==4 and scenario=='expiry':raise ValueError('expired after write/readback and identity check')
    f=p.Files(root,guard);f.read('in',p.sha(b'input'));active[0]=True
    with patch.object(p.os,'statvfs',return_value=type('FS',(),{'f_bavail':2**30,'f_frsize':4096})()):
     if scenario=='ok':self.assertEqual(p.finish_receipt(f,lease,b'lease',out,b'receipt',root,guard),p.sha(b'receipt'))
     else:
      with self.assertRaises(ValueError):p.finish_receipt(f,lease,b'lease',out,b'receipt',root,guard)
    self.assertEqual(out.read_bytes(),b'receipt') # mere receipt presence NEVER proves exit0
if __name__=='__main__':unittest.main(verbosity=2)
