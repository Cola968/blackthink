"""Read-only, version-aware Blackthink Lichess PGN cohort report. Python 3, stdlib."""
import argparse, datetime as dt, json, re, statistics
from pathlib import Path
from collections import defaultdict
ANCHOR='JEIM32bF'
BINARY='b6358abbd2387fe832c382483fe7c78ee7a002353ae08bb6d93e2c31a9d37422'
NETWORK='ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e'
TAG=re.compile(r'^\s*\[([A-Za-z0-9_]+)\s+"((?:[^"\\]|\\.)*)"\]\s*$')
GAME_ID=re.compile(r'^https?://(?:www\.)?lichess\.org/([A-Za-z0-9]{8})(?:[/?#].*|[A-Za-z0-9]{4})?$')
def parse_pgn(text):
    tags={}
    for line in text.splitlines():
        m=TAG.match(line)
        if m:
            k,v=m.groups()
            if k in tags:
                yield tags;tags={}
            tags[k]=v
        elif line.strip() and tags:
            yield tags;tags={}
    if tags:yield tags
def number(x):
    try:return int(x)
    except (ValueError,TypeError):return None
def records(text):
    games={}
    for t in parse_pgn(text):
        m=GAME_ID.fullmatch(t.get('Site',''))
        if not m:continue
        gid=m.group(1)
        try:ts=dt.datetime.strptime(t['UTCDate']+' '+t['UTCTime'],'%Y.%m.%d %H:%M:%S').replace(tzinfo=dt.timezone.utc)
        except (ValueError,KeyError):continue
        colors=[c for c in ('White','Black') if t.get(c,'').lower()=='blackthink']
        if len(colors)!=1:continue
        c=colors[0];o='Black' if c=='White' else 'White'
        e=t.get('Event','').lower()
        res=t.get('Result','*')
        outcome=(None if res not in ('1-0','0-1','1/2-1/2') else .5 if res=='1/2-1/2' else float(res==('1-0' if c=='White' else '0-1')))
        speed=next((k for k in ('ultrabullet','bullet','blitz','rapid','classical','correspondence') if re.search(r'\b'+k+r'\b',e)),'unknown')
        record={'id':gid,'utc':ts.isoformat(),'color':c,'opponent':t.get(o),'opponent_rating':number(t.get(o+'Elo')),'rating_at_start':number(t.get(c+'Elo')),'rating_diff':number(t.get(c+'RatingDiff')),'score':outcome,'result':res,'rated':bool(re.search(r'\brated\b',e)),'standard':t.get('Variant','').lower()=='standard','speed':speed,'time_control':t.get('TimeControl'),'termination':t.get('Termination','')}
        if gid in games and games[gid]!=record:raise ValueError('Conflicting duplicate '+gid)
        games[gid]=record
    return games
def identity_status(gid,identities):
    if gid not in identities:return 'unknown'
    entry=identities[gid]
    if not isinstance(entry,dict):raise ValueError('Invalid identity entry '+gid)
    if entry.get('binary_sha256')==BINARY and entry.get('net_sha256')==NETWORK:return 'verified'
    if entry.get('binary_sha256') and entry.get('net_sha256'):return 'different'
    return 'unknown'
def summarize(rows,profile):
    n=len(rows);vals=[r['score'] for r in rows];rating=[r['opponent_rating'] for r in rows if r['opponent_rating'] is not None]
    result={'games':n,'wins':vals.count(1.0),'draws':vals.count(.5),'losses':vals.count(0.0),'score_pct':round(100*sum(vals)/n,2) if n else None,'mean_opponent_rating':round(statistics.mean(rating),1) if rating else None,'rated_opponents':len(rating),'time_losses':sum(r['score']==0 and 'time' in r['termination'].lower() for r in rows),'unique_opponents':len(set(r['opponent'] for r in rows if r['opponent']))}
    groups=defaultdict(list)
    for r in rows:groups[r['speed']].append(r)
    result['by_speed']={}
    for k,g in sorted(groups.items()):
        s=[r['score'] for r in g];ratings=[r['opponent_rating'] for r in g if r['opponent_rating'] is not None];p=profile.get('perfs',{}).get(k,{}) if profile else {}
        result['by_speed'][k]={'games':len(g),'WDL':[s.count(1.0),s.count(.5),s.count(0.0)],'score_pct':round(100*sum(s)/len(s),2),'mean_opponent_rating':round(statistics.mean(ratings),1) if ratings else None,'time_losses':sum(r['score']==0 and 'time' in r['termination'].lower() for r in g),'rating_start_in_cohort':g[0]['rating_at_start'],'rating_at_last_game_start':g[-1]['rating_at_start'],'public_profile_rating':p.get('rating'),'public_profile_provisional':p.get('prov'),'public_profile_rd':p.get('rd')}
    return result
def analyze(games,identities,profile=None,n=100):
    if ANCHOR not in games:raise ValueError('Anchor game missing: obtain PGN including JEIM32bF, never guess start time')
    anchor=games[ANCHOR]['utc']; rows=[];verified=[];excluded={'older_or_same_second':0,'unrated_or_variant':0,'unfinished_or_aborted':0,'different_engine':0}
    for r in sorted(games.values(),key=lambda z:(z['utc'],z['id'])):
        st=identity_status(r['id'],identities)
        if r['utc']<anchor or (r['utc']==anchor and r['id']!=ANCHOR and st!='verified'):
            excluded['older_or_same_second']+=1;continue
        if not r['rated'] or not r['standard']:
            excluded['unrated_or_variant']+=1;continue
        if r['score'] is None or 'abort' in r['termination'].lower() or 'unterminated' in r['termination'].lower():
            excluded['unfinished_or_aborted']+=1;continue
        if st=='different':excluded['different_engine']+=1;continue
        r=dict(r,identity=st);rows.append(r)
        if st=='verified':verified.append(r)
    return {'anchor_game':ANCHOR,'anchor_utc':anchor,'target':n,'since_switch_total':len(rows),'verified_total':len(verified),'since_switch_first_n':summarize(rows[:n],profile),'verified_first_n':summarize(verified[:n],profile),'target_reached_since_switch':len(rows)>=n,'target_reached_verified':len(verified)>=n,'excluded':excluded,'first_n_game_ids':[r['id'] for r in rows[:n]],'verified_first_n_game_ids':[r['id'] for r in verified[:n]],'notes':['Since-switch cohort is chronological, not proof of per-game engine identity. Verified only with matching binary and network hashes.','Public profile snapshot is current when fetched, may include later or other versions. PGN ratings refer to starts; simultaneous games make them unsuitable as exact current ratings.','Lichess rating is not CCRL rating. No network labels, engine changes, or token required.']}
def main():
    p=argparse.ArgumentParser();p.add_argument('pgn',type=Path);p.add_argument('--identity-json',type=Path);p.add_argument('--profile-json',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    ident=json.loads(a.identity_json.read_text()) if a.identity_json else {}
    profile=json.loads(a.profile_json.read_text()) if a.profile_json else None
    if profile and str(profile.get('id','')).lower()!='blackthink':raise ValueError('Wrong profile')
    result=analyze(records(a.pgn.read_text(encoding='utf-8-sig')),ident,profile)
    output=json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if a.out:
        tmp=a.out.with_suffix('.tmp');tmp.write_text(output,encoding='utf-8');tmp.replace(a.out)
    print(output,end='')
if __name__=='__main__':main()
