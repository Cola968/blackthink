#!/usr/bin/env python3
"""E106 source-specific TTUpperHint technical evidence classifier DRAFT.
Pure offline functions, no build/search/execution or authorization; original suite stays FAIL.
"""
import hashlib,re,pathlib
E103_NNUE='eb385b3330c26355cc4c42e0dca92545e9d7d124f6f294e33ab7e46c27136dd5'
N5_SIG='dee7723cc9e6c9907e4e3754c08cdeca6d1ad56b6e8b34ebfb7d7c7494d5f921'
MAX_SIG='db50e066d14fc03ebd1838d166198a85b982a03a63b1ccf9335c52032440c59d'
FAIL='FAIL bench 5 node count matches the frozen N5 default search (34256)'
FOOTERS={'perft':'all passed','search':'all passed','parse_root_trace':'OK','search_trace_compare':'OK','futility_check':'all passed','uci':'all passed',
         'see':'633 captures in 400 positions: 0 mismatches','nnue_kb':'OK','nnue_mirror':'OK','tt_halfmove':'ALL PASSED','n6_correctness':'PASSED 0 failure(s)'}
TESTS=frozenset([*FOOTERS,'nnue'])
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def compare_bench(raw,expected_sha,expected_nodes):
    lines=raw.decode('utf-8').splitlines()
    need(len(lines)==11,'bench exact line shape')
    need(lines[8]=='Nodes searched: '+str(expected_nodes),'bench nodes mismatch')
    need(re.fullmatch(r'Time \(ms\): \d+',lines[9]) and re.fullmatch(r'NPS: \d+',lines[10]),'unexpected bench footer')
    need(sha(('\n'.join(lines[:9])+'\n').encode())==expected_sha,'bench exact ordered vector digest mismatch')
    return True
def compare_nnue(original,candidate,candidate_build,exit_code):
    need(sha(original)==E103_NNUE,'E103 exact raw NNUE log mismatch')
    need(type(exit_code)==int and exit_code==1,'original full NNUE test must be actual exit 1 sole known failure')
    p=pathlib.PurePosixPath(candidate_build)
    need(p.is_absolute() and p.parent.parent==pathlib.PurePosixPath('/tmp') and p.name=='candidate-build'
         and '..' not in p.parts,'exact dedicated candidate build path required')
    prefix='ok   rejected EvalFile invalidates prior NNUE search scores: '
    old_path='/tmp/AG03-DOT-BASELINE-V2-20261225/base-build'
    old_lines=original.decode('utf-8').splitlines()
    new_lines=candidate.decode('utf-8').splitlines()
    for lines,path in ((old_lines,old_path),(new_lines,str(p))):
        for f in ('bad.bnn','does-not-exist.bnn'):
            line=prefix+path+'/'+f
            need(lines.count(line)==1,'exact rejected-file check absent or duplicate')
            lines[lines.index(line)]=prefix+'<EXACT_BUILD_DIR>/'+f
        need(sum(x.startswith('ok   ')for x in lines)==79,'missing/extra successful original assertions')
        need([x for x in lines if x.startswith('FAIL')]==[FAIL],'unexpected FAIL assertion')
        need(lines[-1]=='1 FAILED','full NNUE terminal marker missing/altered')
    need(old_lines==new_lines,'original NNUE log changed beyond two explicit directory fields')
    return 'KNOWN_ORIGINAL_N5_ASSERTION_FAIL_ONLY'
def validate_original_suite(original_logs,candidate_logs,candidate_exits,candidate_build):
    need(set(original_logs)==set(candidate_logs)==set(candidate_exits)==TESTS,'12 original suites required')
    outcome=compare_nnue(original_logs['nnue'],candidate_logs['nnue'],candidate_build,candidate_exits['nnue'])
    for test,end in FOOTERS.items():
        need(type(candidate_exits[test])==int and candidate_exits[test]==0,'non-NNUE suite exit failure '+test)
        lines=candidate_logs[test].decode('utf-8').splitlines()
        need(lines and lines[-1]==end,'original semantic terminal marker missing '+test)
        need(not any(x.startswith('FAIL') or re.search(r'\b[1-9]\d* FAILED\b',x)for x in lines),'unexpected failure line '+test)
        if test in ('parse_root_trace','search_trace_compare'):
            expected=3 if test=='parse_root_trace' else 15
            need(any(re.fullmatch(r'Ran '+str(expected)+r' tests in \d+(?:\.\d+)?s',x)for x in lines),'original Python test count mismatch '+test)
    return {'original_test_suite':'FAIL_11_OF_12_UNCHANGED','nnue':outcome,'other_original_suite_passes':11}
def validate_off_pairs(rows):
    need(len(rows)==48,'need 24 actual paired OFF rows')
    data={}
    for x in rows:
        k=(x['fen_id'],x['arm'])
        need(type(x['fen_id'])==int and 0<=x['fen_id']<24 and x['arm'] in ('base','candidate') and k not in data,'duplicate/unexpected row')
        need(x['mode']==0 and x['nodes_limit']==50000 and x['counts']==[0,0,0,0,0],'OFF mode/node limit/counter mismatch')
        r=x['result']
        need(isinstance(r,list) and len(r)>=6 and all(isinstance(y,str)for y in r),'result vector shape')
        need(0<int(r[0])<=50000 and int(r[1])>=1 and int(r[4])>=0 and int(r[5])>=int(r[0]),'invalid node/depth/tree fields')
        need(re.fullmatch(r'[a-h][1-8][a-h][1-8][nbrq]?',r[3]) is not None,'bestmove shape')
        need(all(re.fullmatch(r'[a-h][1-8][a-h][1-8][nbrq]?',m)for m in r[6:]),'PV shape')
        data[k]=r
    for i in range(24):need(data[(i,'base')]==data[(i,'candidate')],'OFF exact row mismatch '+str(i))
    return '24_OF_24_OFF_EXACT_FIELDS'
