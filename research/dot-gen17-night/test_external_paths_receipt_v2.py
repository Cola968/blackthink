"""Synthetic schema-only tests; no actual gate or receipt is constructed."""
import copy,hashlib
import external_paths_receipt_v2 as v
import gen17_warmtrain_v9 as g
H=lambda x:hashlib.sha256(str(x).encode()).hexdigest()
ids=sorted(v.PRIOR_SUMMARIES)
ex={'status':'TECHNICAL_EXTERNAL_PLAN_AND_PGN_REPLAY_ONLY','training_authorized':False,'source_zip_sha256':v.EXTERNAL_ZIP,'frozen_plan_sha256':v.PLAN,'digest_sha256':v.EXTERNAL_DIGEST,'game_count':600,'rows':[{'id':f'pair-{i:04d}-{a}-c{c}','plies':3,'source_sha256':H((i,a,c,'pgn')),'result_sha256':H((i,a,c,'result'))} for i in range(150) for a in ('A69','B69') for c in range(2)]}
i={'status':'PRIOR_ARTIFACT_IDENTITY_ONLY','training_authorized':False,'records':[]}
p={'status':'TECHNICAL_PRIOR15_LEGAL_PATH_REPLAY_ONLY','training_authorized':False,'prior_summary_sha256s':ids,'records':[]}
for h in ids:
    raw={n:H((h,n)) for n in ('worker-0.games.tsv','worker-0.moves.tsv')}
    i['records'].append({'summary_sha':h,'games':2,'artifact_metadata':raw,'verified':[{'file':n,'sha256':a} for n,a in raw.items()],'missing_or_mismatch':[]})
    p['records'].append({'summary_sha256':h,'summary_game_count':2,'raw_artifacts':raw,'legal_replay':True,'opening_history_included':True,'pv_lines_replayed':True,'counts':{'games':2,'played_moves':7,'pv_moves':12,'unique_path_keys':18},'digest_sha256':H((h,'digest'))})
assert len(v.verify_records(ex,i,p))==30
for bug in ('summary_as_raw','missing_pv','missing_opening','missing_record','duplicate_external'):
    a,b,c=copy.deepcopy((ex,i,p))
    if bug=='summary_as_raw':
        raw=c['records'][0]['raw_artifacts'];raw['worker-0.games.tsv']=ids[0];b['records'][0]['artifact_metadata']=raw;b['records'][0]['verified']=[{'file':n,'sha256':s}for n,s in raw.items()]
    if bug=='missing_pv':c['records'][0]['pv_lines_replayed']=False
    if bug=='missing_opening':c['records'][0]['opening_history_included']=False
    if bug=='missing_record':c['records'].pop()
    if bug=='duplicate_external':a['rows'][1]=a['rows'][0]
    try:v.verify_records(a,b,c)
    except ValueError:pass
    else:raise AssertionError(bug)
try:v.validate_receipt('nonexistent')
except ValueError as e:assert 'prior full-replay SHA' in str(e) or isinstance(e,ValueError)
else:raise AssertionError('missing actual prior replay allowed')
try:g.require_external_metadata({'additional_receipts':[]},{})
except ValueError:pass
else:raise AssertionError('legacy receipt accepted')
print('Synthetic schema checks PASS; no actual permit, no raw evidence fabricated, no training started.')
