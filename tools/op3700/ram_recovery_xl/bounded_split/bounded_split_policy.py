"""Alternative independent TeacherXL research protocol. INACTIVE without explicit selection.
Not native MultiPV: equal independent cold restricted searches (max 3), total actual nodes <=5000.
This module is not a standalone launcher or grant generator.
"""
import hashlib, re
import chess
import teacherxl_checkpoint_contract as c
from teacherxl_runner import Engine,NATIVE,parse_info,record_pv,append,need
POLICY='SPLIT_SINGLEPV_EQUAL_COLD_SEARCHMOVES_5K_CAP_V1_AUTO_ONLY'
CAP_SEMANTICS='ACCEPTED_NATIVE_CAP_REJECT_OVERRUN_NOT_PHYSICAL_GUARANTEE'
MAX_TOTAL=5000
MAX_CANDIDATES=3
MATE=32000
MATE_BOUND=MATE-2*128 # pinned MAX_PLY=128
# Guard is not a user identity verification API; root must independently validate actual
# selection source and pin artifact digest. Merely specifying this string is insufficient.
def check_selected(plan, grant, selection, *, verified_selection_sha):
    need(plan.get('node_cap_semantics')==CAP_SEMANTICS and plan.get('variation_policy')==POLICY and plan.get('variation_policy_version')==1,'alternate plan not explicitly selected')
    need(c.digest(selection)==verified_selection_sha and plan.get('policy_selection_sha')==verified_selection_sha,'selection receipt digest mismatch')
    need(selection.get('node_cap_semantics')==CAP_SEMANTICS and selection.get('policy')==POLICY and selection.get('decision')=='APPROVED' and selection.get('authority') in ('OWNER','OPUS') and isinstance(selection.get('source_ref'),str) and selection['source_ref'] and isinstance(selection.get('source_body_sha'),str) and re.fullmatch('[a-f0-9]{64}',selection['source_body_sha']),'missing approval provenance')
    need(grant.get('node_cap_semantics')==CAP_SEMANTICS and grant.get('status')=='ROOT_AUTHORIZED_EVAL_ONLY' and grant.get('policy')==POLICY and grant.get('policy_selection_sha')==verified_selection_sha and grant.get('plan_sha')==c.digest(plan),'root grant does not bind selected alternate')
    return True

def requested_budget(legal_count):
    n=min(MAX_CANDIDATES,legal_count)
    need(n>0,'no legal move')
    # N7 permits native count requested+1. Reserve 1 node per query BEFORE issuing.
    return n,MAX_TOTAL//n-1

def format_native_mate(s):
    if s>=MATE_BOUND:return (MATE-s+1)//2
    if s<=-MATE_BOUND:return -((MATE+s)//2)
    return None

def validate_receipt(board,allowed,q,budget):
    need(q.get('budget')==budget and q.get('allowed')==allowed and q.get('bound')=='exact' and q.get('cold_reset') is True,'restricted search receipt')
    need(q.get('nodes') in range(1,budget+2) and type(q['nodes']) is int,'restricted query overbudget/invalid')
    need(q.get('bestmove') in allowed and q['bestmove']==q.get('completed_move') and board.parse_uci(q['bestmove']) in board.legal_moves,'restricted search legal/exact score attribution')
    need(type(q.get('depth')) is int and q['depth']>0 and type(q.get('native_score')) is int,'native score/depth')
    score=q['native_score'];cp=q.get('cp');mate=q.get('mate')
    if mate is None:need(type(cp) is int and cp==score and abs(cp)<MATE_BOUND,'CP native mismatch')
    else:need(cp is None and type(mate) is int and mate!=0 and mate==format_native_mate(score),'mate native mismatch')
    if q['nodes']<budget:
        # A restricted one-candidate list is not proof of only one legal board move.
        # Native early-stop exceptions are explicitly recorded and never credited as budget use.
        valid_early=(q.get('early_stop')=='SINGLE_LEGAL' and board.legal_moves.count()==1) or (q.get('early_stop')=='PROVEN_MATE' and mate is not None)
        need(valid_early,'unexplained early node stop')
    return q

def choose(board, receipts, seed, ply):
    need(type(seed)is int and ply in (0,1),'alternative first2 only')
    legal=sorted(m.uci() for m in board.legal_moves)
    n,budget=requested_budget(len(legal));need(len(receipts)==n,'wrong candidate count')
    allowed=list(legal);seen=set()
    for q in receipts:
        validate_receipt(board,allowed,q,budget)
        u=q['bestmove'];need(u not in seen,'duplicate candidate');seen.add(u);allowed.remove(u)
    spent=sum(q['nodes'] for q in receipts);need(spent<=MAX_TOTAL,'native total over 5000')
    # CP scores rank only among CP. Mate distances are not CP. Positive mate dominates,
    # and all-negative-mate selects the longest calculated loss. No randomization in
    # a mate-only top stratum; tie-break lexically. Exact means completed UCI bound,
    # not a mathematical proof of actual position value.
    ordered=sorted(receipts,key=lambda q:(-q['native_score'],q['bestmove']))
    pos=[q for q in ordered if q['mate'] is not None and q['mate']>0]
    cps=[q for q in ordered if q['mate'] is None]
    if pos:
        mode='POSITIVE_MATE_DETERMINISTIC';eligible=[pos[0]['bestmove']]
    elif cps:
        mode='CP_WITHIN50_SEEDED';eligible=[q['bestmove'] for q in cps if q['cp']>=cps[0]['cp']-50]
    else:
        mode='NEGATIVE_MATE_DETERMINISTIC';eligible=[ordered[0]['bestmove']]
    if len(legal)==1:mode='FORCED_MOVE'
    h=hashlib.sha256(f"teacherxl-split-v1:{seed}:{ply}".encode()).digest()
    selected=eligible[int.from_bytes(h[:8],'little')%len(eligible)]
    return dict(policy=POLICY,native_total=spent,requested_per_query=budget,query_count=n,selection_mode=mode,eligible=eligible,uci=selected,queries=receipts)

class SplitEngine(Engine):
    """Reuse exact process lifecycle/ledger; MultiPV advertisement intentionally not needed."""
    def query_restricted(self,board,position,budget,allowed):
        need(allowed==sorted(set(allowed)) and allowed and set(allowed)<=set(m.uci() for m in board.legal_moves),'illegal searchmoves request')
        # Clear *all* engine state for each candidate, then restore full legal history.
        # No cross-query TT/rank-order contamination.
        self.send('ucinewgame');self.send('isready');self.until('readyok',30)
        if self.multipv:self.send('setoption name MultiPV value 1')
        self.send(position);self.send('isready');self.until('readyok',10)
        append(self.paths,dict(kind='restricted_query_root',orbit=c.orbit(board).hex(),budget=budget,allowed=allowed))
        self.send(f"go nodes {budget} searchmoves "+' '.join(allowed));lines=self.until('bestmove',120)
        matches=[NATIVE.fullmatch(x) for x in lines if x.startswith('info string ram72')]
        need(len(matches)==1 and matches[0],'single native receipt required')
        n,s,d,completed,played,h=matches[0].groups();native=dict(nodes=int(n),score=int(s),depth=int(d),completed=completed,played=played,hidden=int(h))
        infos=[]
        # Preserve *all* emitted PVs, including abort PVs, regardless of ultimately rejected root.
        for line in lines:
            x=parse_info(line)
            if x:
                record_pv(board,x,self.paths);infos.append(x)
        best=lines[-1].split()[1]
        need(native['hidden']==self.hidden and best==played==completed and best in allowed,'native move/net/restricted mismatch or abort PV not same as completed move')
        comp=[x for x in infos if x['completed'] and x['depth']==native['depth'] and x['mpv']==1 and x['bound']=='exact']
        need(comp and comp[-1]['pv'][0]==completed and comp[-1]['nodes']<=native['nodes'],'completed exact score missing')
        top=comp[-1];need(top['pv'][0] in allowed,'disallowed completed PV')
        need(all(x['pv'][0] in allowed for x in infos),'disallowed restricted PV')
        q=dict(budget=budget,allowed=allowed,bound='exact',cold_reset=True,nodes=native['nodes'],bestmove=best,completed_move=completed,depth=native['depth'],native_score=native['score'],cp=top['score'] if top['score_type']=='cp' else None,mate=top['score'] if top['score_type']=='mate' else None)
        if q['nodes']<budget:
            q['early_stop']='SINGLE_LEGAL' if board.legal_moves.count()==1 else 'PROVEN_MATE' if q['mate'] not in (None,0) else None
        return validate_receipt(board,allowed,q,budget)

def split_ply(engine,board,position,seed,ply,*,plan,grant,selection,verified_selection_sha):
    check_selected(plan,grant,selection,verified_selection_sha=verified_selection_sha)
    legal=sorted(m.uci() for m in board.legal_moves);n,budget=requested_budget(len(legal));receipts=[]
    for i in range(n):
        q=engine.query_restricted(board,position,budget,legal.copy())
        validate_receipt(board,legal,q,budget);receipts.append(q);legal.remove(q['bestmove'])
        # Budget cannot be borrowed forward; all searches use same requested limit.
        need(sum(x['nodes'] for x in receipts)+(n-i-1)*(budget+1)<=MAX_TOTAL,'native cumulative cap')
    return choose(board,receipts,seed,ply)

def validate_game(r,game,i):
    need(game.get('variation_policy')==POLICY and game['gid']==r['game_gids'][i] and game['seed']==r['random_seeds'][i] and game['budget']==MAX_TOTAL and game['engine_exit_verified'] is True,'alternate game identity')
    b,keys=c.replay_prefix(r['prefix'])
    need(game['prefix']==r['prefix'] and game.get('optional_claims')=='not_claimed','history/rule policy')
    for j,m in enumerate(game['moves']):
        need(b.outcome(claim_draw=False) is None,'move after terminal')
        if j<2:
            q=choose(b,m['queries'],game['seed'],j);need(q==m,'split receipt mismatch')
            u=q['uci']
        else:
            need(m.get('policy')=='BESTMOVE_SINGLE_NATIVE_5K' and type(m.get('nodes')) is int and 0<m['nodes']<=MAX_TOTAL+1 and m['uci']==m['bestmove'],'post-variation budget or bestmove')
            if m['nodes']<MAX_TOTAL:
                need((m.get('early_stop')=='SINGLE_LEGAL' and b.legal_moves.count()==1) or (m.get('early_stop')=='PROVEN_MATE' and type(m.get('mate')) is int and m['mate']!=0),'unexplained early stop')
            u=m['uci']
        b.push(b.parse_uci(u));keys.append(c.orbit(b).hex())
    o=b.outcome(claim_draw=False);need(o is not None and game['result']==o.result() and game['termination']==o.termination.name,'not genuine automatic-rule result')
    return set(keys),o.result()

def validate_complete(r,labels,games,*,plan,grant,selection,verified_selection_sha):
    import collections
    check_selected(plan,grant,selection,verified_selection_sha=verified_selection_sha)
    c.validate_labels(r,labels);need(len(games)==c.GAMES,'root incomplete')
    keys=set();wdl=collections.Counter()
    for i,g in enumerate(games):
        k,v=validate_game(r,g,i);keys.update(k);wdl[v]+=1
    return dict(status=c.STATUS,variation_policy=POLICY,policy_selection_sha=verified_selection_sha,source_gid=r['source_gid'],root=r['feature_orbit'],root_index=r['index'],labels_sha=c.digest(labels),game_sha=[c.digest(g) for g in games],result_white=dict(wdl),observed_orbits=sorted(keys),all_game_gids=r['game_gids'],game_count=c.GAMES)
