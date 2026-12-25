"""Read-only overlap of current staged original 40k quarantined sources and matched deep technical cohort, no actual gate or pack."""
import hashlib,json,pathlib,collections
P=pathlib.Path(__file__).parent.resolve()
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
M=P/'GEN17-V4-realized-256297-quarantine/MASTER.json';m=json.loads(M.read_text());assert not m['training_authorized']
D=P.parent/'gen17-night/GEN17-DEEP-TEACHER-10K-QUARANTINE/MATCHED-QUARANTINE.jsonl';assert h(D)=='330bd12322d086ba11d2d4ce7733dfcdf96478e8cdc023eb8db6a424d84803dc'
expected={};seen=set();count=0
for l in D.open():
    x=json.loads(l);k=(x['network_symmetry_sha256'],x['game_id']);assert k not in expected;expected[k]=x
counts=collections.Counter();phase=collections.Counter()
for spec in m['specifications']:
    p=M.parent/spec['cohort']['file'];assert h(p)==spec['cohort']['sha256'];q=json.loads(p.read_text());assert not q['training_authorized']
    f=p.parent/q['rows']['file'];assert h(f)==q['rows']['sha256']
    n=0
    for line in f.open():
        x=json.loads(line);n+=1;k=(x['network_symmetry_sha256'],x['game_id'])
        if k not in expected:continue
        y=expected[k];assert k not in seen;seen.add(k)
        assert all(x[a]==y[a] for a in ('fen','game_id','ply','teacher_cp_stm','actual_nodes','depth','bestmove','outcome_stm','game_result_white','split','network_symmetry_sha256'))
        counts[x['split']]+=1;phase[x['phase']]+=1
    assert n==spec['retained'];count+=n
assert count==256297
o={'status':'TECHNICAL_READ_ONLY_PRE_GATE_INTERSECTION','training_authorized':False,'staged_master_sha256':h(M),'deep_matched_sha256':h(D),'stage_rows':count,'matched_deep_rows':len(expected),'intersection':len(seen),'intersection_original_split':dict(counts),'phase':dict(phase),'at_least_2048_train_candidate_rows_pre_gate':counts['train_candidate']>=2048,'note':'This is pre-gate only, not cleared for training. Real strict gate can only further reduce counts. No upload or dataset changes. If insufficient, later plan appropriate source pack scope after owner approval, not circumvent current blocked exact archive.'}
p=P/'DEEP-STAGED-INTERSECTION-V1-20261225.json';p.write_text(json.dumps(o,indent=2));print(h(p),json.dumps(o))
