import chess, chess.pgn, json, io, pathlib, hashlib, math, collections, statistics
root=pathlib.Path(__file__).parent
allrows={}; report={}
for file in sorted((root/'raw').glob('*.jsonl')):
    raw=file.read_bytes(); rows=[json.loads(line) for line in raw.splitlines()]; rows.sort(key=lambda r:r['idx'])
    assert [r['idx'] for r in rows]==list(range(786))
    assert len({r['fp'] for r in rows})==1
    openings=[]; penta=collections.Counter(); wdl=collections.Counter(); terms=collections.Counter(); games=0; positions=0; game_paths=set()
    for r in rows:
        assert r['nodes']==5000 and len(r['pgn'])==len(r['game_points'])==2 and not r['forfeits']
        assert r['penta']==round(2*sum(r['game_points']))
        penta[r['penta']]+=1
        pair=[]
        for i,(pgn,score) in enumerate(zip(r['pgn'],r['game_points'])):
            game=chess.pgn.read_game(io.StringIO(pgn)); assert game and not game.errors
            assert game.headers['Round']==f"{r['idx']+1}.{i+1}" and game.headers['NodeLimit']=="5000"
            assert game.headers['White']==('candidate' if i==0 else 'baseline')
            assert game.headers['Black']==('baseline' if i==0 else 'candidate')
            result=game.headers['Result']; white={'1-0':1,'0-1':0,'1/2-1/2':.5}[result]
            assert score==(white if i==0 else 1-white)
            moves=list(game.mainline_moves()); board=game.board(); first=[]
            for n,m in enumerate(moves):
                assert m in board.legal_moves; board.push(m); positions+=1
                if n<8:first.append(m.uci())
                if n==7: firstkey=board.epd()
            assert len(first)==8
            pair.append((tuple(first),firstkey))
            term=game.headers['Termination']; terms[term]+=1
            if term=='checkmate': assert board.is_checkmate() and result==('0-1' if board.turn else '1-0')
            wdl[score]+=1; games+=1
            game_paths.add(tuple(m.uci() for m in moves))
        assert pair[0]==pair[1]; openings.append(pair[0])
    allrows[file.stem]=(openings,[r['penta']/4 for r in rows])
    vals=allrows[file.stem][1]; p=statistics.mean(vals); se=statistics.stdev(vals)/math.sqrt(len(vals)); E=lambda s:400*math.log10(s/(1-s))
    report[file.stem]={'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'state_bytes':len(raw),'fingerprint':rows[0]['fp'],'pairs':len(rows),'games':games,'legal_plies':positions,'penta':[penta[i] for i in range(5)],'wdl':[wdl[1.0],wdl[.5],wdl[0.0]],'unique_paths':len(game_paths),'termination':dict(terms),'unique_8ply_moves':len({o[0] for o in openings}),'unique_8ply_epd':len({o[1] for o in openings}),'elo':E(p),'ci':[E(p-1.96*se),E(p+1.96*se)]}
    print(file.stem, report[file.stem], flush=True)
for name,(opening,vals) in allrows.items():
    by=collections.defaultdict(list)
    for o,v in zip(opening,vals): by[o[1]].append(v)
    means=[statistics.mean(v) for v in by.values()]
    p=statistics.mean(means); se=statistics.stdev(means)/math.sqrt(len(means)); E=lambda s:400*math.log10(s/(1-s))
    r=report[name];r['unique_opening_sensitivity']={'opening_groups':len(by),'group_sizes':dict(collections.Counter(map(len,by.values()))),'discordant_repeats':sum(len(set(v))>1 for v in by.values()),'unique_opening_mean_elo':E(p),'ci':[E(p-1.96*se),E(p+1.96*se)]}
    print(name, r['unique_opening_sensitivity'],flush=True)
same={}
for seed in (1,2):
    arms=[f'{arm}-s{seed}' for arm in ['b500ra','gen13aff','gen13off']]
    for arm in arms:
        same[arm]=sum(a==b for a,b in zip(allrows[arm][0],allrows[arms[0]][0]))
a=set(o[1] for o in allrows['gen13off-s1'][0]);b=set(o[1] for o in allrows['gen13off-s2'][0])
out={'source':'33095d29','states':report,'same_seed_8ply_index_match':same,'cross_seed_epd_overlap':len(a&b),'total_games':sum(r['games'] for r in report.values()),'total_legal_plies':sum(r['legal_plies'] for r in report.values()),'note':'actual state and PGNs only, no exit evidence, nodes headers not runtime node telemetry; first 8 plies not full-panel provenance'}
(root/'STATE-REPLAY.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='states'}),flush=True)
