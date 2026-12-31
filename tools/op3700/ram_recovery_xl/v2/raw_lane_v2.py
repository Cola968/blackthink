"""Independent transcript replay, copied unchanged from V1 lane verifier (except explicit arguments)."""
import json
import teacherxl_checkpoint_contract as c
from teacherxl_runner import need,NATIVE,parse_info
from approved_split_runner import lane_namespace
def verify_lane(a,name,requests,plan,delta):
    d=a/name; ex=c.jread(d/'EXIT.json')
    need(ex['exit']==0 and ex['group_empty'] is True and not (d/'ABORT-HOLD.json').exists(),'missing clean lane exit')
    need(all(c.sha(d/n)==ex[k] for n,k in [('uci.jsonl','uci_sha'),('observed-paths.jsonl','paths_sha'),('stderr.log','stderr_sha')]),'lane hash mismatch')
    lane_namespace(d)
    identity=c.jread(d/'SPAWN-IDENTITY.json');intent=c.jread(d/'SPAWN-INTENT.json')
    need(intent['engine_sha']==plan['engine_sha'] and intent['net_sha']==plan['net_sha'] and identity['pgid']==identity['pid'] and identity['boot_id']==intent['boot_id'],'lane identity mismatch')
    raw=[json.loads(x) for x in (d/'uci.jsonl').read_bytes().splitlines()]
    need(sum(z['direction']=='in' and z['line']==f"setoption name EvalFile value {intent['net']}" for z in raw)==1,'missing exact EvalFile option')
    need(sum(z['direction']=='out' and z['line']=='info string EvalFile loaded: hidden 768' for z in raw)==1,'missing explicit NNUE acknowledgement')
    chunks=[];active=None;position=None;reset=False
    for line in raw:
        s=line['line'];direction=line['direction']
        if direction=='in':
            if s=='ucinewgame':reset=True
            if s.startswith('position '):position=s
            if s.startswith('go nodes '):
                need(active is None and position is not None,'duplicate/native request without position')
                active=[s,position,reset,[]];reset=False
        elif active is not None:
            active[3].append(s)
            if s.startswith('bestmove '):chunks.append(active);active=None
    need(active is None and len(chunks)==len(requests),'native request count mismatch')
    expected_paths=[]
    previous_restricted=False
    for (cmd,pos,reset,lines),(board,go,want_pos,q,restricted,played) in zip(chunks,requests):
        need(cmd==go and pos==want_pos and (not (restricted or previous_restricted) or reset),'raw command/history/reset mismatch')
        previous_restricted=restricted
        matches=[NATIVE.fullmatch(x) for x in lines if x.startswith('info string ram72')]
        need(len(matches)==1 and matches[0],'native receipt count')
        n,s,d,completed,best,h=matches[0].groups()
        need((int(n),int(s),int(d),completed,best,int(h))==(q['nodes'],q['native_score'] if restricted else q['native']['score'],q['depth'],q['completed_move'],q['bestmove'],768),'raw native receipt mismatch')
        need(lines[-1].split()[1]==best,'raw bestmove mismatch')
        infos=[z for x in lines if (z:=parse_info(x)) is not None]
        comp=[z for z in infos if z['completed'] and z['depth']==int(d) and z['mpv']==1 and z['bound']=='exact']
        need(comp and comp[-1]['pv'][0]==completed and comp[-1]['nodes']<=int(n),'raw completed exact PV')
        top=comp[-1];need((q['cp'],q['mate'])==((top['score'],None) if top['score_type']=='cp' else (None,top['score'])),'raw score mismatch')
        req=dict(kind='restricted_query_root' if restricted else 'query_root',orbit=c.orbit(board).hex(),budget=q['budget'] if restricted else int(go.split()[2]))
        if restricted:req['allowed']=q['allowed']
        expected_paths.append(req)
        for info in infos:
            need(not restricted or info['pv'][0] in q['allowed'],'raw restricted PV escapes searchmoves')
            bb=board.copy(stack=True);keys=[c.orbit(bb).hex()]
            for u in info['pv']:
                need(bb.outcome(claim_draw=False) is None,'PV after terminal')
                bb.push(bb.parse_uci(u));keys.append(c.orbit(bb).hex())
            expected_paths.append(dict(kind='observed_pv',uci=info['pv'],orbits=keys))
        if played:
            bb=board.copy(stack=True);bb.push_uci(played)
            expected_paths.append(dict(kind='played',uci=played,orbit=c.orbit(bb).hex()))
    actual=[json.loads(x) for x in (a/name/'observed-paths.jsonl').read_bytes().splitlines()]
    need(actual==expected_paths,'raw/observed path ledger mismatch')
    for x in actual:
        delta.update(x.get('orbits',[]))
        if 'orbit' in x:delta.add(x['orbit'])
