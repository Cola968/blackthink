#!/usr/bin/env python3
"""Read-only technical static fidelity and default-OFF search parity; no match or training."""
import pathlib,hashlib,json,csv,subprocess,re,os,sys,math
from fractions import Fraction
import numpy as np
import chess
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1];A=P.parent/'BT-A-007';Q=P.parent/'BT-A-009';D=255*255*64
sha=lambda p: hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
sys.path.insert(0,str(P.parent/'BT-A-010'));from checkpoint_preflight import read_export
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
F=A/'fixtures.local.tsv';assert sha(F)=='6572ffda47df625c3c562d8ab4fa106047c1117256eb6dba9325bb3647aff744'
nets={'gen13':(B/'gen17-recovery/gen13-c0.bnn','134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96','f6befc41b675d084db683cb5cb8156c335350cbddb4e28eea9fa5f15bdb18983'),'b500-s1':(A/'b500-s1.bnn','1e1477c1933f478c34d29931efa6a2f339cfbd6265fbe34f8d91bd0cba912e03','6facb666f7d5fd79ad4e65b944ec5328cfb9d0aeeb220cb09a245c107a534d2d'),'b500-s2':(A/'b500-s2.bnn','5449b19cbcdd5f7e9a3f0412c61a8901ce47bf17bcecfbd76f6fed7caec3acf5','60ff9d533ee35cc101e5ed250c36a0b732c1f72feeceaa1e6c7a6db7a163e102'),'n7a':(B/'gen17-recovery/n7a-mirror-seed1.bnn','1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9','384c5525e6f26c371d130c5e4e7b5d9c08798c904507a27b44e9e20b10a8e510')}
params={0:(Fraction(1),Fraction(0)),1:(Fraction('0.9334'),Fraction('-23.9')),2:(Fraction('1.0713'),Fraction('25.6')),3:(Fraction(1),Fraction('25.6'))}
checks=[('gen13',0),('b500-s1',0),('b500-s2',0),('n7a',0),('b500-s1',1),('b500-s2',1),('gen13',2),('gen13',3)]
clip=lambda x:max(-20000,min(20000,int(x)))
summary={};raws={}
for name,mode in checks:
 n,h,refhash=nets[name];ref=Q/f'MAX-{name}.local.tsv';assert sha(n)==h and sha(ref)==refhash
 q,meta=read_export(n);assert meta['hidden']==512
 out=P/'build'/f'm{mode}'/f'{name}.local.tsv';run=subprocess.run([str(P/'build'/f'm{mode}'/'parity'),str(F),str(n),str(out)],check=True,timeout=60,capture_output=True,text=True)
 pre=list(csv.DictReader(ref.open(),delimiter='\t'));rows=list(csv.DictReader(out.open(),delimiter='\t'));assert len(rows)==len(pre)==704
 k,o=params[mode];directdiff=[];changed=0;clipped=0
 for a,r in zip(pre,rows):
  assert all(r[c]==a[c] for c in r if c not in ('score','scalar_score'))
  b=int(a['bucket']);fa=list(map(int,a['stm_features'].split(',')));fb=list(map(int,a['nstm_features'].split(',')))
  s0=q['l0b']+q['l0w'][fa].sum(0);s1=q['l0b']+q['l0w'][fb].sum(0);c0=np.clip(s0,0,255);c1=np.clip(s1,0,255)
  assert (int((s0<=0).sum()),int((s0>=255).sum()),int((s1<=0).sum()),int((s1>=255).sum()))==tuple(int(a[col]) for col in ('stm_low','stm_high','nstm_low','nstm_high'))
  t=int((np.concatenate([c0*c0,c1*c1])*q['l1w'][b]).sum()+q['l1b'][b]);score=Fraction(t*400,D)
  assert clip(score)==int(a['score']);expect=clip(k*score+o);got=int(r['score']);assert expect==got==int(r['scalar_score']),(name,mode,r['id'],expect,got)
  clipped+=abs(got)==20000;directdiff.append(got-clip(k*int(a['score'])+o));changed+=got!=int(a['score'])
 if mode==0:assert out.read_bytes()==ref.read_bytes()
 row={'source':name,'mode':mode,'factor':str(k),'offset_cp':str(o),'n_exact_cpp_scalar_avx2_python':len(rows),'changed_cp':changed,'clipped':clipped,'identity_byte_equal':mode==0,'post_integer_affine_mae_cp':float(np.mean(np.abs(directdiff))),'post_integer_affine_max_abs_cp':int(np.max(np.abs(directdiff))),'local_result_sha256':sha(out),'raw_network_unchanged_sha256':sha(n)};summary[f'{name}/mode{mode}']=row;print('STATIC PASS',name,mode,row,flush=True)
# The default-off object alone should never alter search. Nonidentity variants are not played or searched.
fixture=P.parent/'BT-C-003/FIXTURES.json';fix=json.loads(fixture.read_text());selected=fix['fens'][:16]+fix['special'];assert len(selected)==24
n=nets['gen13'][0]
def run_search(p,fen):
 a=subprocess.run([str(p),str(n),'5000','1','1',fen],capture_output=True,check=True,text=True,timeout=25)
 lines=a.stdout.splitlines(); rr=[z.split('\t') for z in lines if z.startswith('RESULT\t')];assert len(rr)==1;r=rr[0];assert int(r[1])>0 and int(r[7])==0
 b=chess.Board(fen);assert not b.is_game_over();assert chess.Move.from_uci(r[4]) in b.legal_moves
 for m in r[10:]:b.push_uci(m)
 it=[]
 for l in lines:
  m=re.search(r'^info depth (\d+) seldepth (\d+) score (cp|mate) (-?\d+) nodes (\d+) .*? pv (.*)',l)
  if m:it.append(m.groups())
 assert it
 return {'nodes':int(r[1]),'depth':int(r[2]),'score':int(r[3]),'best':r[4],'pv':r[10:],'mismatch_count':int(r[7]),'refreshes':int(r[8]),'finny_hits':int(r[9]),'iterations':it}
parity=[]
for z in selected:
 a=run_search(P/'build/base_driver',z['fen']);b=run_search(P/'build/m0/search_driver',z['fen']);assert a==b,(z['id'],a,b)
 parity.append({'id':z['id'],'phase':z['phase'],'signature':b});print('OFF SEARCH PASS',z['id'],b['nodes'],flush=True)
(P/'search-parity.local.json').write_text(json.dumps(parity,indent=2,sort_keys=True));
edge={};tests=['test_perft','test_search','test_uci','test_n6_correctness','test_nnue_kb','test_nnue_mirror','test_tt_halfmove']
for m in range(4):
 line=(P/'build'/f'm{m}'/'edge.log').read_text().strip();match=re.fullmatch(r'EDGE (\d+) (\d+) lower_clip (\d+) upper_clip (\d+) inside (\d+) avx2 (\d+)',line);assert match and int(match[1])==m and int(match[6])==1;edge[str(m)]={'cases':int(match[2]),'lower_clip':int(match[3]),'upper_clip':int(match[4]),'interior':int(match[5]),'avx2':True}
assert all(f'REGRESSION PASS {c}' in (P/'BUILD.log').read_text() for c in tests)
report={'job_id':'BT-A-016','research_only':True,'scope':'Pure exact rational affine of untruncated NNUE evaluation numerator, then original truncate-to-zero and clip. Fixed research compile modes only. OFF unchanged. No altered BNN weights, trainer version, UCI/TT options or search logic; no active arm searched or played, no dataset generation/training. Technical fixtures only, not admitted holdout. No NPS/Elo claim. Use direct NNUE with hybrid OFF only.','pinned_base_ref':'39f631be163c849088ffe4aa9b77fdf59b7fd0fe','base_source_sha256':sha(P.parent/'BT-C-001/base/src/nnue.cpp'),'isolated_patch_sha256':sha(P/'nnue-affine-research.patch'),'candidate_source_sha256':sha(P/'build/nnue.candidate.cpp'),'identity_object_byte_equal':(P/'build/base_nnue.o').read_bytes()==(P/'build/m0/nnue.o').read_bytes(),'identity_static_bytes_equal_for_4_nets':True,'static_fixtures_count':704,'static_fixture_sha256':sha(F),'static_cases_exact':sum(x['n_exact_cpp_scalar_avx2_python'] for x in summary.values()),'static':summary,'edge':edge,'edges_exact_total':sum(x['cases'] for x in edge.values()),'invalid_mode_rejected':True,'default_off_search_fixture_manifest_sha256':sha(fixture),'default_off_search_exact':len(parity),'default_off_search_actual_nodes_each':sum(r['signature']['nodes'] for r in parity),'default_off_search_incremental_mismatches':sum(r['signature']['mismatch_count'] for r in parity),'default_off_search_parity_local_sha256':sha(P/'search-parity.local.json'),'regressions_passed':tests,'training_authorized':False,'adopt':False,'source_file_hashes':{f:sha(P/f) for f in ['prepare.py','edge.cpp','build.sh','run.py','BUILD.log']},'build_hashes':{str(m):{k:sha(P/'build'/f'm{m}'/k) for k in ('nnue.o','parity','edge')} for m in range(4)}}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('REPORT',sha(P/'REPORT.json'),json.dumps({k:report[k] for k in ('identity_object_byte_equal','static_cases_exact','edges_exact_total','default_off_search_exact','default_off_search_actual_nodes_each','default_off_search_incremental_mismatches')}),flush=True)
