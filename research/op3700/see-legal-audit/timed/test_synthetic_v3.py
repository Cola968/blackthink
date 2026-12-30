import ast,base64,copy,pathlib,runpy,tempfile,json,chess,sys
D=pathlib.Path(__file__).parent
for f in ('timed_runner_v2.py','timed_audit_v3.py'):ast.parse((D/f).read_text())
r=runpy.run_path(str(D/'timed_runner_v2.py'));a=runpy.run_path(str(D/'timed_audit_v3.py'))
assert r['charge'](5_000_000_000,4_999_999_999)==50_000_001
assert r['charge'](5_000_000_000,5_000_000_000)is None
assert r['charge'](5_000_000_000,5_000_000_001)is None
assert r['charge'](500_000_000,499_000_000)==51_000_000
for x,y in [(-1,0),(0,-1),(True,0),(0,1.0)]:
 try:r['charge'](x,y);raise AssertionError('accepted invalid clock')
 except RuntimeError:pass
b=chess.Board();assert r['result_flag'](b)is None;b.turn=False;assert r['result_flag'](b)is None
b=chess.Board('8/8/8/8/8/8/6k1/K7 w - - 0 1');assert r['result_flag'](b)=='1/2-1/2'
m=r['load_manifest'](D/'manifest.json');assert len(m['starts'])==200
assert a['bootstrap']([1]*200)['elo']==0 and a['bootstrap']([1]*200)['elo_ci95']==[0,0]
assert [a['outcome_score']('1-0',v)for v in [True,False]]==[1,0]
# Synthetic non-played partial journal with a preselected root and fake UCI metadata.
# No subprocess, no engine; negative clock arithmetic and rejected invalid cap.
with tempfile.TemporaryDirectory()as tmp:
 t=pathlib.Path(tmp);s=m['starts'][0];b=r['board'](s['history']);u=next(iter(b.legal_moves)).uci();end=10_000_000_000
 setup={'manifest_sha':r['MF'],'base_sha':r['BASE'],'candidate_sha':r['CAND'],'net_sha':r['NET'],'tc':'5+0.05','cpus':[0,1,2,3],'monitor_cpu':4,'runner_sha':a['RUNNER'],'lease_end_monotonic_ns':end}
 (t/'setup.json').write_text(json.dumps(setup));k=dict(index=0,pair=s['id'],candidate_white=True,cpu=0)
 opts=['option name Threads type spin default 1 min 1 max 16']
 ev=[dict(event='worker_start',slot=0,cpu=0,pid=100,pgid=100,lease_end_ns=end),dict(event='game_start',**k,initial_clocks_ns=[r['START']]*2)]
 net=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/handover-g3/g3-e04.bnn')
 setup_cmd='\n'.join(['setoption name Threads value 1','setoption name Hash value 64','setoption name OwnBook value false','setoption name Ponder value false','setoption name Move Overhead value 30','setoption name EvalMode value nnue','setoption name EvalFile value '+str(net),'ucinewgame','isready'])+'\n'
 for arm in (True,False):ev.append(dict(event='engine_setup',**k,candidate=arm,pid=200+int(arm),proc_start_ticks=200,pgid=100,affinity=[0],sent_options=setup_cmd,options=opts,lines=opts+['uciok','info string EvalFile loaded: hidden 768','readyok']))
 clocks=[r['START']]*2;post=clocks.copy();post[0 if b.turn else 1]-=100_000_000;post[0 if b.turn else 1]+=r['INC']
 cmd='position startpos moves '+' '.join(s['history'])+'\ngo wtime 5000 btime 5000 winc 50 binc 50\n'
 ev.append(dict(event='dispatch_intent',**k,ply=0,candidate=b.turn,pre_clocks_ns=clocks,command=cmd,intent_ns=99999999))
 ev.append(dict(event='dispatch_sent',**k,ply=0,candidate=b.turn,start_ns=100000000,write_done_ns=100000001,bytes=len(cmd)))
 lines=['info string ram72 nodes 100 score 0 depth 1 completed '+u+' played '+u+' hidden 768','bestmove '+u]
 ev.append(dict(event='search_received',**k,ply=0,candidate=b.turn,observed_ns=200000000,lines=lines,raw_b64=base64.b64encode(('\n'.join(lines)+'\n').encode()).decode()))
 ev.append(dict(event='move',**k,ply=0,candidate=b.turn,uci=u,pre_clocks_ns=clocks,post_clocks_ns=post,start_ns=100000000,observed_ns=200000000,elapsed_ns=100000000,lines=['info string ram72 nodes 100 score 0 depth 1 completed '+u+' played '+u+' hidden 768','bestmove '+u]))
 ev.append(dict(event='game_end',**k,result=None,reason='LEASE_DEADLINE',candidate_score=None))
 ev.append(dict(event='worker_end',slot=0,cpu=0))
 def write(rows):
  f=t/'lane-0.jsonl';f.write_text(''.join(json.dumps(x)+'\n'for x in rows))
  (t/'receipt.json').write_text(json.dumps(dict(setup_sha=a['sha'](t/'setup.json'),ledger_sha={f.name:a['sha'](f)},pins_unchanged=True,surviving_groups=[],forced_groups=[],worker_exitcodes=[0]*4)))
 def salvage(name):return a['salvage'](D/'manifest.json',t,t/name,D/'eval-only-source-paths.hex',D/'eval-only-source-game-ids.txt')
 write(ev);salvage('out');a['audit'](D/'manifest.json',t,t/'out')
 report=json.loads((t/'out/report.json').read_text());assert not report['primary_valid'] and report['attempted_games']==1 and report['complete_pairs']==0 and report['actual_plies']==1 and report['paired_primary']is None and report['eval_only_keys']>=28132
 sr=a['salvage'](D/'manifest.json',t,t/'salvage',D/'eval-only-source-paths.hex',D/'eval-only-source-game-ids.txt');assert sr['source_keys']==28132 and sr['all_recovered_keys']>=28132
 # Preserve legal paths from durable observed lines after a malformed final journal record.
 with (t/'lane-0.jsonl').open('a')as f:f.write('{malformed')
 sr=a['salvage'](D/'manifest.json',t,t/'salvage2',D/'eval-only-source-paths.hex',D/'eval-only-source-game-ids.txt');assert sr['issues']['malformed_JSON']==1
 original=copy.deepcopy(ev)
 try:salvage('salvage2');raise AssertionError('salvage overwrite accepted')
 except FileExistsError:pass
 assert a['sha'](t/'salvage2/salvage-eval-only-orbits.hex')==sr['keys_sha']
 def reject(rows,name,msg):
  write(rows);salvage(name)
  try:a['audit'](D/'manifest.json',t,t/name);raise AssertionError('bad audit accepted '+name)
  except RuntimeError as err:assert str(err)==msg,(name,str(err))
 bad=copy.deepcopy(original);bad[-3]['post_clocks_ns'][0]+=1;reject(bad,'bad-clock','clock arithmetic')
 bad=copy.deepcopy(original);bad[-3]['observed_ns']-=1;bad[-3]['elapsed_ns']-=1;bad[-3]['post_clocks_ns'][0 if b.turn else 1]+=1;reject(bad,'bad-observation','bestmove chunk timestamp mismatch')
 # Deadline must not override a bestmove observed before the clock/lease cutoff.
 def deadline(rows,observed):
  q=rows[-3];q.update(event='deadline',observed_ns=observed,clock_deadline_ns=5100000000,lease_deadline_ns=end,engine_poll=None)
  rows[-2].update(reason='CLOCK_FLAG_PENDING_REFEREE')
 bad=copy.deepcopy(original);deadline(bad,5200000000);reject(bad,'bad-timely-flag','timely bestmove before deadline')
 bad=copy.deepcopy(original);bad[-4]['observed_ns']=6000000000;deadline(bad,5200000000);reject(bad,'bad-deadline-order','deadline arithmetic/receipt ordering')
 late=copy.deepcopy(original);late[-4]['observed_ns']=5200000000;deadline(late,5200000000);write(late);salvage('late-flag');a['audit'](D/'manifest.json',t,t/'late-flag');rr=json.loads((t/'late-flag/report.json').read_text());assert rr['flags'] and not rr['primary_valid']
 # Split bestmove across raw chunks: timestamp is the chunk completing the line, not an earlier partial chunk.
 split=copy.deepcopy(original);chunk=split[-4];first=(lines[0]+'\n'+'best').encode();second=('move '+u+'\n').encode();one=copy.deepcopy(chunk);one.update(observed_ns=190000000,lines=[lines[0]],raw_b64=base64.b64encode(first).decode());two=copy.deepcopy(chunk);two.update(lines=[lines[1]],raw_b64=base64.b64encode(second).decode());split[-4:-3]=[one,two];write(split);salvage('split');a['audit'](D/'manifest.json',t,t/'split');assert json.loads((t/'split/report.json').read_text())['actual_plies']==1
print('synthetic/metadata PASS; no engine startup, no timed match')

