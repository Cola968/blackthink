"""what Ram's complete games can give: policy and result labels, counted in the two samples (1,000 games V2, 200 games M). A played move counts as the proven best move of its search only if the record says so (aligned) and the search was complete"""
import collections,json,zipfile,chess
for z,n in (('ram-g4/ram-g4-v2-audit-sample-and-provenance-20261230.zip','initial/sealed-games-original.jsonl'),('ram-g4/OP3700-MID200-EVAL-ONLY-QUARANTINE.zip','games.jsonl')):
    G=[json.loads(l) for l in zipfile.ZipFile(z).open(n)]; c=collections.Counter(); T=collections.Counter(); R=collections.Counter(); keys=collections.Counter(); wr=collections.Counter()
    for g in G:
        T[g['termination']]+=1; R[g['result']]+=1; c['claims possible (games)']+=bool(g['claims']); b=chess.Board(g['initial_fen']); [b.push_uci(m) for m in g['prefix']]; res={'1-0':1,'0-1':-1,'1/2-1/2':0}[g['result']]; adj=None; w=0; dead=0; dd=False; ply=0
        for s in g['search']:
            m=chess.Move.from_uci(s['uci']); c['searched moves']+=1; keys['aligned' if s['aligned'] else 'not aligned']+=1; keys['sel']+=bool(s['sel']); keys['protected_rejected']+=bool(s['protected_rejected'])
            ok=s['aligned'] and not s['protected_rejected'] and s['nodes']>=.98*g['budget'] or False
            sharp=b.is_check() or b.is_capture(m) or m.promotion; c['proven best, full budget']+=bool(ok); c['proven best, sharp']+=bool(ok and sharp); c['proven best, quiet']+=bool(ok and not sharp); c['short search']+=s['nodes']<.98*g['budget']
            v=s['cp'] if s['cp'] is not None else 0; c['no centipawn score']+=s['cp'] is None; cp=v if b.turn else -v; w=(w+1 if w>0 else 1) if cp>=1000 else (w-1 if w<0 else -1) if cp<=-1000 else 0
            if adj is None and abs(w)>=4: adj=1 if w>0 else -1
            dead=dead+1 if ply>=40 and abs(cp)<10 and s['cp'] is not None and chess.popcount(b.occupied)<16 else 0; ply+=1
            if adj is None and not dd and dead>=10: dd=True; wr['draw rule (first)']+=1; wr['draw rule wrong']+=res!=0
            b.push(m)
        if adj is not None: wr['four moves over 1000']+=1; wr['but result different']+=adj!=res
    print(n,'games',len(G)); print('  ',dict(c)); print('  ',dict(keys)); print('  ends',dict(T),'results',dict(R)); print('   would our adjudication have been right?',dict(wr))
