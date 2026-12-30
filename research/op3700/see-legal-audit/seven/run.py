import json,chess,pathlib,os,sys,hashlib
assert os.sched_getaffinity(0)=={6}
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72')
D=pathlib.Path('/tmp/AG03-SEE-SEVEN-20261230')
sys.path.insert(0,str(B/'night'));from verify_night_selfplay import orbit
V=[0,100,310,330,500,950,20000];keys=set()
def gain(b,m):return (100 if b.is_en_passant(m) else V[b.piece_type_at(m.to_square) or 0])+(V[m.promotion]-100 if m.promotion else 0)
def recurse(b,t,first,sumval,mode):
 keys.add(orbit(b))
 options=[(sumval,[])]; moves=[m for m in b.legal_moves if m.to_square==t and b.is_capture(m)]
 if mode=='lva' and moves:moves=[min(moves,key=lambda m:(b.piece_type_at(m.from_square),m.from_square,m.promotion or 0))]
 for m in moves:
  x=gain(b,m)*(1 if b.turn==first else -1);b.push(m);v,path=recurse(b,t,first,sumval+x,mode);b.pop()
  options.append((v,[m.uci()]+path))
 return (max if b.turn==first else min)(options,key=lambda x:x[0])
def source_trace(b,m,T):
 t=m.to_square;f=m.from_square;us=b.turn;occ=(b.occupied&~chess.BB_SQUARES[f])|chess.BB_SQUARES[t]
 if b.is_en_passant(m):occ^=chess.BB_SQUARES[t+(-8 if us else 8)]
 margin=gain(b,m)-T; bal=V[m.promotion or b.piece_type_at(f)]-margin
 out={'threshold':T,'gain':gain(b,m),'margin':margin,'initial_balance':bal,'steps':[]}
 if margin<0:out['return']=False;out['reason']='gain';return out
 if bal<=0:out['return']=True;out['reason']='initial_balance';return out
 stm=not us;result=1
 while True:
  attackers=sum((b.attackers_mask(c,t,occ)&occ) for c in [False,True]);mine=attackers&b.occupied_co[stm]
  static_pins=[s for s in chess.scan_forward(mine) if b.is_pinned(stm,s) and not(chess.ray(b.king(stm),s)&chess.BB_SQUARES[t])]
  removed=[]
  for s in static_pins:
   o=occ^chess.BB_SQUARES[s]
   theirs=b.attackers_mask(not stm,b.king(stm),o)&o&(b.bishops|b.rooks|b.queens)&chess.ray(b.king(stm),s)
   if theirs:mine^=chess.BB_SQUARES[s];removed.append(chess.square_name(s))
  if not mine:out['return']=bool(result);out['reason']='no_attacker';return out
  s=min(chess.scan_forward(mine),key=lambda q:(b.piece_type_at(q),q));p=b.piece_type_at(s);result^=1
  step={'side':'white'if stm else'black','candidate_origin':chess.square_name(s),'piece':chess.piece_symbol(p),'all_origins':[chess.square_name(q)for q in chess.scan_forward(mine)],'static_pin_removed':removed,'result_bit':result}
  out['steps'].append(step)
  if p==chess.KING:
   out['return']=bool(result^1)if attackers&b.occupied_co[not stm] else bool(result);out['reason']='king';return out
  bal=V[p]-bal;step['balance']=bal
  if bal<result:out['return']=bool(result);out['reason']='balance';return out
  occ^=chess.BB_SQUARES[s];stm=not stm
rows=[]
for l in open(B/'endgame/see-independent-oracle-20261230/comparison.jsonl'):
 r=json.loads(l)
 if r['oracle']==r['fix']:continue
 b=chess.Board(r['fen']);m=b.parse_uci(r['move']);assert b.is_valid() and m in b.legal_moves
 keys.add(orbit(b));first=b.turn;g=gain(b,m);q=b.copy();q.push(m)
 exact,p=recurse(q,m.to_square,first,g,'exact');lva,lp=recurse(q,m.to_square,first,g,'lva')
 assert exact==r['oracle'];rs=[source_trace(b,m,T)for T in sorted({exact,exact+1,r['fix'],r['fix']+1})]
 assert all(z['return']==(z['threshold']<=r['fix'])for z in rs),(r,rs)
 r.update(exact_principal=[m.uci()]+p,legal_lva=lva,legal_lva_principal=[m.uci()]+lp,source_threshold_traces=rs);rows.append(r)
 print(r['move'],r['gid'],r['ply'],'oracle',exact,p,'LVA',lva,lp,'source',r['fix'])
 for x in rs:print(x['threshold'],x['return'],[(y['side'],y['candidate_origin'],y.get('balance'),y['static_pin_removed'])for y in x['steps']],x['reason'])
assert len(rows)==7
(D/'report.json').write_text(json.dumps(rows,indent=2)+'\n');(D/'eval-only-orbits.hex').write_text(''.join(k.hex()+'\n'for k in sorted(keys)));print('keys',len(keys))

