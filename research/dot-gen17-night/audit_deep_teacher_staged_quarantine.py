"""Independent validation of frozen matched teacher arms, no training or release authorization."""
import json,hashlib,pathlib,collections,subprocess,concurrent.futures,random,chess,sys
P=pathlib.Path(__file__).parent.resolve();D=P/'GEN17-DEEP-STAGED-10K-QUARANTINE'
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
rp=D/'REPORT.json';assert len(sys.argv)==2 and h(rp)==sys.argv[1];r=json.loads(rp.read_text())
assert not r['training_authorized'] and r['selected_rows']==10000 and 0<r['matched_rows']<=10000
for fname,sha in r['files'].items():assert h(D/fname)==sha
M=P/'GEN17-NIGHT-CUMULATIVE-V39.json';A=P/'REALIZED-V4-INDEPENDENT-AUDIT-V27-20261225.json'
assert h(M)==r['snapshot_sha256'] and h(A)==r['legal_audit_sha256'];man=json.loads(M.read_text());aud=json.loads(A.read_text())
S={x['name']:x for x in man['shards'] if x['name'] in aud['shards']}
ST=P.parent/'gen17-gpu-prep/GEN17-V4-realized-256297-quarantine/MASTER.json';assert h(ST)==r['staged_master_sha256']=='c1c2e564fb4321cb6d428d15d4146166d05a870f715f83a6cd03f1ecebbf5272';sm=json.loads(ST.read_text())
assert not sm['training_authorized']
allowed={}
for e in sm['specifications']:
 p=ST.parent/e['cohort']['file'];assert h(p)==e['cohort']['sha256']
 q=json.loads(p.read_text());assert not q['training_authorized'];f=p.parent/q['rows']['file'];assert h(f)==q['rows']['sha256']==S[q['cohort_id']]['retained_sha256']
 allowed[q['cohort_id']]=e['retained']
assert sum(allowed.values())==256297 and len(allowed)==28

def rows(f):return [json.loads(l) for l in f.open()]
co=rows(D/'FROZEN-COHORT.jsonl');a=rows(D/'RAW-40000.jsonl');b=rows(D/'RAW-160000.jsonl');matched=rows(D/'MATCHED-QUARANTINE.jsonl')
assert len(co)==len(a)==len(b)==10000 and len({x['game_id'] for x in co})==len({x['network_symmetry_sha256'] for x in co})==10000
assert [x['index'] for x in co]==[x['idx'] for x in a]==[x['idx'] for x in b]==list(range(10000))
wanted=collections.defaultdict(dict)
for x in co:
 assert x['source_shard'] in S and x['source_shard'] in allowed and x['actual_nodes']==40000
 wanted[x['source_shard']][x['game_id']]=x
checked=0; replayed=0
for name,games in wanted.items():
 base=P/name;src=base/'retained.jsonl';assert h(src)==S[name]['retained_sha256']
 row_by_game={x['game_id']:None for x in games.values()}
 for y in rows(src):
  x=games.get(y['game_id'])
  if x and y['network_symmetry_sha256']==x['network_symmetry_sha256']:
   assert y=={k:v for k,v in x.items() if k not in ('source_shard','index','history_moves')};assert row_by_game[y['game_id']] is None;row_by_game[y['game_id']]=y;checked+=1
 assert all(row_by_game.values())
 rep=json.loads((base/'REPORT.json').read_text());found=set()
 for f in base.glob('worker*.jsonl'):
  assert h(f)==rep['files'][f.name]
  for g in rows(f):
   x=games.get('GEN17-SELF-NNUE-'+str(g['index']))
   if x is None:continue
   assert x['game_id'] not in found;found.add(x['game_id'])
   board=chess.Board()
   assert g['moves'][:x['ply']]==x['history_moves']
   for u in g['moves']:board.push_uci(u)
   assert board.result(claim_draw=False)==x['game_result_white'] or (x['game_result_white']=='1/2-1/2' and ((g['over']=='threefold' and board.is_repetition(3)) or (g['over']=='50' and board.is_fifty_moves())))
   replayed+=1
 assert len(found)==len(games)
assert checked==replayed==10000
rejected=collections.Counter();accepted={}
for x,y,z in zip(co,a,b):
 board=chess.Board()
 for u in x['history_moves']:board.push_uci(u)
 assert board.fen(en_passant='legal')==x['fen']
 assert chess.Move.from_uci(y['move']) in board.legal_moves and chess.Move.from_uci(z['move']) in board.legal_moves
 assert (y['nodes'],y['depth'],y['move'],y['cp'])==(x['actual_nodes'],x['depth'],x['bestmove'],x['teacher_cp_stm'])
 if z['nodes']!=160000:rejected['nonexact_nodes']+=1
 elif z['depth']<2 or abs(z['cp'])>1000:rejected['mate_extreme_or_incomplete']+=1
 else:accepted[z['idx']]=(x,y,z)
assert dict(rejected)==r['rejects'] and len(accepted)==len(matched)
for row in matched:
 x,y,z=accepted.pop(row['index'])
 assert row=={**{k:v for k,v in x.items() if k not in ('history_moves',)},'teacher_40k':y,'teacher_160k':z}
assert not accepted
E=P/'deep_teacher_history';N=P.parent/'gen17-recovery/gen13-c0.bnn';assert h(E)==r['driver_sha256'] and h(N)==r['teacher_sha256']
sample=random.Random(20261225993).sample(range(10000),128)
def run(t):
 jobs=''.join(f"{i} {' '.join(co[i]['history_moves'])}\n" for i in sample[t::4])
 v=subprocess.check_output([str(E),str(N),'160000'],input=jobs,text=True)
 return [l.split('\t') for l in v.strip().splitlines()[1:]]
with concurrent.futures.ThreadPoolExecutor(4) as ex:res=sum(ex.map(run,range(4)),[])
assert sorted(int(x[0]) for x in res)==sorted(sample)
for i,n,d,m,c,t in res:
 z=b[int(i)];assert (int(n),int(d),m,int(c))==(z['nodes'],z['depth'],z['move'],z['cp'])
out={'status':'TECHNICAL_MATCHED_SOURCE_AND_DEEP_REPLAY_PASS_NO_TRAINING','source_report_sha256':h(rp),'staged_master_sha256':h(ST),'staged_rows':sum(allowed.values()),'rows_frozen':len(co),'source_rows_byte_identity_and_replayed_games':checked,'exact_40k_original_parity':len(a),'exact_matching_filters':len(matched),'rejects':dict(rejected),'fresh_independent_160k_exact_replay':len(res),'matched_split_counts':dict(collections.Counter(x['split'] for x in matched)),'training_authorized':False,'note':'All 10k original rows exact in staged 256297 quarantine source. Known gates only, latest external/Claude/local/crosscloud not cleared, plus separate upload authorization. Same positions twice, no additional unique positions.'}
f=D/'INDEPENDENT-AUDIT.json';f.write_text(json.dumps(out,indent=2));print(h(f),json.dumps(out))
