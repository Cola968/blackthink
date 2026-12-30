"""Read-only exact CP mix audit of delivered original snapshots and completed M waves."""
import pathlib,json,hashlib,collections,numpy as np,zipfile
from final_v1_known_scope_filter_pinfix import canon,canon_independent,digest,search_sorted,gid_array,sha
p=pathlib.Path('blackthink-audit/ram72/night');live=p/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';hd=p/'g4-h40-pawn-supplemental-20261230/new-delta.u64';ld=p/'g4-lmp-supplemental-20261230/lmp-delta.u64';pg=p/'g4-smoke-source-whole-holds-20261230/source-gids.txt';hg=p/'g4-h40-depth-stability-20261230/freeze/eval-only-source-gids.txt'
pins={live:'0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720',hd:'633fc8696e3eb8a1589189bdb9cdc86836133d74a8f57c7b25c2366b183dfc55',ld:'f7bab8c044f0db2ef9ec19fb9e627599788d737fa2cf1005efb9b8a8a70db596',pg:'d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c',hg:'64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0'}
for f,h in pins.items():assert sha(f)==h
a=np.memmap(live,dtype='<u8',mode='r');d=np.fromfile(hd,dtype='<u8');l=np.fromfile(ld,dtype='<u8');g=np.array([int(x)for f in (pg,hg)for x in f.read_text().splitlines()],dtype='<u4')
assert len(a)==28848045 and len(d)==90496 and len(l)==2965 and len(g)==146 and len(np.unique(g))==146
assert all((x[1:]>x[:-1]).all()for x in(a,d,l))and not search_sorted(a,d).any()and not(search_sorted(a,l)|search_sorted(d,l)).any()
BANDS=['0-100','101-300','301-600','601-1000','1001-3999'];mat=np.array([0,3,3,5,9,0,0,3,3,5,9,0,0,0,0,0],dtype=np.int16)
def fresh():return dict(count=collections.Counter(),bands={x:collections.Counter()for x in BANDS},gids=set())
def add(s,z,phase):
 if len(z)==0:return
 cp=np.ascontiguousarray(z[:,24:26]).view('<i2').ravel().astype(np.int32);wdl=z[:,26];stm=z[:,27];ids=gid_array(z);ab=np.abs(cp)
 assert (ab<4000).all()and(wdl<=2).all()and(stm<=1).all()
 npmat=(mat[z[:,8:24]&15]+mat[z[:,8:24]>>4]).sum(axis=1)
 assert ((npmat<=12)if phase=='end'else(npmat>12)).all()
 s['gids'].update(map(int,np.unique(ids)));q=s['count'];q['rows']+=len(z);q['abs_cp_sum']+=int(ab.sum());q['positive_cp']+=int((cp>0).sum());q['negative_cp']+=int((cp<0).sum());q['zero_cp']+=int((cp==0).sum());q['stm_win']+=int((wdl==2).sum());q['stm_draw']+=int((wdl==1).sum());q['stm_loss']+=int((wdl==0).sum());q['stm_black']+=int((stm==1).sum())
 masks=[ab<=100,(ab>100)&(ab<=300),(ab>300)&(ab<=600),(ab>600)&(ab<=1000),ab>1000]
 for name,m in zip(BANDS,masks):
  c=s['bands'][name];c['rows']+=int(m.sum());c['sign_agrees_decisive']+=int((m&(((cp>0)&(wdl==2))|((cp<0)&(wdl==0)))).sum());c['sign_opposes_decisive']+=int((m&(((cp>0)&(wdl==0))|((cp<0)&(wdl==2)))).sum());c['draw']+=int((m&(wdl==1)).sum());c['zero_cp_decisive']+=int((m&(cp==0)&(wdl!=1)).sum())
def merge(s,t):
 s['count'].update(t['count']);s['gids'].update(t['gids'])
 for b in BANDS:s['bands'][b].update(t['bands'][b])
def report(s):
 q=dict(s['count']);n=q.get('rows',0);bands={k:dict(v)for k,v in s['bands'].items()}
 high=sum(bands[k].get('rows',0)for k in BANDS[-2:]);agree=sum(v.get('sign_agrees_decisive',0)for v in bands.values());opp=sum(v.get('sign_opposes_decisive',0)for v in bands.values())
 assert sum(v.get('rows',0)for v in bands.values())==n and all(sum(v.get(k,0)for k in ('sign_agrees_decisive','sign_opposes_decisive','draw','zero_cp_decisive'))==v.get('rows',0)for v in bands.values())
 return dict(q,unique_game_ids=len(s['gids']),mean_abs_cp=q.get('abs_cp_sum',0)/n if n else None,high_cp_gt600=high,high_cp_pct=100*high/n if n else None,decisive_nonzero_sign_alignment_pct=100*agree/(agree+opp)if agree+opp else None,bands=bands)
def scan(f,expected,phase,known_live_zero=False):
 assert sha(f)==expected['sha256'];raw=np.memmap(f,mode='r',dtype='u1').reshape(-1,32);assert len(raw)==expected['rows'];s=fresh();removed=collections.Counter()
 for j in range(0,len(raw),32768):
  z=raw[j:j+32768];k=canon(z);assert np.array_equal(k,canon_independent(z));ds=digest(k);ids=gid_array(z);ma=search_sorted(a,ds);mh=search_sorted(d,ds);ml=search_sorted(l,ds);mg=np.isin(ids,g)
  if known_live_zero:assert not ma.any()
  mask=ma|mh|ml|mg
  removed['live_union']+=int(ma.sum());removed['h40_pawn_delta']+=int(mh.sum());removed['lmp_delta']+=int(ml.sum());removed['whole146']+=int(mg.sum());removed['union_excluded']+=int(mask.sum())
  add(s,z[~mask],phase)
 assert len(raw)==s['count']['rows']+removed['union_excluded']
 return s,dict(removed)
def key(n):
 a=n.rsplit('QUARANTINE-',1)[1].removesuffix('.btd').split('-');assert len(a)==3 and a[0]in('train','val')and a[1]in('n10000','n20000')and a[2]in('mid','end');return '|'.join(a)
groups={};source=[]
for ver,mh,total in [('v1','d062ea6263fdd777e332a37193b43926971d5286cefbb7190c3b4f4269145398',3667297),('v2','1941b5a763f9d1544f67a6e231a65852562fe314fe83f411b29c81d907f9b6ef',873570)]:
 f=p/f'g4-{ver}-private-draft-delivery-20261230';mp=f/f'ram-g4-{ver}-delivery-manifest-20261230.json';assert sha(mp)==mh;m=json.loads(mp.read_text());n=0
 for b in sorted(f.glob('*.btd')):
  k=key(b.name);s,ex=scan(b,m['files'][b.name],k.split('|')[-1]);groups[(ver,k)]=s;n+=s['count']['rows'];source.append(dict(group=ver,cell=k,file=b.name,file_sha=m['files'][b.name]['sha256'],eligible=s['count']['rows'],excluded=ex));print(ver,k,report(s)['high_cp_pct'],s['count']['rows'],flush=True)
 assert n==total
for w in range(206,221):
 f=p/'handover-g3/runs'/f'wave-{w:03d}'/'verified';rp=f/'verified.json';r=json.loads(rp.read_text());ap=p/f'mid-wave-{w:03d}-quarantine-verified.zip'
 with zipfile.ZipFile(ap)as z:arch=json.loads(z.read('archive-manifest.json'));assert arch['verified_receipt_sha']==sha(rp)and arch['wave']==w and arch['gate_sha']==r['gate_sha256']
 assert r['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'and r['gate_sha256']=='3c37b7a1c4e9a2d124ddcb50fcd6ffafbc8f77fa17f8475dd254258913f6a65d'and r['mid_binding']['known_digest_sha']==pins[live]and r['mid_binding']['pool_receipt_sha']=='9d5d92eacf9a0a2c8aeb92ecb67bbe39c80b6ad9f4589ef0aa023b50322830de'
 cohort='M206-210'if w<=210 else'M211-215'if w<=215 else'M216-220'
 for n,x in sorted(r['files'].items()):
  assert arch['files_sha256']['verified/'+n]==x['sha256'];k=key(n);s,ex=scan(f/n,x,k.split('|')[-1],True);groups.setdefault((cohort,k),fresh());merge(groups[(cohort,k)],s);source.append(dict(group=cohort,wave=w,cell=k,file=n,file_sha=x['sha256'],receipt_sha=sha(rp),eligible=s['count']['rows'],excluded=ex))
def agg(which):
 z=fresh()
 for (cohort,k),s in groups.items():
  if which(cohort,k):merge(z,s)
 return report(z)
result={'status':'READ_ONLY_EXACT_CP_DISTRIBUTION_QUARANTINE_ONLY_NO_TRAINING','source_pins':{str(k):v for k,v in pins.items()},'cells':{x+'|'+k:report(s)for(x,k),s in sorted(groups.items())},'source_files':source,'summary':{}}
for name,cohs in [('V1',{'v1'}),('V2',{'v2'}),('V1+V2',{'v1','v2'}),('M206-210',{'M206-210'}),('M211-215',{'M211-215'}),('M216-220',{'M216-220'}),('M206-220',{'M206-210','M211-215','M216-220'})]:
 q={'all':agg(lambda c,k:c in cohs),'mid':agg(lambda c,k:c in cohs and k.endswith('|mid')),'end':agg(lambda c,k:c in cohs and k.endswith('|end'))}
 for split in ('train','val'):
  for budget in ('n10000','n20000'):
   for phase in ('mid','end'):q['|'.join((split,budget,phase))]=agg(lambda c,k:c in cohs and k=='|'.join((split,budget,phase)))
 q['endgame_fraction_pct']=100*q['end']['rows']/q['all']['rows'];result['summary'][name]=q
print(json.dumps(result,sort_keys=True))
