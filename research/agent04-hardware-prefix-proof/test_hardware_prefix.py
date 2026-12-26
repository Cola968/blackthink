import collections,copy,pathlib,random,unittest
import hardware_prefix as p
h=p.h
class Test(unittest.TestCase):
 def aliases(self):
  d={}
  for w,r in p.GROUPS:
   for i in range(48):
    n=p.raw_path(w,r,i);d[n]=dict(path=n,sha256=p.sha(f'{r}:{i}'.encode()),bytes=8448+(r==0 and i<2))
  return d
 def test_exact_alias_scope_no_dedupe(self):
  d=self.aliases();self.assertEqual(len(p.group_refs(d)),96);self.assertEqual(len(d),384)
  for mut in (lambda d:d.pop(next(iter(d))),lambda d:d[next(iter(d))].__setitem__('sha256','0'*64)):
   q=copy.deepcopy(d);mut(q)
   with self.assertRaises(ValueError):p.group_refs(q)
 def fixture(self):
  cfgs={};speeds=[];d={};data={}
  for w,r in p.GROUPS:
   cfg={'seed':26231201+r,'random_plies':10,'sample_every':3,'max_plies':6};cfgs[w,r]=cfg;speeds.append({'plies':6*48,'samples':0})
   for i in range(48):
    b=h.chess.Board();rng=random.Random(int(p.sha(f'{cfg["seed"]}:game:{i}'.encode())[:16],16));ms=[]
    for _ in range(6):
     m=rng.choice(sorted(b.legal_moves,key=lambda m:m.uci()));ms.append(m.uci());b.push(m)
    o=b.outcome(claim_draw=True);g=dict(schema=1,index=i,engine_name='Blackthink synthetic',config_sha256=p.sha(p.canon(cfg)),moves=ms,samples=[],result=o.result()if o else'*',termination=o.termination.name if o else'PLY_LIMIT')
    n=p.raw_path(w,r,i);raw=p.canon(g);data[n]=raw;d[n]=dict(path=n,sha256=p.sha(raw),bytes=len(raw))
  class F:
   def __init__(self):self.opened=[]
   def read(self,name,digest,size,cap):
    self.opened.append(name);b=data[name];p.need(p.sha(b)==digest and len(b)==size,'synthetic pin');return b
  return F(),d,cfgs,speeds,data
 def test_all_physical_paths_replayed(self):
  f,d,c,s,_=self.fixture();ledger,groups,total=p.prove(f,d,c,s,lambda:None,(384,2304,0));self.assertEqual((len(ledger),len(groups),total['plies']),(384,8,2304));self.assertEqual(len(f.opened),384);self.assertEqual(set(f.opened),set(d))
 def test_bad_one_copy_blocks(self):
  f,d,c,s,data=self.fixture();n=p.raw_path(8,1,47);g=p.parse(data[n]);g['moves'][0]='a1a8';data[n]=p.canon(g);d[n]['sha256']=p.sha(data[n]);d[n]['bytes']=len(data[n])
  with self.assertRaises(ValueError):p.prove(f,d,c,s,lambda:None,(384,2304,0))
 def test_bad_group_metadata_blocks(self):
  f,d,c,s,data=self.fixture();s[-1]['plies']-=1
  with self.assertRaises(ValueError):p.prove(f,d,c,s,lambda:None,(384,2304,0))
if __name__=='__main__':unittest.main(verbosity=2)
