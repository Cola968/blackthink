#!/usr/bin/env python3
"""Compose a digest-only exclusion receipt from independently audited exact external and prior path artifacts.

All 15 prior fixed hashes identify SUMMARY.json, not the underlying raw files.
No receipt is emitted without an independently observed fully replayed prior report pin.
"""
import argparse,hashlib,json,pathlib,re,shutil
import numpy as np
SCHEMA='GEN17_MATCH_PATH_EXCLUSION_V2'
PLAN='c6be0824a87ce330dfbd2340c09236c80fa01c8d10c749b7db9a9a062f9ead0d'
EXTERNAL_REPORT='f5637c8643044c9a3f012cffea8edcda1fdbbae22205f7ee98f55d39dbc95bf2'
EXTERNAL_DIGEST='45920787f409b0afbd3f569cd6644ebc0e9dda1de01d9a69f25b31f60d500044'
EXTERNAL_ZIP='5b7b05e07cde31d24d1e78289543aaa14028a13b663d9f9344877c8f4cd0cc66'
PRIOR_ARTIFACT_IDENTITY='4f9fdbd7e29d84d5e947b27e3373c99af05f6d258f4f0b2849db793c5b0ed88f'
# Must be set only to the independently observed successful replay report SHA.
PRIOR_LEGAL_REPORT='8aaac6f3977a86e8d1f4da93eef1ee3b0f4a1da5270700498bc47f727a2830e1'
PRIOR_SUMMARIES=set("""
589360efb3fbd0d4073d6a3bc1c67b1b52966ef1d9b68a242b7837963e18e892
69c18bbcb81a3a6089b53f645099b839f5efe3324b204e91ec6f8c924c524727
af4d990c140c54ee7895158b96233cc9c735714987ef781a6232114738203bc7
dc650faa3722aa135f8d18f4e3ec8e5582f06e401abdafe43cfda9f57f9f4580
6bfe627df21f13d7317f6dd9828bec6c60057aa3602fcfde344ad0892c37b66a
9c2feae6dd648a2f2496e267e86e53e5ef28beb65a026991d7fdea6539eba4f1
d2cd7b1cc984b8349173781990a2e89896933c0182f9ae6a4b1c2107e6854c02
fd01ac66409726b545c964af08d4dc33e97083d69839d6afae53778f054ef341
c104587875e8a0fdd9dfa701105b7a1c30e895fba3000138e04391e58110f026
231442a6ccfc9e7854e443cb12180a70e8116e7ece92b5ec6ad4dbb9b5adca10
117a0c849711a648aeed7057a2a0f383029e5ef1d22ba55a8e07ac23cba71edf
3a780aef7084395292788f3107ea6af0e358aa9a8ea2ae22b75f90077e5e32f9
7103b5415039e22035022070c865ab4f4ad1be9c785fddce094d173a53f4fcec
cf9e6b5a089ca6a5406f0a55deb33d7596d272880f8be2bc755a61999a51df2b
00605f9b073577a15a07b385a33903e23d2edc890f2a1bcd1ffd2605a1f57c93
""".split())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(pathlib.Path(p).read_text())
def hex64(s):return isinstance(s,str) and re.fullmatch('[a-f0-9]{64}',s) is not None
def digest_file(p,pin,count=None):
    need(sha(p)==pin and pathlib.Path(p).stat().st_size%8==0,'digest file SHA/size mismatch')
    a=np.fromfile(p,'<u8')
    need(len(a)>0 and (count is None or len(a)==count) and (a[1:]>a[:-1]).all(),'nonunique/unsorted/empty digest file')
    return a
def verify_records(ex,identity,prior):
    need(ex['status']=='TECHNICAL_EXTERNAL_PLAN_AND_PGN_REPLAY_ONLY' and ex['training_authorized'] is False and ex['source_zip_sha256']==EXTERNAL_ZIP and ex['frozen_plan_sha256']==PLAN and ex['digest_sha256']==EXTERNAL_DIGEST and ex['game_count']==600,'external path proof mismatch')
    expected={f'pair-{i:04d}-{a}-c{c}' for i in range(150) for a in ('A69','B69') for c in range(2)}
    need(len(ex['rows'])==600 and {x['id'] for x in ex['rows']}==expected and all(x['plies']>0 and hex64(x['source_sha256']) and hex64(x['result_sha256']) for x in ex['rows']),'external actual game coverage incomplete')
    need(identity['status']=='PRIOR_ARTIFACT_IDENTITY_ONLY' and identity['training_authorized'] is False,'prior identity proof')
    need(prior['status']=='TECHNICAL_PRIOR15_LEGAL_PATH_REPLAY_ONLY' and prior['training_authorized'] is False and set(prior['prior_summary_sha256s'])==PRIOR_SUMMARIES and len(prior['prior_summary_sha256s'])==15,'prior summary identities')
    ids={x['summary_sha']:x for x in identity['records']}; rs={x['summary_sha256']:x for x in prior['records']}
    need(len(identity['records'])==len(prior['records'])==len(ids)==len(rs)==15 and set(ids)==set(rs)==PRIOR_SUMMARIES,'prior proof record identities')
    raw=[]
    for h in sorted(PRIOR_SUMMARIES):
        i,r=ids[h],rs[h];m=i['artifact_metadata'];v={x['file']:x['sha256'] for x in i['verified']}
        need(m and m==v==r['raw_artifacts'] and not i['missing_or_mismatch'] and all(hex64(x) and x not in PRIOR_SUMMARIES for x in m.values()),'prior summary/raw artifact mismatch')
        need(set(m)=={n for n in m if n.endswith('.moves.tsv') or n.endswith('.games.tsv')} and len(m)%2==0 and {n.removesuffix('.moves.tsv') for n in m if n.endswith('.moves.tsv')}=={n.removesuffix('.games.tsv') for n in m if n.endswith('.games.tsv')},'raw worker coverage')
        need(r['legal_replay'] is True and r['opening_history_included'] is True and r['pv_lines_replayed'] is True and r['counts']['games']==r['summary_game_count']==i['games']>0 and r['counts']['played_moves']>0 and r['counts']['pv_moves']>0 and r['counts']['unique_path_keys']>0 and hex64(r['digest_sha256']),'prior replay completeness')
        raw.extend(m.values())
    need(len(raw)==len(set(raw)),'duplicate prior raw artifact across groups')
    return sorted(raw)
def make_receipt(ex_report,ex_digest,prior_identity,prior_report,prior_digest,out):
    need(hex64(PRIOR_LEGAL_REPORT),'prior full-replay SHA not independently pinned yet')
    need(sha(ex_report)==EXTERNAL_REPORT and sha(prior_identity)==PRIOR_ARTIFACT_IDENTITY and sha(prior_report)==PRIOR_LEGAL_REPORT,'proof SHA mismatch')
    ex,identity,prior=map(load,(ex_report,prior_identity,prior_report));raw=verify_records(ex,identity,prior)
    a=digest_file(ex_digest,EXTERNAL_DIGEST,60987);b=digest_file(prior_digest,prior['sha256'],prior['count'])
    union=np.union1d(a,b);need(not out.exists(),'fresh out required');out.mkdir(parents=True)
    evidence={}
    for role,src in [('external_report',ex_report),('external_digest',ex_digest),('prior_identity',prior_identity),('prior_report',prior_report),('prior_digest',prior_digest)]:
        dst=out/(role+pathlib.Path(src).suffix);shutil.copyfile(src,dst);need(sha(dst)==sha(src),'evidence copy mismatch');evidence[role]={'file':dst.name,'sha256':sha(dst)}
    d=out/'external-and-prior.u64';union.astype('<u8').tofile(d)
    rec={'schema':SCHEMA,'status':'AVAILABLE_MATCH_PATH_RECEIPT_ONLY','external_calibration_frozen_and_completed_paths_covered':True,'external_games':600,'all_accessible_prior_match_paths_covered':True,'prior_summary_sha256s':sorted(PRIOR_SUMMARIES),'prior_raw_artifact_sha256s':raw,'file':d.name,'sha256':sha(d),'count':len(union),'external_plan_sha256':PLAN,'evidence':evidence,'research_only':True,'local_holdouts_missing':8,'training_authorized':False}
    r=out/'EXTERNAL-EXCLUSION-RECEIPT.json';r.write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n');print(sha(r),len(union))
def validate_receipt(rp):
    need(hex64(PRIOR_LEGAL_REPORT),'prior full-replay SHA not independently pinned yet')
    rp=pathlib.Path(rp);r=load(rp);need(r['schema']==SCHEMA and r['status']=='AVAILABLE_MATCH_PATH_RECEIPT_ONLY' and r['research_only'] and r['training_authorized'] is False and r['external_calibration_frozen_and_completed_paths_covered'] is True and r['external_games']==600 and r['all_accessible_prior_match_paths_covered'] is True and r['external_plan_sha256']==PLAN,'legacy or incomplete prior paths')
    need(len(r['prior_summary_sha256s'])==15 and set(r['prior_summary_sha256s'])==PRIOR_SUMMARIES,'summary identities')
    need(set(r['evidence'])=={'external_report','external_digest','prior_identity','prior_report','prior_digest'},'missing evidence')
    def file(e):
        p=(rp.parent/e['file']).resolve();need(p.is_relative_to(rp.parent.resolve()) and sha(p)==e['sha256'],'evidence path or SHA mismatch');return p
    f={k:file(v) for k,v in r['evidence'].items()}
    need(sha(f['external_report'])==EXTERNAL_REPORT and sha(f['prior_identity'])==PRIOR_ARTIFACT_IDENTITY and sha(f['prior_report'])==PRIOR_LEGAL_REPORT,'evidence report pin mismatch')
    ex,i,p=map(load,(f['external_report'],f['prior_identity'],f['prior_report']));raw=verify_records(ex,i,p);need(r['prior_raw_artifact_sha256s']==raw,'raw identities incomplete')
    a=digest_file(f['external_digest'],EXTERNAL_DIGEST,60987);b=digest_file(f['prior_digest'],p['sha256'],p['count'])
    d=digest_file(file({'file':r['file'],'sha256':r['sha256']}),r['sha256'],r['count']);need(np.array_equal(d,np.union1d(a,b)),'actual union differs')
    return {'schema':SCHEMA,'receipt_sha256':sha(rp),'external_report_sha256':EXTERNAL_REPORT,'prior_identity_sha256':PRIOR_ARTIFACT_IDENTITY,'prior_legal_report_sha256':PRIOR_LEGAL_REPORT,'digest_sha256':r['sha256']}
def main():
    a=argparse.ArgumentParser()
    for k in ('external-report','external-digest','prior-identity','prior-report','prior-digest','out'):a.add_argument('--'+k,type=pathlib.Path,required=True)
    z=a.parse_args();make_receipt(z.external_report,z.external_digest,z.prior_identity,z.prior_report,z.prior_digest,z.out)
if __name__=='__main__':main()
