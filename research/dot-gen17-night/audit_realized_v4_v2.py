#!/usr/bin/env python3
"""Independent full legal replay and sample-lineage audit of completed V4 shards.
Does not authorize training or change source bytes."""
import collections,hashlib,importlib.util,json,pathlib,sys
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent
C=P/'claude-exclusions'
spec=importlib.util.spec_from_file_location('claude_hm',C/'holdout_manifest_claude.py')
hm=importlib.util.module_from_spec(spec);spec.loader.exec_module(hm)
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
pins={C/'union.u64':'81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453',
 P.parent/'kaggle-partial-holdout/tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',
 P.parent/'kaggle-partial-holdout/tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'}
for p,h in pins.items(): assert sha(p)==h
held=np.unique(np.concatenate([np.fromfile(p,'<u8') for p in pins]))
def digest(rows):
    v=[hm.fen_board(*r['fen'].split()[:2]) for r in rows]
    b=np.array([i[0] for i in v],np.uint8); s=np.array([i[1] for i in v],np.uint8)
    return hm.canon_digests(b,s)
def membership(a): 
    if not len(a):return np.array([],dtype=bool)
    idx=np.searchsorted(held,a)
    return (idx<len(held)) & (held[np.minimum(idx,len(held)-1)]==a)
def lines(p):return [json.loads(x) for x in p.open()]
def terminal(b):
    r=b.result(claim_draw=False)
    if r=='*' and (b.is_repetition(3) or b.is_fifty_moves()):return '1/2-1/2'
    return r
def fixtures():
    b=chess.Board()
    for m in ['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1']: b.push_uci(m)
    assert b.can_claim_threefold_repetition() and terminal(b)=='*'
    b.push_uci('f6g8');assert terminal(b)=='1/2-1/2'
    b=chess.Board('8/8/8/3k4/8/5K2/4R3/8 w - - 99 50')
    assert b.can_claim_fifty_moves() and terminal(b)=='*'
    b.push_uci('e2e3');assert terminal(b)=='1/2-1/2'
    assert membership(digest([{'fen':chess.STARTING_FEN}]))[0]
    assert not membership(digest([{'fen':'8/8/8/3k4/8/5K2/4N3/8 w - - 0 1'}]))[0]
fixtures()
out=pathlib.Path(sys.argv[1]);assert not out.exists()
allkeys=set();allgames=set();total=collections.Counter();shards={}
manifest=pathlib.Path(sys.argv[2]); assert sha(manifest)==sys.argv[3]
m=json.loads(manifest.read_text()); assert not m['training_authorized']
selected=[]
for entry in m['shards']:
    d=P/entry['name']; assert sha(d/'REPORT.json')==entry['rep_sha256']
    r=json.loads((d/'REPORT.json').read_text())
    realized='realized claims only' in (r.get('production_method') or '')
    if r['seeds'][0]>=244700000: assert realized, d.name
    if not realized: continue
    assert entry['archive_receipt']['remote_readback']
    assert sha(P/entry['archive_name'])==entry['archive_receipt']['sha256']
    assert entry['seed_range']==r['seeds'] and entry['counts']['retained']==r['eligible_local_candidates']
    selected.append((d,r))
assert selected
expected=sum(r['eligible_local_candidates'] for d,r in selected)
assert tuple(d.name for d,r in selected)==tuple(sorted(d.name for d,r in selected))
for d,r in selected:
    assert not r['training_authorized']
    assert all(sha(d/n)==h for n,h in r['files'].items())
    rr=lines(d/'retained.jsonl'); ex=lines(d/'excluded.jsonl'); gg=lines(d/'games-complete.jsonl')
    raw={}; jobs=dict(json.loads((d/'jobs.json').read_text()))
    for f in d.glob('worker*.jsonl'):
        for g in lines(f):
            i=g['index'];assert i not in raw;raw[i]=g
    assert sorted(raw)==sorted(jobs)==list(range(r['seeds'][0],r['seeds'][1]+1))
    rows={};excluded={}
    for x in rr:
        i=int(x['game_id'].rsplit('-',1)[1]);k=(i,x['ply']);assert k not in rows;rows[k]=x
    for x in ex:
        i=int(x['game_id'].rsplit('-',1)[1]);k=(i,x['ply']);assert k not in excluded and k not in rows;excluded[k]=x
    games={g['seed']:g for g in gg};assert len(games)==len(gg)
    replayed=collections.Counter(); observed={};seen=set();boardrows=[]
    for i,g in sorted(raw.items()):
        moves=g['moves'];assert moves[:len(jobs[i])]==jobs[i];s=g['stats']
        assert s['nodes_are_real'] and g['over'] not in ('threefold-next','50claim')
        b=chess.Board();samples={x['ply']:x for x in g['samples']};assert len(samples)==len(g['samples'])
        assert sum(x['actual_nodes'] for x in samples.values())==s['nodes_sampled']
        for ply,move in enumerate(moves):
            if ply in samples:
                t=samples[ply];assert chess.Move.from_uci(t['bestmove']) in b.legal_moves
                observed[(i,ply)]=(t,b.fen(en_passant='legal'),b.turn,chess.popcount(b.occupied))
            b.push_uci(move)
        result=terminal(b)
        if g['over']=='opening_rejected':
            assert not s['scout_accepted'] and not samples and not s['nodes_fast'] and i not in games
            replayed['rejected']+=1
        else:
            assert s['scout_accepted'] and s['nodes_scout']==20000 and abs(s['scout_cp'])<=100
            if result=='*':
                assert g['over']=='ply-limit' and i not in games;replayed['censored']+=1
            else:
                q=games[i];assert q['moves']==moves and q['termination']==g['over'] and q['result']==result
                replayed['terminal']+=1
                for ply,t in samples.items():
                    k=(i,ply);tt,fen,turn,pieces=observed[k];assert tt==t
                    eligible=t['cp'] is not None and t['depth']>=2 and abs(t['cp'])<=1000 and t['actual_nodes']==40000
                    if not eligible:
                        assert k not in rows and k not in excluded;continue
                    assert (k in rows) != (k in excluded);seen.add(k)
                    if k in excluded:continue
                    x=rows[k];assert x['fen']==fen and x['teacher_cp_stm']==t['cp'] and x['depth']==t['depth'] and x['actual_nodes']==t['actual_nodes'] and x['bestmove']==t['bestmove']
                    assert x['pieces']==pieces and x['stm']==('white' if turn else 'black')
                    assert x['game_result_white']==result and x['outcome_stm']==(0.5 if result=='1/2-1/2' else float((result=='1-0')==turn))
                    split='devval' if hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{i}'.encode()).digest()[0]<32 else 'train_candidate'
                    assert x['split']==split
    assert seen==set(rows)|set(excluded) and replayed['terminal']==len(games)==r['valid_complete_games']
    a=digest(rr); assert len(a)==len(rr) and not membership(a).any()
    assert all(int.from_bytes(bytes.fromhex(x['network_symmetry_sha256'])[:8],'little')==int(v) for x,v in zip(rr,a))
    keys={x['network_symmetry_sha256'] for x in rr};assert len(keys)==len(rr)==r['eligible_local_candidates'] and not keys&allkeys
    assert not allgames&set(raw);allgames.update(raw);allkeys.update(keys)
    counts=dict(replayed,retained=len(rr),candidate_exclusions=len(ex),zero_prospective_claims=True,zero_historical_frozen_hits=True)
    total.update(replayed);total['retained']+=len(rr);total['candidate_exclusions']+=len(ex)
    shards[d.name]={'counts':counts,'report_sha256':sha(d/'REPORT.json'),'rows_sha256':sha(d/'retained.jsonl'),'seed_range':r['seeds']}
    print(d.name,counts,flush=True)
assert shards and len(shards)==len(selected) and total['retained']==expected
result={'status':'TECHNICAL_PASS_RESEARCH_QUARANTINE','training_authorized':False,'scope':'realized V4 completed shards only; full legal replay, original-sample lineage, own teacher exact 40k, frozen digest checks; newer external/local holdout gates missing','tested_fixtures':'prospective versus reached 3fold and 50; known held positive and independent negative','source_sha256':sha(pathlib.Path(__file__)),'manifest_sha256':sha(manifest),'expected_retained':expected,'totals':dict(total),'shards':shards}
out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(sha(out),dict(total),flush=True)
