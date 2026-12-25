from matched_common import *
from matched_dev_gate import assess
from tempfile import TemporaryDirectory
C=[]
def check(k,x):assert x,k;C.append(k)
def reject(k,fn):
 try:fn()
 except ValueError:C.append(k)
 else:raise AssertionError(k)
with TemporaryDirectory()as d:
 root=Path(d);P={'train':['t1','t2'],'validation':['v1']};pair=[];packs={};m={}
 for arm in (20000,40000):
  q=root/str(arm);q.mkdir();packs[arm]=q;m[arm]={'rows':{'train':2,'validation':1},'files':[]}
 for split,ids in P.items():
  a={20000:[],40000:[]}
  for i,id in enumerate(ids,1 if split=='train'else 4):
   x=bytes([i])*24+(10).to_bytes(2,'little',signed=True)+bytes([255,0])+i.to_bytes(4,'little');y=x[:24]+(20).to_bytes(2,'little',signed=True)+x[26:];pair.append(dict(split=split,id=id,game_id='g'+id,game_index=i,record20_sha256=h(x),record40_sha256=h(y)));a[20000].append(x);a[40000].append(y)
  for arm,records in a.items():
   f=packs[arm]/(split+'-000.btd');f.write_bytes(b''.join(records));m[arm]['files'].append(dict(file=f.name,split=split,rows=len(records),sha256=sha(f)))
 check('paired bytes only cp differs',verify_pair_bytes(packs,m,pair,P)=={'train':2,'validation':1});reject('wrong ordered IDs',lambda:verify_pair_bytes(packs,m,pair,{**P,'train':['t2','t1']}));reject('wrong game index',lambda:verify_pair_bytes(packs,m,[{**pair[0],'game_index':7}]+pair[1:],P));reject('game split leak',lambda:verify_pair_bytes(packs,m,pair[:-1]+[{**pair[-1],'game_id':pair[0]['game_id']}],P));f=packs[40000]/'train-000.btd';b=f.read_bytes();x=bytes([99])+b[1:];f.write_bytes(x);m[40000]['files'][0]['sha256']=sha(f);reject('nonlabel byte altered even if manifest and pair SHA mutated',lambda:verify_pair_bytes(packs,m,[{**pair[0],'record40_sha256':h(x[:32])}]+pair[1:],P))
n=716;refs=[100]*n;base=[0]*n;c=[10]*n;a=[20]*n;games=list(map(str,range(n)));check('both contrasts both seeds pass',assess(base,[c,c],[a,a],refs,games)['overall_pass']);check('matched control gate blocks comparator',not assess(base,[a,a],[a,a],refs,games)['overall_pass']);check('Gen13 gate blocks',not assess(a,[base,base],[c,c],refs,games)['overall_pass']);check('one seed cannot pass',not assess(base,[c,c],[a,c],refs,games)['overall_pass']);reject('incomplete fixed reference',lambda:assess(base[:-1],[c[:-1],c[:-1]],[a[:-1],a[:-1]],refs[:-1],games[:-1]));check('full 4 arm floor budget includes preserved 1.125GiB reserve',required_start(4)==3116433408);check('fixed staged requirement monotonic',required_start(4)>required_start(3)>required_start(2)>required_start(1));print(json.dumps({'scope':'synthetic bytes/score gate/storage only; no actual label, pack, model or train','passed':len(C),'checks':C},indent=2))
