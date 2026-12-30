"""Exact historical N3/v04 PGNs, opening paths, endgame FENs; filter-only."""
import argparse, base64, collections, hashlib, io, json, sqlite3, struct, sys
from pathlib import Path
import numpy as np
import chess, chess.pgn
from verify_night_selfplay import orbit, sha

ITEMS=json.loads("[{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/corrected/games-01.pgn\",\"git_sha\":\"8f780cc800c9287e54035004a9dd12d2174674ec\",\"size\":42026},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/corrected/games-02.pgn\",\"git_sha\":\"f69f912788f59cb4556a6de9f4fad0c195b510f1\",\"size\":43536},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/corrected/games-03.pgn\",\"git_sha\":\"d24efe824efb521df5fdf5ff878a2881baf92ea8\",\"size\":42059},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-100000.pgn\",\"git_sha\":\"b0c3d96b03beefbbf1d6c24efee9ef2ad403b55e\",\"size\":873},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-20000.pgn\",\"git_sha\":\"c5c0438e14ab4a89d20ddc79cbde42a9cd4b0c0e\",\"size\":865},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition-4000.pgn\",\"git_sha\":\"d7f0b4231c6a0ff882dda7377182b8723589962b\",\"size\":884},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-100000.pgn\",\"git_sha\":\"3efa53eea5addbf222aa8a31de00987758dfa5b1\",\"size\":317},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-20000.pgn\",\"git_sha\":\"0d7c847e08062e0b1db915695538d6875e5c9d75\",\"size\":856},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline-4000.pgn\",\"git_sha\":\"f0f1249b46ee5ed9c5ed903896224f6c822bb1ad\",\"size\":635},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout.pgn\",\"git_sha\":\"4cc1ce8f5b6a4aba63ac8fd0d70b4851db643ded\",\"size\":13414},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-offline-corrected.pgn\",\"git_sha\":\"0f1f54771a7066fe3289310a755bd0b386833b9e\",\"size\":398},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-offline-solution.pgn\",\"git_sha\":\"0f1f54771a7066fe3289310a755bd0b386833b9e\",\"size\":398},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-regression.pgn\",\"git_sha\":\"06d821c9545be24b0acd5237a24e6dfd5bfd44d5\",\"size\":1672},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/games-01.pgn\",\"git_sha\":\"f2f05c57ab2912288e3e26551e15b6ca0077a984\",\"size\":36288},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/games-02.pgn\",\"git_sha\":\"d0e9df43b61d4e848f85ff2e6cb775aed776c5f1\",\"size\":41356},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/games-03.pgn\",\"git_sha\":\"3c750790be3146ee627cd1ebbcecfb1153abe0cb\",\"size\":40957},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/longer/games-01.pgn\",\"git_sha\":\"c756bc7f000c53ff39757eab48287770f9f6a213\",\"size\":37942},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/longer/games-02.pgn\",\"git_sha\":\"9595866d37ddc49d16a27d98cedea5803766bdd3\",\"size\":39568},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/longer/games-03.pgn\",\"git_sha\":\"3f70b2990457794bfdcb47cf01551fd432bda6a0\",\"size\":40706},{\"ref\":\"b7978fc4381f367347351bd287ad3f7ff91ffe19\",\"path\":\"docs/test-logs/calibration/pilot-20261207/games.pgn\",\"git_sha\":\"926cec0710d2be4bfe48a09c4ba615bbf75a710e\",\"size\":23080},{\"ref\":\"b7978fc4381f367347351bd287ad3f7ff91ffe19\",\"path\":\"docs/test-logs/calibration/v04-seeq-20261207/games.pgn\",\"git_sha\":\"ef379c2fc181ae905a921a6dcdb6caafa855042f\",\"size\":100414},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/openings.txt\",\"git_sha\":\"057b91e5945617670bebe6748c7c4a0871da3dc3\",\"size\":16000},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout-fens.json\",\"git_sha\":\"b7de553e9c80539f2f7835d75e283cbf7840c87d\",\"size\":460},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-holdout.json\",\"git_sha\":\"20a02aa19bfa9733697b32b9de0d9dde5f9638dc\",\"size\":4070},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-tablebase.json\",\"git_sha\":\"5c1bc77d6dfc188241ee7b523e17a5f09c0ad730\",\"size\":3674},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-actual-repetition.json\",\"git_sha\":\"da4c6b5fc5d5bd22ca1079489ee3f6596c88ac52\",\"size\":496},{\"ref\":\"10884c1785c55b010c1733b178bbef627bfa5892\",\"path\":\"artifacts/n3-direct-calibration-20261209/endgame/n3-endgame-baseline.json\",\"git_sha\":\"0dcaa5cd0f5458c5275dc4b180c3555a08370fbe\",\"size\":501},{\"ref\":\"b7978fc4381f367347351bd287ad3f7ff91ffe19\",\"path\":\"docs/test-logs/calibration/pilot-20261207/openings.txt\",\"git_sha\":\"9e553285f59b3abab34aef73637f67d70b2750fd\",\"size\":16000},{\"ref\":\"b7978fc4381f367347351bd287ad3f7ff91ffe19\",\"path\":\"docs/test-logs/calibration/v04-seeq-20261207/openings.txt\",\"git_sha\":\"ad36ad06cc1653db1953ad5cdee0494c2ab5764d\",\"size\":15920}]")
def canonical(b):
    pos=[(sq,int(t)-1+(0 if c else 6)) for c in (True,False) for t in range(1,7) for sq in chess.scan_forward(b.pieces_mask(t,c))]
    ks=[]
    for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
        occ=0;n=bytearray(16)
        for i,(sq,v) in enumerate(sorted((s^flip,(t+6)%12 if swap else t) for s,t in pos)):
            occ|=1<<sq;n[i//2]|=v<<(4*(i%2))
        ks.append(struct.pack('<Q16sB',occ,n,int((not b.turn)^swap)))
    return min(ks)
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def in_union(path,ks):
    arr=np.memmap(path,mode='r',dtype='<u8');d=np.fromiter((digest(k) for k in ks),dtype='<u8',count=len(ks))
    i=np.searchsorted(arr,d);return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==d)
def main():
    a=argparse.ArgumentParser();a.add_argument('source',type=Path);a.add_argument('--stdin-size',type=int);a.add_argument('--prior',type=Path,required=True);a.add_argument('--current',type=Path,required=True);a.add_argument('--db',type=Path);a.add_argument('--out',type=Path);a.add_argument('--new-out',type=Path);a=a.parse_args()
    payload=json.loads(sys.stdin.buffer.read(a.stdin_size)) if a.stdin_size else None
    if payload: assert len(payload)==len(ITEMS) and [{k:v for k,v in x.items() if k!='b64'} for x in payload]==ITEMS
    names=[x['path'] for x in ITEMS];spec={x['path']:x for x in ITEMS}
    totalkeys=set(); reports={}; parity=0; positions=0
    for name in sorted(names):
        item=spec[name]
        raw=base64.b64decode(next(x['b64'] for x in payload if x['path']==name),validate=True) if payload else (a.source/name).read_bytes()
        assert len(raw)==item['size'] and hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==item['git_sha']
        keys=set();recorded=collections.Counter();term=collections.Counter();games=0;plies=0;issues=collections.Counter();opening_rows=fen_rows=0
        if name.endswith('.txt'):
            for line in raw.decode('utf-8-sig').splitlines():
                if not line.strip():continue
                b=chess.Board();keys.add(canonical(b));opening_rows+=1
                for token in line.split():
                    m=b.parse_uci(token);assert m in b.legal_moves and not b.is_game_over(claim_draw=False)
                    b.push(m);k=canonical(b);keys.add(k);plies+=1;positions+=1
                    if positions%1024==0:assert k==orbit(b);parity+=1
        elif name.endswith('.json'):
            for row in json.loads(raw):
                fen=row if isinstance(row,str) else row.get('fen',row.get('final_fen'))
                assert isinstance(fen,str);b=chess.Board(fen);assert b.is_valid();k=canonical(b);assert k==orbit(b);parity+=1;fen_rows+=1;keys.add(k)
        else:
            f=io.StringIO(raw.decode('utf-8-sig'))
            while (g:=chess.pgn.read_game(f)) is not None:
                games+=1;b=g.board()
                if g.errors:issues['parser_errors']+=1
                if not b.is_valid():issues['invalid_initial']+=1;continue
                k=canonical(b);assert k==orbit(b);parity+=1;keys.add(k)
                for m in g.mainline_moves():
                    if not m in b.legal_moves:issues['illegal_move']+=1;break
                    if b.is_game_over(claim_draw=False):issues['move_after_auto_terminal']+=1
                    b.push(m);k=canonical(b);keys.add(k);plies+=1;positions+=1
                    if positions%1024==0:assert k==orbit(b);parity+=1
                recorded[g.headers.get('Result','?')]+=1;term[g.headers.get('Termination','unrecorded')]+=1
        totalkeys.update(keys); ks=sorted(keys)
        report=dict(name=name,sha256=hashlib.sha256(raw).hexdigest(),games=games,opening_rows=opening_rows,fen_rows=fen_rows,plies=plies,distinct_orbits=len(keys),results=recorded,terminations=term,issues=issues,prior_ABC_members=int(in_union(a.prior,ks).sum()),current_members=int(in_union(a.current,ks).sum()))
        reports[name]=report;print(json.dumps(report,sort_keys=True),flush=True)
    ks=sorted(totalkeys); prior=in_union(a.prior,ks);current=in_union(a.current,ks);assert not np.any(prior&~current)
    new=[k for k,exists in zip(ks,current) if not exists]
    oldrows=0;newrows=0
    if a.db:
        with sqlite3.connect(f'file:{a.db}?mode=ro',uri=True) as db:
            total=db.execute('SELECT count(*) FROM seen').fetchone()[0]
            for k,existing in zip(ks,current):
                if db.execute('SELECT 1 FROM seen WHERE k=?',(k,)).fetchone():
                    oldrows+=1;newrows+=int(not existing)
    def hexlines(keys):return ''.join(k.hex()+'\n' for k in keys).encode()
    full=hexlines(ks);fresh=hexlines(new)
    for path,b in ((a.out,full),(a.new_out,fresh)):
        if path:
            with path.open('xb') as f:f.write(b)
    print(json.dumps(dict(status='EVAL_ONLY_PARTIAL_N3_CALIBRATION_SCOPE',scope='N3_DIRECT_CALIBRATION_AND_V04_PILOT',files=len(names),total_games=sum(r['games'] for r in reports.values()),opening_rows=sum(r['opening_rows'] for r in reports.values()),fen_rows=sum(r['fen_rows'] for r in reports.values()),legal_plies=sum(r['plies'] for r in reports.values()),encoder_parity=parity,distinct_orbits=len(ks),prior_ABC_members=int(prior.sum()),prior_ABC_missing=len(ks)-int(prior.sum()),current_members=int(current.sum()),new_missing=len(new),full_sha256=hashlib.sha256(full).hexdigest(),new_sha256=hashlib.sha256(fresh).hexdigest(),db_rows=total if a.db else None,db_matches=oldrows,db_new_matches=newrows,issues={n:r['issues'] for n,r in reports.items() if r['issues']}),indent=2,sort_keys=True),flush=True)
if __name__=='__main__':main()
