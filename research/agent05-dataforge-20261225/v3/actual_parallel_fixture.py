import sys,random,json,subprocess,time,hashlib,copy
from pathlib import Path
import chess
import source_v3_parallel as v
root=Path.cwd();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();engine=root/'gen17-night/selfplay_equalgame_scout_realized_noteacher';net=root/'gen17-recovery/gen13-c0.bnn'
assert sha(engine)=='d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920' and sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
cmd=[str(engine),'--eval-file',str(net),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5'];jobs=[]
for i in range(2600999000,2600999008):
 b=chess.Board();r=random.Random(i);moves=[]
 for san in ('e4','e5','Nf3','Nc6'):
  m=b.parse_san(san);b.push(m);moves.append(m.uci())
 while len(moves)<12:
  pool=sorted([m for m in b.legal_moves if not b.gives_check(m) and not b.is_capture(m) and b.piece_type_at(m.from_square) in (chess.PAWN,chess.KNIGHT,chess.BISHOP)],key=lambda x:x.uci());m=r.choice(pool);moves.append(m.uci());b.push(m)
 jobs.append((i,moves))
assert len({tuple(m)for i,m in jobs})==8
batches=[''.join(str(i)+' '+' '.join(m)+'\n'for i,m in jobs[j:j+4]).encode()for j in (0,4)]
t=time.monotonic();sr=[]
for b in batches:
 p=subprocess.run(cmd,input=b,capture_output=True,check=True,timeout=90,env={**__import__('os').environ,'OMP_NUM_THREADS':'1'});sr.append((p.stdout,p.stderr))
serial_s=time.monotonic()-t;t=time.monotonic();pr=v.parallel_wave(cmd,batches);parallel_s=time.monotonic()-t
sys.path.insert(0,str(root/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
paths=[]
strip={'seconds_sampled','seconds_fast','game_seconds'};results=[];legal=0;nodes=0;over={};timediff=0;fullbyte=[]
for k,(s,p) in enumerate(zip(sr,pr)):
 a=list(map(json.loads,s[0].splitlines()));b=list(map(json.loads,p[0].splitlines()));assert len(a)==len(b)==4;fullbyte.append(s==p)
 for x,y,(idx,moves) in zip(a,b,jobs[k*4:k*4+4]):
  assert x['index']==y['index']==idx and x['moves'][:12]==y['moves'][:12]==moves
  xc=copy.deepcopy(x);yc=copy.deepcopy(y);timediff+=any(xc['stats'][key]!=yc['stats'][key]for key in strip)
  for key in strip:xc['stats'].pop(key);yc['stats'].pop(key)
  assert xc==yc,(idx,xc,yc)
  board=chess.Board();keys=[digest(board)]
  for u in x['moves']:
   assert chess.Move.from_uci(u)in board.legal_moves;board.push_uci(u);legal+=1;keys.append(digest(board))
  paths.append({'seed':idx,'path_keys':keys});nodes+=x['stats']['nodes_fast']+x['stats']['nodes_scout'];over[x['over']]=over.get(x['over'],0)+1
 results.append({'batch':k,'serial_stdout_sha256':hashlib.sha256(s[0]).hexdigest(),'parallel_stdout_sha256':hashlib.sha256(p[0]).hexdigest(),'stderr_exact':s[1]==p[1],'serial_stderr_bytes':len(s[1]),'parallel_stderr_bytes':len(p[1]),'non_timing_game_data_exact':True})
receipt={'scope':'technical fixture only; reserved seed2600999000–2600999015 never source/training/test; no production V3','binary_sha256':sha(engine),'net_sha256':sha(net),'parallel_driver_sha256':sha(Path(v.__file__)),'games':8,'actual_legal_plies':legal,'actual_nodes_each_arm':nodes,'termination':over,'full_output_byte_exact_each_batch':fullbyte,'actual_game_data_except_timing_exact':True,'timing_fields_excluded':sorted(strip),'games_with_different_timing':timediff,'serial_seconds':serial_s,'parallel_seconds':parallel_s,'results':results,'processes_communicated_and_exited':True}
print(json.dumps(receipt,sort_keys=True));Path('day25-expansion/agent05-v3/TECHNICAL-PATH-EXCLUSION.json').write_text(json.dumps({'schema':'V3_TECHNICAL_ONLY_EXCLUSION_V1','reserved_seeds':[2600999000,2600999015],'source_training_test_eligible':False,'fixture_scope':'technical serial/parallel only; digest replay verified','paths':paths},sort_keys=True,separators=(',',':'))+'\n');Path('day25-expansion/agent05-v3/TECHNICAL-PATH-FIXTURE-REPLAY.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
