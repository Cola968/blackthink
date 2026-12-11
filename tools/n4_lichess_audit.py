#!/usr/bin/env python3
"""Read-only diagnosis of completed Lichess NDJSON games (no API calls or tokens).

Clock arrays are centiseconds. No inferred engine identity, no pooled rating,
no external score or training labels. Filter to a verified deployment window.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics

# Explicit terminal statuses. Unknown/aborted/ongoing are reported, not counted.
FINISHED={'mate','resign','stalemate','timeout','outoftime','draw','cheat','noStart','variantEnd','unknownFinish'}
COLORS=('white','black')

def player_id(p):
    user=p.get('user') or {}
    return str(user.get('id') or user.get('name') or '').lower()

def audit(games,user,since=None,until=None,rated_only=True):
    groups=defaultdict(list); excluded=Counter(); seen=set(); user=user.lower()
    for g in games:
        gid=g.get('id')
        if not isinstance(gid,str) or not gid:raise ValueError('missing game id')
        if gid in seen:raise ValueError('duplicate game id: '+gid)
        seen.add(gid)
        if g.get('status') not in FINISHED:excluded['not_completed']+=1;continue
        if g.get('status') in {'cheat','noStart','variantEnd','unknownFinish'}:excluded['technical_or_unclassified']+=1;continue
        if g.get('variant')!='standard':excluded['nonstandard']+=1;continue
        if rated_only and g.get('rated') is not True:excluded['not_rated']+=1;continue
        created=g.get('createdAt')
        if type(created) is not int:raise ValueError('missing creation timestamp')
        last=g.get('lastMoveAt')
        if since is not None and created<since:excluded['before_window']+=1;continue
        if until is not None and (type(last) is not int or last>=until):excluded['after_or_crossing_window']+=1;continue
        players=g.get('players') or {}; colors=[c for c in COLORS if player_id(players.get(c,{}))==user]
        if len(colors)!=1:excluded['account_not_unique']+=1;continue
        side=colors[0];other=COLORS[1-COLORS.index(side)]; winner=g.get('winner'); status=g['status']
        if winner not in (None,*COLORS):raise ValueError('unknown winner')
        if winner is None and status in {'mate','resign'}:raise ValueError('decisive game missing winner')
        if winner is not None and status in {'draw','stalemate'}:raise ValueError('draw has winner')
        result='D' if winner is None else 'W' if winner==side else 'L'
        clock=g.get('clock') or {}; initial=clock.get('initial'); inc=clock.get('increment')
        key=(g.get('speed','unknown'),initial,inc)
        moves=g.get('moves'); vals=g.get('clocks'); own=[]
        # For a standard initial position index 0 is White's first ply. Never guess alignment.
        if isinstance(moves,str) and isinstance(vals,list) and len(moves.split())==len(vals) and all(type(x) is int and x>=0 for x in vals):
            own=[x/100 for x in vals[COLORS.index(side)::2]]
        rating=players.get(other,{}).get('rating');rating=rating if type(rating) is int else None
        row={'id':gid,'color':side,'opponent_rating':rating,'result':result,'status':status,
             'flag_loss':result=='L' and status=='outoftime',
             'timeout_loss':result=='L' and status=='timeout','clock_coverage':bool(own),
             'min_own_remaining_s':min(own) if own else None,'last_own_remaining_s':own[-1] if own else None,
             'own_moves_below_2s':sum(x<2 for x in own) if own else None,
             'own_moves_below_0_5s':sum(x<.5 for x in own) if own else None,
             'opening':(g.get('opening') or {}).get('eco')}
        groups[key].append(row)
    result=[]
    for (speed,initial,inc),rows in sorted(groups.items(),key=lambda x:str(x[0])):
        c=Counter(r['result'] for r in rows); ratings=[r['opponent_rating'] for r in rows if r['opponent_rating'] is not None]
        result.append({'speed':speed,'initial_s':initial,'increment_s':inc,'games':len(rows),'W':c['W'],'D':c['D'],'L':c['L'],
           'flag_losses':sum(r['flag_loss'] for r in rows),'timeout_losses':sum(r['timeout_loss'] for r in rows),
           'normal_losses':sum(r['result']=='L' and r['status'] in {'mate','resign'} for r in rows),
           'nonflag_losses':sum(r['result']=='L' and not r['flag_loss'] for r in rows),
           'opponent_rating_mean':statistics.mean(ratings) if ratings else None,'clock_games':sum(r['clock_coverage'] for r in rows),
           'terminations':dict(Counter(r['status'] for r in rows)),'rows':rows})
    return {'user':user,'since_ms':since,'until_ms':until,'rated_only':rated_only,'excluded':dict(excluded),'groups':result,
            'limitations':'No deployment attestation: match time window to verified process/net logs. Clock after move is not think time. No inference of depth, NPS or evaluation from clocks alone. Only outoftime is counted as a flag; timeout is reported separately. Neither status identifies engine vs network cause.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('ndjson',type=Path);p.add_argument('--user',default='Blackthink');p.add_argument('--since-ms',type=int);p.add_argument('--until-ms',type=int);p.add_argument('--include-casual',action='store_true');a=p.parse_args()
    if a.since_ms is not None and a.until_ms is not None and a.since_ms>=a.until_ms:p.error('invalid window')
    raw=a.ndjson.read_bytes();games=[json.loads(line) for line in raw.splitlines() if line.strip()];out=audit(games,a.user,a.since_ms,a.until_ms,not a.include_casual);out['source_sha256']=hashlib.sha256(raw).hexdigest();print(json.dumps(out,indent=2))
if __name__=='__main__':main()
