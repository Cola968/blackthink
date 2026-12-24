#!/usr/bin/env python3
"""Conservative WDL-only mask: preserve all original labels and source bytes.
A game ending on a *prospective* claim is not a reliable realized outcome.
"""
import collections, hashlib, json, pathlib, sys
import chess
P=pathlib.Path(__file__).resolve().parent
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()

def mask_result(terminal, native_reason):
    if native_reason in ('threefold-next','50claim'):
        return True
    if terminal.result(claim_draw=False) != '*':
        return False
    if terminal.is_repetition(3) or terminal.is_fifty_moves():
        return False
    if terminal.can_claim_draw():
        return True
    raise ValueError('no realized or claimable terminal outcome')

def tests():
    b=chess.Board()
    for m in ['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1']:
        b.push_uci(m)
    assert b.can_claim_threefold_repetition() and not b.is_repetition(3)
    assert mask_result(b,'threefold-next') and mask_result(b,'other')
    b.push_uci('f6g8'); assert b.is_repetition(3) and not mask_result(b,'threefold')
    b=chess.Board('8/8/8/3k4/8/5K2/4R3/8 w - - 99 50')
    assert b.can_claim_fifty_moves() and not b.is_fifty_moves() and mask_result(b,'50claim')
    b.push_uci('e2e3'); assert b.is_fifty_moves() and not mask_result(b,'50')
    b=chess.Board();
    for m in ['f2f3','e7e5','g2g4','d8h4']: b.push_uci(m)
    assert b.is_checkmate() and not mask_result(b,'checkmate')
    try: mask_result(chess.Board(),'cap')
    except ValueError: pass
    else: raise AssertionError('unresolved allowed')

def main():
    tests(); cohorts={}; total=collections.Counter(); dirs=[]
    for d in sorted(P.glob('shard-*')):
        if not (d/'REPORT.json').exists(): continue
        rep=json.loads((d/'REPORT.json').read_text());
        if not rep.get('production_method','').startswith('equal-game'): continue
        rows=d/'retained.jsonl'; games=d/'games-complete.jsonl'
        assert all(sha(d/n)==rep['files'][n] for n in ('retained.jsonl','games-complete.jsonl'))
        counts=collections.Counter(); game_rows=collections.Counter(); game_mask={}; reasons=collections.Counter()
        for l in games.open():
            g=json.loads(l); b=chess.Board()
            for m in g['moves']: b.push_uci(m)
            assert b.result(claim_draw=True)==g['result']!='*'
            m=mask_result(b,g['termination']); assert not m or g['result']=='1/2-1/2'
            assert g['seed'] not in game_mask; game_mask[g['seed']]=m
            counts['games']+=1; counts['unknown_games']+=m
            if m: reasons[g['termination']]+=1
        keys=[]
        for l in rows.open():
            x=json.loads(l); i=int(x['game_id'].rsplit('-',1)[1]); m=game_mask[i]; game_rows[i]+=1
            counts['rows']+=1; counts['unknown_rows']+=m
            if m: keys.append(x['network_symmetry_sha256'])
        assert len(keys)==len(set(keys)); total.update(counts)
        cohorts[d.name]={'counts':dict(counts),'masked_reasons':dict(reasons),'masked_game_ids':[k for k,m in sorted(game_mask.items()) if m],'masked_position_keys_sha256':hashlib.sha256(''.join(sorted(keys)).encode()).hexdigest(),'source_sha256':{f.name:sha(f) for f in (rows,games)}}
        print(d.name,dict(counts),flush=True)
    out=P/'WDL-CLAIM-AUDIT-20261224.json';out.write_text(json.dumps({'status':'QUARANTINE_WDL_MASK_ONLY','training_authorized':False,'target_policy':'Unknown WDL=255; CP labels unchanged; no speculative game draw blended. Actual threefold/50 allowed as realized adjudication; may still be weak result, initial recipe lambda=0.','tests':'four legal replay cases plus unresolved reject','totals':dict(total),'shards':cohorts},indent=2,sort_keys=True)+'\n');print(sha(out),dict(total),flush=True)
if __name__=='__main__':main()
