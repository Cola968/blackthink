import os,sys,pathlib,subprocess,chess,json,hashlib,time,statistics
D=pathlib.Path('/tmp/AG03-G3-RUNNER-20261230')
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72/night/handover-g3')
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
M=json.loads((D/'manifest.json').read_text())
assert len(M['rows'])==48 and sha(D/'manifest.json')=='6a24f025a2fa4086a71e0c4cf4858157bad81903b2fff068a72a23ad4c51ff7f'
assert os.sched_getaffinity(0)=={8}
net=B/'g3-e04.bnn'; orig=B/'build/blackthink-ram72'; cand=D/'engine'
assert sha(net)=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
assert sha(orig)=='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
keys=set(); sys.path.insert(0,str(B.parent));from verify_night_selfplay import orbit
def query(r,arm):
 b=chess.Board()
 for u in r['history']: b.push_uci(u)
 assert b.fen()==r['fen']
 p=subprocess.Popen([str(orig if arm=='original' else cand)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 lines=[]
 def send(x):p.stdin.write(x+'\n');p.stdin.flush()
 def until(fn):
  while True:
   l=p.stdout.readline()
   if not l:raise RuntimeError('EOF '+str(lines[-5:]))
   l=l.rstrip();lines.append(l)
   if fn(l):return l
 try:
  send('uci');until(lambda l:l=='uciok')
  if arm!='original':
   assert any('option name RootRunnerDiag type spin default 0 min 0 max 1' in l for l in lines)
   if arm=='diag':send('setoption name RootRunnerDiag value 1')
  for x in ('Threads value 1','Hash value 64','EvalFile value '+str(net)):send('setoption name '+x)
  send('isready');until(lambda l:l=='readyok')
  send('ucinewgame');send('isready');until(lambda l:l=='readyok')
  send('position startpos moves '+' '.join(r['history']))
  send('go nodes 100000');last=until(lambda l:l.startswith('bestmove '))
  raw=[x for x in lines if x.startswith('info string ram72 nodes ')];assert len(raw)==1
  fields=dict(zip(raw[0].split()[3::2],raw[0].split()[4::2])); assert int(fields['nodes'])<=100000 and int(fields['depth'])>0
  mv=chess.Move.from_uci(last.split()[1]);assert mv in b.legal_moves and fields['played']==mv.uci()
  complete=[]
  for x in lines:
   if x.startswith('info depth ') and ' pv ' in x:
    z=x.split(); pv=z[z.index('pv')+1:]; q=b.copy(); keys.add(orbit(q))
    for u in pv:q.push_uci(u);keys.add(orbit(q))
    # deterministic semantic info only; timing and NPS excluded
    complete.append([z[z.index('depth')+1],z[z.index('score')+1:z.index('score')+3],z[z.index('nodes')+1],pv,'seldepth' in z])
  assert complete
  send('quit');p.wait(timeout=3)
  return {'arm':arm,'fields':fields,'complete':complete,'raw':lines,'bestmove':last}
 finally:
  if p.poll() is None:p.kill();p.wait()
def audit(a):
 attempts=[]; cur=None
 for l in a['raw']:
  if l.startswith('info string runner attempt '):
   z=list(map(int,l.split()[4:]));assert len(z)==10
   cur={'nominal':z[0],'requested':z[1],'a':z[2],'b':z[3],'score':z[4],'complete':z[5],'accepted':z[6],'nnext':z[7],'hint':z[8],'advance':z[9],'moves':[]};attempts.append(cur)
  if l.startswith('info string runner move '):
   z=l.split()[4:];assert cur and len(z)==7
   cur['moves'].append([int(z[0]),z[1],*map(int,z[2:])])
 assert attempts
 prev=[]
 for a in attempts:
  n=a['nominal'];s=a['score'];assert a['accepted']==int(a['complete'] and a['requested']==n and a['a']<s<a['b'])
  elig=[r for r in a['moves'] if a['accepted'] and r[2]>0 and r[3]>=n-1 and r[4]==s and r[5]<=r[4] and abs(r[5])<31744 and r[6]]
  elig.sort(key=lambda r:-r[5]);assert len(elig)==a['nnext']
  hint=prev[0][0] if len(prev)>=2 and prev[0][5]>prev[-1][5] else 0
  assert a['hint']==hint
  adv=next((r[2]-1 for r in a['moves'] if r[0]==hint and r[2]>0),-1)
  assert a['advance']==adv
  a['eligible']=bool(len(elig)>=2 and elig[0][5]>elig[-1][5]);a['observed_advance']=adv
  if a['complete'] and a['a']<s<a['b']:prev=elig
 return attempts
rows=[]
for i,r in enumerate(M['rows']):
 order=['original','off','diag'] if i%2==0 else ['diag','off','original']
 rr={a:query(r,a) for a in order}
 for a in ['off','diag']:
  assert all(rr['original'][x]==rr[a][x] for x in ['fields','complete','bestmove']),(i,a,rr['original']['fields'],rr[a]['fields'])
 assert not any('info string runner ' in l for l in rr['off']['raw'])
 aa=audit(rr['diag']);rows.append({'idx':r['idx'],'ply':r['ply'],'stratum':r['stratum'],'arms':rr,'attempts':aa})
 with (D/'raw.jsonl').open('a') as f:f.write(json.dumps(rows[-1],separators=(',',':'))+'\n')
 print(i,r['stratum'],sum(a['eligible'] for a in aa),max(a['advance'] for a in aa),flush=True)
(D/'eval-keys.hex').write_text(''.join(sorted(k.hex()+'\n' if isinstance(k,bytes) else str(k)+'\n' for k in keys)))
eligible=[r for r in rows if any(a['eligible'] for a in r['attempts'])]
adv=[r for r in rows if any(a['accepted'] and a['advance']>=2 for a in r['attempts'])]
counts={x:sum(r['stratum']==x for r in eligible) for x in sorted(set(r['stratum'] for r in rows))}
ne=sum(a['eligible'] for r in rows for a in r['attempts'])
result={'eligible_positions':len(eligible),'eligible_strata':counts,'eligible_iterations':ne,'advance_positions':len(adv),'off_and_diag_parity':len(rows),'total_actual_nodes':sum(int(a['fields']['nodes']) for r in rows for a in r['arms'].values()),'binary_sha':sha(cand),'raw_sha':sha(D/'raw.jsonl'),'key_sha':sha(D/'eval-keys.hex'),'key_count':len(keys),'pass':len(eligible)>=12 and counts.get('loss',0)>=4 and sum(v for k,v in counts.items() if k!='loss')>=4 and ne>=20 and len(adv)>=8}
(D/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(result,flush=True)

