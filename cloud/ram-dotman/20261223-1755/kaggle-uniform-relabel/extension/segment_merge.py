#!/usr/bin/env python3
"""Run exactly one frozen uniform40k segment or merge immutable receipts.
Private CPU-only candidate work; never trains or evaluates prior reference rows.
"""
import argparse,collections as co,concurrent.futures as cf,hashlib,json,os,re,shutil,struct,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
EXPORT='92a5941900be9a36b1200d5e280429a0c84e3832176a321b452f2495f57fb0ef'
TEACHER='81a3447776aee0b1e0bba18cc981d71ff0cc5a92aec5f750544e85c08a975ded'
PROBE='7bc935b14456a64aac139380bf5793c81ee66aded8b9d26e283b552a92b4f9b9'
SEG=25000;CAP=40000
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n');t.replace(p)
def rows(p,x):
 with p.open('w') as f:
  for v in x:f.write(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n')
def readrows(p):
 with p.open() as f:return [json.loads(line) for line in f]
def patch(r,cp):return r[:24]+struct.pack('<h',cp)+r[26:]
def cp(r):return struct.unpack_from('<h',r,24)[0]
def ordered_identity(x):return (x['position_id'],x['game_index'],x['ply'],x['network_key_sha256'])
def load_context(a):
 need(not Path('/dev/nvidia0').exists(),'CPU only')
 need(re.fullmatch('[a-f0-9]{64}',a.plan_sha),'must pin exact frozen plan SHA')
 plans=[x for x in a.inputs.rglob('EXTENSION_PLAN.json') if sha(x)==a.plan_sha];need(len(plans)==1,'frozen plan unavailable')
 planpath=plans[0];plan=read(planpath);need(plan['status']=='FROZEN_EXTENSION_PLAN_QUARANTINED' and plan['train_authorization'] is False and plan['source_commit']==C and plan['base_manifest_sha256']==BASE and plan['base_export_manifest_sha256']==EXPORT and plan['additional_candidates']==100000 and plan['initial_candidates']==40000,'plan receipt mismatch')
 segs=sorted(plan['segments'],key=lambda x:x['id']);need([x['id'] for x in segs]==list(range(4)),'segment inventory')
 all_rows={};seen=set()
 for x in segs:
  p=planpath.parent/x['file'];need(sha(p)==x['sha256'] and x['rows']==SEG and x['nominal_nodes']==SEG*CAP,'segment plan bytes mismatch')
  rr=readrows(p);need(len(rr)==SEG,'segment count mismatch')
  for row in rr:
   h=row['network_key_sha256'];need(h not in seen,'duplicate planned network identity');seen.add(h)
  all_rows[x['id']]=rr
 firsts=[x.parent for x in a.inputs.rglob('STATUS.json') if sha(x)==plan['first_status_sha256']];need(len(firsts)==1,'first uniform receipt unavailable')
 first=firsts[0];f=read(first/'STATUS.json');need(f['status']=='TECHNICAL_CANDIDATES_QUARANTINED' and f['train_authorization'] is False and f['matched_ledger_sha256']==plan['first_matched_ledger_sha256'] and f['validation_source_manifest_sha256']==plan['first_validation_source_manifest_sha256'],'first receipt mismatch')
 need(sha(first/'MATCHED_SOURCE_MANIFEST.json')==f['matched_source_manifest_sha256'] and sha(first/'MATCHED_LABEL_LEDGER.jsonl')==f['matched_ledger_sha256'] and sha(first/'VALIDATION_SOURCE_MANIFEST.json')==f['validation_source_manifest_sha256'] and sha(first/'TRAIN_LABEL_RESULTS.jsonl')==f['train_label_results_sha256'],'first artifact hashes mismatch')
 fm=read(first/'MATCHED_SOURCE_MANIFEST.json');need(sha(first/'PREDECLARED_CANDIDATES.jsonl')==fm['selection_sha256'] and sha(first/'EXCLUDED_LABELS.jsonl')==fm['excluded_sha256'],'first selection/exclusion mismatch')
 old_train=[x for x in readrows(first/'PREDECLARED_CANDIDATES.jsonl') if x['split']=='train'];need(len(old_train)==40000 and not seen&{x['network_key_sha256'] for x in old_train},'extension repeats initial candidates')
 sources=sorted({x.parent for x in a.inputs.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in sources:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'source integrity mismatch')
 sys.path.insert(0,str(src/'tools'));import nnue_pack as pk,nnue_data as nd
 bases=[x.parent for x in a.inputs.rglob('manifest.json') if sha(x)==BASE];need(bases,'base missing');base=bases[0];bm=read(base/'manifest.json')
 need(pk.verify_pack(base)['rows']=={'train':197613,'validation':22489},'base integrity mismatch')
 for name,h in [('pack-original',f['pack_A_sha256']),('pack-uniform40k',f['pack_B_sha256'])]:need(sha(first/name/'manifest.json')==h and pk.verify_pack(first/name)['rows']==f['row_counts'],'first pack mismatch')
 return plan,all_rows,first,f,src,base,bm,pk,nd
def segment(a,ctx):
 plan,all_rows,first,f,src,base,bm,pk,nd=ctx
 import chess,chess.engine
 start=time.monotonic();deadline=start+650;selected=all_rows[a.id]
 need(a.probe and sha(a.probe)==PROBE,'exact direct probe source required')
 oldreports=list(a.inputs.rglob('CANDIDATE_REPORT.json'));need(len(oldreports)==1,'original source game archive unavailable')
 old=oldreports[0].parent;o=read(old/'CANDIDATE_REPORT.json');arc=old/'train-games.tar.gz';need(sha(arc)==o['archives']['train-games.tar.gz'] and sha(old/'blackthink')==TEACHER,'teacher/games mismatch')
 ex=list(a.inputs.rglob('corrected-export.tar.gz'));need(len(ex)==1,'corrected export missing')
 with tarfile.open(ex[0],'r:gz') as t:
  data=t.extractfile('corrected-export/manifest.json').read();need(digest(data)==EXPORT,'source export hash mismatch');em=json.loads(data)
 with tarfile.open(arc,'r:gz') as t:
  cfg=json.load(t.extractfile('train_games/config.json'))
 need(cfg['source_commit']==C and cfg['engine_sha256']==TEACHER and cfg['nodes']==4000 and cfg['fast_nodes']==1000,'original source game configuration mismatch')
 games={r['game_index'] for r in selected};gamecache={}
 # Sequential decompression, no quadratic seek over the large archive.
 with tarfile.open(arc,'r|gz') as t:
  for member in t:
   need(time.monotonic()<deadline,'source replay time budget')
   if not member.isfile() or not member.name.startswith('train_games/games/') or not member.name.endswith('.json'):continue
   stem=Path(member.name).stem
   if not stem.isdigit() or int(stem) not in games:continue
   gi=int(stem);data=t.extractfile(member).read();need(digest(data)==em['games'][gi]['sha256'],'source game SHA mismatch')
   gamecache[gi]=nd.validate_game(json.loads(data),cfg)
 need(set(gamecache)==games,'missing source game')
 btd={x['file']:(base/x['file']).read_bytes() for x in bm['files'] if x['split']=='train'}
 items=[]
 for row in selected:
  gi=row['game_index'];g=gamecache[gi];b=chess.Board()
  for move in g['moves'][:row['ply']]:b.push_uci(move)
  matches=[x for x in g['samples'] if x['ply']==row['ply']];need(len(matches)==1,'missing original sampled ply')
  v=matches[0];need(nd.position_id(b)==v['position_id']==row['position_id'] and b.fen()==v['fen'] and v['score_cp']==row['original_cp'] and not b.is_check(),'source position replay mismatch')
  re=pk.pack_board(b,row['original_cp'],pk.wdl_of(nd.result_stm(g['result'],b.turn)),gi);off=row['offset']
  need(off%32==0 and btd[row['shard']][off:off+32]==re and digest(pk.network_key(re))==row['network_key_sha256'],'source packed identity mismatch')
  items.append(b)
 del gamecache,btd
 need(not a.output.exists(),'no overwrite');a.output.mkdir()
 write(a.output/'STATUS.json',{'status':'WORKING_QUARANTINED','train_authorization':False,'segment_id':a.id,'plan_sha':a.plan_sha})
 workers=min(4,len(os.sched_getaffinity(0)));need(workers>0,'workers')
 with tempfile.TemporaryDirectory(prefix='BT-ext-probe-',dir='/kaggle/temp') as tmp:
  tmp=Path(tmp);probe=tmp/'probe';engine=tmp/'engine';shutil.copyfile(old/'blackthink',engine);engine.chmod(0o700)
  core=['position','movegen','eval','search','see','tt','nnue','sha256','evaluator']
  subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-pthread','-I',str(src/'src'),*[str(src/'src'/f'{x}.cpp') for x in core],str(a.probe),'-o',str(probe)],check=True,timeout=100,capture_output=True)
  def batch(indices,cap):
   t0=time.monotonic();groups=[indices[k::workers] for k in range(workers)]
   def worker(ii):
    idset=set(ii);inp=''.join(f"{i} {cap} {' '.join(m.uci() for m in items[i].move_stack)}\n" for i in ii)
    pr=subprocess.run([str(probe)],input=inp,text=True,capture_output=True,check=True,timeout=max(1,deadline-time.monotonic()))
    out={}
    for line in pr.stdout.splitlines():
     i,n,d,s,m,pv,sec=line.split();i,n,d,s,pv=map(int,(i,n,d,s,pv))
     need(i in idset and i not in out and 0<n<=cap+1000000,'probe node result mismatch')
     b=items[i];mv=chess.Move.from_uci(m);reason=None
     if d<1 or pv!=1 or mv not in b.legal_moves:reason='invalid_depth_or_move'
     elif b.is_check():reason='check'
     elif b.is_capture(mv) or mv.promotion:reason='tactical_bestmove'
     elif abs(s)>=31872:reason='mate'
     elif abs(s)>1000:reason='large_score'
     out[i]={'reason':reason,'cp':s if reason is None else None,'actual_nodes':n,'depth':d,'seconds':float(sec),'move':m}
    need(set(out)==idset,'probe result count mismatch');return out
   with cf.ThreadPoolExecutor(max_workers=workers) as pool:
    result={i:v for x in pool.map(worker,groups) for i,v in x.items()}
   cost={'requests':len(result),'actual_nodes':sum(x['actual_nodes'] for x in result.values()),'nominal_nodes':cap*len(result),'wall_s':time.monotonic()-t0,'worker_s':sum(x['seconds'] for x in result.values()),'overcap':sum(x['actual_nodes']>cap for x in result.values()),'status_counts':dict(co.Counter(x['reason'] or 'accepted' for x in result.values()))}
   return result,cost
  smoke,_=batch(list(range(8)),10000)
  with chess.engine.SimpleEngine.popen_uci(str(engine),timeout=15) as en:
   en.configure({'Threads':1,'Hash':16})
   for i,x in smoke.items():
    play=en.play(items[i],chess.engine.Limit(nodes=10000),game=object(),info=chess.engine.INFO_ALL)
    need(play.move and play.move.uci()==x['move'],'direct probe UCI move mismatch')
    if x['cp'] is not None:need(play.info['score'].pov(items[i].turn).score()==x['cp'] and not play.info.get('lowerbound') and not play.info.get('upperbound'),'direct probe UCI CP mismatch')
  labels,cost=batch(list(range(SEG)),CAP);probe_sha=sha(probe)
 rr=[]
 for i,row in enumerate(selected):
  lab=labels[i];result={**row,'source_split':'train','teacher_binary_sha256':TEACHER,'node_cap':CAP,'actual_nodes':lab['actual_nodes'],'depth':lab['depth'],'score_cp':lab['cp'],'reason':lab['reason'],'bestmove':lab['move'],'status':'accepted_exact_cp' if lab['reason'] is None else 'rejected','bound':'exact' if lab['reason'] is None else None,'mate':None if lab['reason']!='mate' else 'excluded','bestmove_legal':lab['reason'] is None,'bestmove_quiet':lab['reason'] is None,'in_check':False,'history_replayed':True,'repetition_preserved':True}
  rr.append(result)
 rows(a.output/'SEGMENT_LABELS.jsonl',rr)
 receipt={'status':'COMPLETE_QUARANTINED_SEGMENT','train_authorization':False,'plan_sha':a.plan_sha,'segment_id':a.id,'segment_plan_sha256':plan['segments'][a.id]['sha256'],'first_status_sha256':plan['first_status_sha256'],'source_commit':C,'teacher_binary_sha256':TEACHER,'probe_source_sha256':PROBE,'probe_binary_sha256':probe_sha,'source_games_replayed':len(games),'source_rows_replayed':SEG,'labels_sha256':sha(a.output/'SEGMENT_LABELS.jsonl'),'accepted':sum(x['status']=='accepted_exact_cp' for x in rr),'rejected':sum(x['status']!='accepted_exact_cp' for x in rr),'cost':cost,'elapsed_s':time.monotonic()-start,'historical_holdout':'PENDING'}
 write(a.output/'SEGMENT_RECEIPT.json',receipt);write(a.output/'STATUS.json',receipt);print(json.dumps(receipt,indent=2),flush=True)
def merge(a,ctx):
 plan,all_rows,first,f,src,base,bm,pk,nd=ctx
 import chess
 need(not a.output.exists(),'no overwrite');a.output.mkdir()
 need(len(a.receipt_sha)==4 and len(set(a.receipt_sha))==4 and all(re.fullmatch('[a-f0-9]{64}',x) for x in a.receipt_sha),'pin four exact segment receipt SHAs before merge')
 receipt_paths={}
 for path in a.inputs.rglob('SEGMENT_RECEIPT.json'):
  rec=read(path)
  if rec.get('plan_sha')==a.plan_sha and sha(path) in a.receipt_sha:
   i=rec['segment_id'];need(i not in receipt_paths,'duplicate completed segment receipt');receipt_paths[i]=(path,rec)
 need(set(receipt_paths)==set(range(4)),'all four exact completed segment receipts required')
 extended=[];exclusions=[];segment_receipts=[]
 for i in range(4):
  path,rec=receipt_paths[i];need(rec['status']=='COMPLETE_QUARANTINED_SEGMENT' and rec['train_authorization'] is False and rec['first_status_sha256']==plan['first_status_sha256'] and rec['segment_plan_sha256']==plan['segments'][i]['sha256'] and rec['teacher_binary_sha256']==TEACHER and rec['probe_source_sha256']==PROBE,'segment receipt invalid')
  labels=path.parent/'SEGMENT_LABELS.jsonl';need(sha(labels)==rec['labels_sha256'],'segment labels hash mismatch')
  rr=readrows(labels);need(len(rr)==SEG,'segment labels count mismatch')
  for planned,x in zip(all_rows[i],rr,strict=True):
   need(all(x.get(k)==v for k,v in planned.items()) and x['node_cap']==CAP and x['teacher_binary_sha256']==TEACHER and x['history_replayed'] is True and x['repetition_preserved'] is True,'segment row identity mismatch')
   if x['status']=='accepted_exact_cp':
    need(x['reason'] is None and x['bound']=='exact' and x['mate'] is None and type(x['score_cp']) is int and abs(x['score_cp'])<=1000 and x['bestmove_legal'] and x['bestmove_quiet'] and not x['in_check'],'invalid accepted segment label');extended.append(x)
   else:exclusions.append({'split':'train','position_id':x['position_id'],'game_index':x['game_index'],'network_key_sha256':x['network_key_sha256'],'reason':x['reason'],'actual_nodes':x['actual_nodes']})
  need(sum(x['status']=='accepted_exact_cp' for x in rr)==rec['accepted'] and rec['accepted']+rec['rejected']==SEG,'segment coverage mismatch')
  segment_receipts.append({'id':i,'receipt_sha256':sha(path),'labels_sha256':rec['labels_sha256'],'accepted':rec['accepted'],'rejected':rec['rejected'],'cost':rec['cost']})
 baseidx={}
 for x in bm['files']:
  if x['split']!='train':continue
  data=(base/x['file']).read_bytes()
  for off in range(0,len(data),32):
   r=data[off:off+32];h=digest(pk.network_key(r));need(h not in baseidx,'base duplicate');baseidx[h]=(x['file'],off,r)
 oldledger=readrows(first/'MATCHED_LABEL_LEDGER.jsonl');oldtrain={x['network_key_sha256']:x for x in oldledger if x['source_split']=='train'}
 # Replay first matched train pack bytes and row labels; validation copied byte-identically.
 priorA=first/'pack-original';priorB=first/'pack-uniform40k';am=read(priorA/'manifest.json');bm2=read(priorB/'manifest.json')
 need([(x['file'],x['split'],x['rows']) for x in am['files']]==[(x['file'],x['split'],x['rows']) for x in bm2['files']],'first pack ordering differs')
 kept=co.defaultdict(list);seen=set();symtrain=set();symval=set()
 def keys(r):
  x=pk.unpack_record(r);b=chess.Board.empty()
  for sq,piece in x['pieces'].items():b.set_piece_at(sq,piece)
  b.turn=x['stm']==0
  return {pk.network_key(pk.pack_board(q,0,255,0)) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 for x in am['files']:
  aa=(priorA/x['file']).read_bytes();bb=(priorB/x['file']).read_bytes();need(len(aa)==len(bb),'first packed bytes mismatch')
  if x['split']=='validation':
   need(aa==bb,'first shared validation differs')
   for off in range(0,len(aa),32):symval.update(keys(aa[off:off+32]))
   continue
  for off in range(0,len(aa),32):
   ar=aa[off:off+32];br=bb[off:off+32];h=digest(pk.network_key(ar))
   need(h in oldtrain and h not in seen and h in baseidx and ar==baseidx[h][2] and br==patch(ar,oldtrain[h]['score_cp']),'first train label replay mismatch')
   seen.add(h);name,pos,_=baseidx[h];k=keys(ar);need(not k&symtrain,'first symmetry duplicate');symtrain.update(k);kept[name].append((pos,ar,br))
 need(seen==set(oldtrain),'first accepted ledger mismatch')
 for x in extended:
  h=x['network_key_sha256'];need(h in baseidx and h not in seen,'extension duplicate/missing source')
  name,pos,ar=baseidx[h];need((name,pos,cp(ar))==(x['shard'],x['offset'],x['original_cp']) and struct.unpack_from('<I',ar,28)[0]==x['game_index'],'extension original bytes mismatch')
  k=keys(ar);need(not k&symtrain and not k&symval,'extension symmetry overlap')
  symtrain.update(k);seen.add(h);kept[name].append((pos,ar,patch(ar,x['score_cp'])))
 need(not symtrain&symval,'cross split symmetry overlap')
 ledger=oldledger+extended;rows(a.output/'MATCHED_LABEL_LEDGER.jsonl',ledger)
 pre=readrows(first/'PREDECLARED_CANDIDATES.jsonl')
 for i in range(4):pre.extend({**x,'split':'train'} for x in all_rows[i])
 rows(a.output/'PREDECLARED_CANDIDATES.jsonl',pre);rows(a.output/'EXCLUDED_LABELS.jsonl',readrows(first/'EXCLUDED_LABELS.jsonl')+exclusions)
 for name in ('VALIDATION_SOURCE_MANIFEST.json','VALIDATION_SOURCE.jsonl','VALIDATION_GAMES.tar.gz','VALIDATION_LABEL_RESULTS.jsonl','VALIDATION_LABEL_COST.json'):
  shutil.copyfile(first/name,a.output/name);need(sha(first/name)==sha(a.output/name),'validation copy changed')
 bundle={'schema':'BT-MATCHED-QUARANTINED-SOURCE-1','train_authorization':False,'base_pack_manifest_sha256':BASE,'base_export_manifest_sha256':EXPORT,'validation_source_manifest_sha256':sha(a.output/'VALIDATION_SOURCE_MANIFEST.json'),'ledger_sha256':sha(a.output/'MATCHED_LABEL_LEDGER.jsonl'),'selection_sha256':sha(a.output/'PREDECLARED_CANDIDATES.jsonl'),'excluded_sha256':sha(a.output/'EXCLUDED_LABELS.jsonl'),'source_commit':C,'teacher_binary_sha256':TEACHER,'extension_plan_sha256':a.plan_sha,'segment_receipts':segment_receipts}
 write(a.output/'MATCHED_SOURCE_MANIFEST.json',bundle)
 counts={'train':len(seen),'validation':am['rows']['validation']};paths=[]
 for j,name in enumerate(('pack-original','pack-uniform40k')):
  path=a.output/name;path.mkdir();files=[];black=0
  for shard,v in sorted(kept.items()):
   data=b''.join(x[j+1] for x in sorted(v));(path/shard).write_bytes(data);black+=sum(data[i+27] for i in range(0,len(data),32));files.append({'file':shard,'split':'train','rows':len(v),'source_rows':len(v),'sha256':sha(path/shard)})
  for x in am['files']:
   if x['split']!='validation':continue
   shutil.copyfile(priorA/x['file'],path/x['file']);need(sha(path/x['file'])==x['sha256'],'validation pack copy changed')
   files.append(x);v=(path/x['file']).read_bytes();black+=sum(v[i+27] for i in range(0,len(v),32))
  m={'schema':1,'format':'BTDATA1','record_bytes':32,'label_source':'original_train_deep_validation' if j==0 else 'uniform40k_train_deep_validation','source_manifest_sha256':sha(a.output/'MATCHED_SOURCE_MANIFEST.json'),'teacher_manifest_sha256':sha(a.output/'MATCHED_LABEL_LEDGER.jsonl'),'packer_sha256':sha(Path(__file__)),'files':files,'dropped':{'teacher_mate':0,'network_duplicate':0},'dedup':'network','rows':counts,'stm_black_fraction':black/sum(counts.values()),'train_authorization':False}
  write(path/'manifest.json',m);need(pk.verify_pack(path)['rows']==counts,'merged pack verification failed');paths.append(path)
 report={'status':'TECHNICAL_CANDIDATES_QUARANTINED','train_authorization':False,'historical_holdout':'PENDING','source_commit':C,'base_manifest_sha256':BASE,'base_export_manifest_sha256':EXPORT,'teacher_binary_sha256':TEACHER,'extension_plan_sha256':a.plan_sha,'first_status_sha256':plan['first_status_sha256'],'candidate_counts':{'train':140000,'validation':f['candidate_counts']['validation']},'row_counts':counts,'qualified_over_100000':counts['train']>100000,'extended_accepted':len(extended),'extended_rejected':len(exclusions),'segment_receipts':segment_receipts,'matched_ledger_sha256':sha(a.output/'MATCHED_LABEL_LEDGER.jsonl'),'exclusion_sha256':sha(a.output/'EXCLUDED_LABELS.jsonl'),'matched_source_manifest_sha256':sha(a.output/'MATCHED_SOURCE_MANIFEST.json'),'validation_source_manifest_sha256':sha(a.output/'VALIDATION_SOURCE_MANIFEST.json'),'pack_A_sha256':sha(paths[0]/'manifest.json'),'pack_B_sha256':sha(paths[1]/'manifest.json'),'validation_reused_exactly':True,'new_validation_games':0,'known_cross_split_overlap':0,'historical_clearance':False}
 write(a.output/'STATUS.json',report);print(json.dumps(report,indent=2),flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('segment','merge'));p.add_argument('--inputs',type=Path,default=Path('/kaggle/input'));p.add_argument('--plan-sha',required=True);p.add_argument('--id',type=int,choices=range(4));p.add_argument('--probe',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--receipt-sha',action='append',default=[]);a=p.parse_args()
 ctx=load_context(a)
 if a.mode=='segment':need(a.id is not None,'segment ID required');segment(a,ctx)
 else:merge(a,ctx)
if __name__=='__main__':main()
