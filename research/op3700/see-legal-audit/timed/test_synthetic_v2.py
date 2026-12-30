import ast,base64,pathlib,runpy,tempfile,json,chess,sys
D=pathlib.Path(__file__).parent
for f in ('timed_runner_v2.py','timed_audit_v2.py'):ast.parse((D/f).read_text())
r=runpy.run_path(str(D/'timed_runner_v2.py'));a=runpy.run_path(str(D/'timed_audit_v2.py'))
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
 write(ev);a['audit'](D/'manifest.json',t,t/'out')
 report=json.loads((t/'out/report.json').read_text());assert not report['primary_valid'] and report['attempted_games']==1 and report['complete_pairs']==0 and report['actual_plies']==1 and report['paired_primary']is None
 sr=a['salvage'](D/'manifest.json',t,t/'salvage',D/'eval-only-source-paths.hex',D/'eval-only-source-game-ids.txt');assert sr['source_keys']==28132 and sr['all_recovered_keys']>=28132
 # Preserve legal paths from durable observed lines after a malformed final journal record.
 with (t/'lane-0.jsonl').open('a')as f:f.write('{malformed')
 sr=a['salvage'](D/'manifest.json',t,t/'salvage2',D/'eval-only-source-paths.hex',D/'eval-only-source-game-ids.txt');assert sr['issues']['malformed_JSON']==1
 ev[-3]['post_clocks_ns'][0]+=1;write(ev)
 try:a['audit'](D/'manifest.json',t,t/'bad');raise AssertionError('bad clock accepted')
 except RuntimeError as err:assert str(err)=='clock arithmetic'
print('synthetic/metadata PASS; no engine startup, no timed match')

