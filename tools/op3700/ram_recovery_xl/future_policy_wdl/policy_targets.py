"""Inactive, audit-only own-label target format. Never trains or releases labels."""
import chess, hashlib, json, numpy as np, re
PROMO={None:0,chess.KNIGHT:1,chess.BISHOP:2,chess.ROOK:3,chess.QUEEN:4}; ACTIONS=64*64*5
FIELDS=('engine_sha256','net_sha256','instrumentation_sha256','source_trace_sha256','game_sha256','holdout_receipt_sha256','config_sha256','root_history_sha256','counts_sha256')
def need(ok,msg):
 if not ok: raise ValueError(msg)
def mirror(b):
 need(not b.chess960 and b.king(b.turn) is not None,'standard chess only'); return (56 if not b.turn else 0) ^ (7 if chess.square_file(b.king(b.turn))>=4 else 0)
def encode(b,m):
 need(m in b.legal_moves,'illegal move');k=mirror(b);return (((m.from_square^k)*64+(m.to_square^k))*5+PROMO[m.promotion])
def legal_map(b):
 d={encode(b,m):m.uci() for m in b.legal_moves};need(len(d)==b.legal_moves.count(),'collision');return d
def replay(moves,ply):
 need(type(ply) is int and 0<=ply<=len(moves),'invalid ply');b=chess.Board();root=None
 for i in range(len(moves)+1):
  if i==ply:root=b.copy(stack=True)
  if i==len(moves):break
  need(b.outcome(claim_draw=False) is None,'move after terminal');m=b.parse_uci(moves[i]);need(m.uci()==moves[i],'noncanonical move');b.push(m)
 return root,b
def root_hash(b):
 return hashlib.sha256(json.dumps([m.uci() for m in b.move_stack],separators=(',',':')).encode()).hexdigest()
def targets(moves,ply,policy=None,natural=None):
 root,end=replay(moves,ply); legal=legal_map(root); p=None; w=None
 if policy is not None:
  need(policy['kind']=='OWN_ROOT_VISITS_V1' and policy['root_history_sha256']==root_hash(root),'wrong policy type/history');counts=policy['counts'];need(type(counts) is dict and counts and set(counts)<=set(legal.values()) and all(type(v) is int and v>=0 for v in counts.values()) and sum(counts.values())>0,'unproven/illegal counts');z=sum(counts.values());p={a:counts.get(u,0)/z for a,u in legal.items()}
 if natural is not None:
  o=end.outcome(claim_draw=False);need(natural['kind']=='OWN_AUTOMATIC_TERMINAL_V1' and o is not None and o.result()==natural['result'] and o.termination.name==natural['termination'],'not genuine automatic outcome');w=1 if o.winner is None else 2 if o.winner==root.turn else 0
 return {'legal':tuple(sorted(legal)), 'policy':p,'wdl_available':w,'training_policy_mask':False,'training_wdl_mask':False}
def nll(scores,p,legal):
 z=np.array(scores,dtype=np.float64);need(z.shape==(len(legal),) and np.all(np.isfinite(z)),'score shape/finiteness');need(p is not None and set(p)==set(legal),'missing/misaligned policy');v=np.array([p[k] for k in legal]);need(np.all(v>=0) and np.isclose(v.sum(),1),'bad target');m=z.max();return float(m+np.log(np.exp(z-m).sum())-np.dot(v,z))
def h(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def validate_receipt(receipt,expected,counts):
 if not isinstance(receipt,dict) or not isinstance(expected,dict) or receipt!=expected:raise ValueError('receipt not pinned by independent verified manifest')
 if any(not isinstance(receipt.get(k),str) or not re.fullmatch('[0-9a-f]{64}',receipt[k]) for k in FIELDS):raise ValueError('missing hash')
 if receipt.get('kind')!='OWN_ROOT_VISITS_V1' or receipt.get('status')!='COMPLETE_VERIFIED_AUDIT_ONLY' or type(receipt.get('budget')) is not int or receipt['budget']<=0 or type(receipt.get('gid')) is not int or not 0<=receipt['gid']<2**32 or receipt['counts_sha256']!=h(counts):raise ValueError('invalid receipt fields or count hash')
 return {'verified_shape':True,'training_policy_mask':False,'training_wdl_mask':False}
