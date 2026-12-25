#!/usr/bin/env python3
"""Read-only stage-aligned 40k/160k matched preflight. Never emits BTDATA, uploads or authorizes training."""
import argparse,collections,hashlib,json,pathlib,struct
import numpy as np,chess
import gen17_warmtrain_v9 as g
import external_paths_receipt_v2 as ep
SOURCE_WRAPPER='ca313058199d5706a2d0bd582bac9ca22b97376bf73f9ebab885a067eec1195d'
DEEP_REPORT='6c93282d48a5d359aba65841ad35cf5032a008c2267800a7d2b561992068612c'
DEEP_AUDIT='3c30d23a492f670fa958ef396ecffc45318e802a8792cee408c585f0df2b3ad1'
MATCHED='0bc384c59b67b053f8f55bf19dd58df0e3300cf709383ff17c404347a4333407'
STAGED_MASTER='c1c2e564fb4321cb6d428d15d4146166d05a870f715f83a6cd03f1ecebbf5272'
def need(ok,msg):
    if not ok: raise ValueError(msg)
def key(rb):
    need(len(rb)==32,'record length')
    return rb[:24]+rb[27:32] # exact network board, side and original game identity
def change_cp(rb,cp):
    need(len(rb)==32 and -1000<=cp<=1000,'bad score or record')
    dst=rb[:24]+struct.pack('<h',cp)+rb[26:]
    need(dst[:24]==rb[:24] and dst[26:]==rb[26:] and key(dst)==key(rb),'non-score mutation')
    return dst
def find_pairs(expected,records):
    """expected: key -> (exact 40k record, 160k score, old split); records: (strict split, actual source record)."""
    seen=set();counts=collections.Counter();hs={s:{n:hashlib.sha256() for n in ('40k','160k','identity')} for s in ('train','validation')};missing=set(expected)
    for split,rb in records:
        need(split in hs,'unknown split')
        k=key(rb)
        if k not in expected:continue
        need(k not in seen,'duplicate matched source row')
        old,cp,prior_split=expected[k]
        need(rb==old,'40k original record identity mismatch')
        need(prior_split!='devval' or split=='validation','devval moved into training')
        deeper=change_cp(rb,cp)
        for tag,value in [('40k',rb),('160k',deeper),('identity',k)]:hs[split][tag].update(value)
        seen.add(k);missing.remove(k);counts[split]+=1
    return {'counts':dict(counts),'missing':len(missing),'missing_keys_sha256':hashlib.sha256(b''.join(sorted(missing))).hexdigest(),'hypothetical_stream_sha256':{s:{k:v.hexdigest() for k,v in h.items()} for s,h in hs.items()}}
def selftest():
    mock=bytes(24)+struct.pack('<hBBI',-12,1,1,123)
    other=bytes([7])+bytes(23)+struct.pack('<hBBI',30,2,0,124)
    expected={key(mock):(mock,42,'train_candidate'),key(other):(other,60,'devval')}
    assert find_pairs(expected,[('train',mock),('validation',other)])['counts']=={'train':1,'validation':1}
    assert find_pairs(expected,[('train',mock)])['missing']==1
    for items,msg in [([('train',change_cp(mock,99))],'identity'),([('train',other)],'devval'),([('train',mock),('train',mock)],'duplicate')]:
        try:find_pairs(expected,items)
        except ValueError as e:assert msg in str(e)
        else:raise AssertionError(msg)
    assert change_cp(mock,25)[26:]==mock[26:]
    print('PASS: in-memory synthetic matched score-only mutations, duplicate and devval/score mismatch rejected; no pack or training.')
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--selftest',action='store_true')
    for f in ('tools','holdout','source-gate','deep-dir','staged-master','external-receipt','claude-receipt','out'):a.add_argument('--'+f,type=pathlib.Path)
    a.add_argument('--source-gate-sha');z=a.parse_args()
    if z.selftest:return selftest()
    need(all((z.tools,z.holdout,z.source_gate,z.source_gate_sha,z.deep_dir,z.staged_master,z.external_receipt,z.claude_receipt,z.out)),'actual source gate and both actual path receipts required')
    need(g.sha(pathlib.Path(g.__file__))==SOURCE_WRAPPER,'source wrapper pin')
    need(g.sha(z.source_gate)==z.source_gate_sha,'source gate SHA')
    r=g.read(z.source_gate);base=z.source_gate.parent;m=g.read(base/'manifest.json')
    need(r['status']=='RESEARCH_GATE_PASSED' and r['training_authorized'] is True and r['research_only'] and m['train_authorization'] is True and m['research_only'] and m['teacher_sha256']==g.N13 and r['pack_manifest_sha256']==g.sha(base/'manifest.json'),'actual strict 40k source gate required')
    need(r['wdl_policy']==m['wdl_policy']=='prospective_claim_unknown_v2' and r['static_technical_reserve_sha256']==m['static_technical_reserve_sha256']==g.STATIC_RESERVE,'WDL/static reserve identity')
    need(g.sha(z.staged_master)==STAGED_MASTER,'staged master pin');sm=g.read(z.staged_master)
    need(not sm['training_authorized'] and len(sm['specifications'])==28 and sum(q['retained'] for q in sm['specifications'])==256297,'stage identity')
    expected_source={q['cohort']['sha256'] for q in sm['specifications']}
    need(len(expected_source)==28 and r.get('source_gates')==m.get('source_gates') and len(m.get('source_gates',[]))==28 and {q['source_manifest_sha256'] for q in m['source_gates']}==expected_source,'strict combined source must cover exact staged 28 cohorts')
    proof=g.require_external_metadata(r,m);need(ep.validate_receipt(z.external_receipt)==proof,'actual external proof mismatch')
    rr={x['role']:x for x in r['additional_receipts']};need(set(rr)=={'external','claude'},'source receipt roles')
    need(g.sha(z.claude_receipt)==rr['claude']['receipt_sha256'],'actual Claude receipt mismatch');cr=g.read(z.claude_receipt)
    need(cr['research_only'] and cr['all_accessible_claude_played_opening_and_legal_pv_paths_covered'] is True and cr['completed_frozen_paths'] is True,'Claude path coverage missing')
    cp=g.pinned(z.claude_receipt.parent,{'file':cr['file'],'sha256':cr['sha256']});ca=np.fromfile(cp,'<u8')
    need(len(ca)==cr['count']==rr['claude']['count']>0 and (ca[1:]>ca[:-1]).all() and g.sha(cp)==rr['claude']['digest_sha256'],'Claude digest proof')
    hm,pk=g.setup(z);need(pk.verify_pack(base)['rows']==m['rows'],'strict source pack verify')
    d=z.deep_dir;need(g.sha(d/'REPORT.json')==DEEP_REPORT and g.sha(d/'INDEPENDENT-AUDIT.json')==DEEP_AUDIT and g.sha(d/'MATCHED-QUARANTINE.jsonl')==MATCHED,'deep evidence pins')
    dr=g.read(d/'REPORT.json');da=g.read(d/'INDEPENDENT-AUDIT.json')
    need(not dr['training_authorized'] and not da['training_authorized'] and da['source_report_sha256']==DEEP_REPORT and da['fresh_independent_160k_exact_replay']==128 and da['exact_40k_original_parity']==10000 and dr['matched_rows']==da['exact_matching_filters']==9771 and dr['staged_master_sha256']==da['staged_master_sha256']==STAGED_MASTER,'deep evidence incomplete')
    for fname,digest in dr['files'].items():need(g.sha(d/fname)==digest,'deep raw file identity '+fname)
    expected={}
    for x in g.rows(d/'MATCHED-QUARANTINE.jsonl'):
        a,b=x['teacher_40k'],x['teacher_160k'];ch=chess.Board(x['fen']);gid=int(x['game_id'].rsplit('-',1)[1])
        need(a['nodes']==40000 and b['nodes']==160000 and a['depth']>=2 and b['depth']>=2 and -1000<=a['cp']<=1000 and -1000<=b['cp']<=1000,'invalid matched teacher')
        need(a['cp']==x['teacher_cp_stm'] and chess.Move.from_uci(a['move']) in ch.legal_moves and chess.Move.from_uci(b['move']) in ch.legal_moves and g.canon(hm,ch)==x['network_symmetry_sha256'],'source label or canonical mismatch')
        old=pk.pack_board(ch,a['cp'],pk.wdl_of(x['outcome_stm']),gid);k=key(old);need(k not in expected,'duplicate expected key');expected[k]=(old,b['cp'],x['split'])
    need(len(expected)==9771,'deep expected count')
    def records():
        for f in m['files']:
            src=g.pinned(base,f);data=src.read_bytes();need(len(data)==32*f['rows'],'strict source size')
            for pos in range(0,len(data),32):yield f['split'],data[pos:pos+32]
    result=find_pairs(expected,records());need(not z.out.exists(),'fresh plan output')
    cnt=result['counts'];usable=cnt.get('train',0)>=2048 and cnt.get('validation',0)>=128
    plan={'status':'TECHNICAL_READ_ONLY_MATCHED_MEMBERSHIP_PLAN_NO_TRAIN_AUTHORIZATION','training_authorized':False,'release_approved':False,'source_gate_sha256':z.source_gate_sha,'source_pack_sha256':r['pack_manifest_sha256'],'deep_report_sha256':DEEP_REPORT,'deep_audit_sha256':DEEP_AUDIT,'matched_sha256':MATCHED,'staged_master_sha256':STAGED_MASTER,'external_path_proof':proof,'claude_receipt_sha256':g.sha(z.claude_receipt),'membership':result,'min_counts_for_later_screen':{'train':2048,'validation':128},'min_counts_met':usable,'warning':'Only hashes of hypothetical 40k/160k byte streams, no pack emitted. The paired plan does not authorize creation, transfer, training, or release.'}
    g.write(z.out,plan);print(g.sha(z.out),json.dumps(plan))
if __name__=='__main__':main()
