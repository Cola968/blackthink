#!/usr/bin/env python3
"""Bounded descriptive source-order and phase-selection bias audit; no training output."""
import argparse,collections,hashlib,json,pathlib,time

def phase(fen):
    s=fen.split()[0].lower(); v=sum(s.count(p)*w for p,w in [('n',1),('b',1),('r',2),('q',4)])
    return 'opening_like' if v>=18 else 'mid' if v>=8 else 'end'
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def main():
    p=argparse.ArgumentParser(); p.add_argument('--raw',required=True,type=pathlib.Path);p.add_argument('--candidates',required=True,type=pathlib.Path);p.add_argument('--report',required=True,type=pathlib.Path);p.add_argument('--report-sha',required=True);p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args(); t=time.monotonic()
    if a.out.exists():raise ValueError('no overwrite')
    if sha(a.report)!=a.report_sha:raise ValueError('report SHA')
    m=json.loads(a.report.read_text()); n=m['raw_complete_rows']
    if m['status']!='QUARANTINE_NO_TRAINING' or m['trainable_rows']!=0 or not m['target_reached'] or n not in (100000,1000000):raise ValueError('input gate')
    if sha(a.raw)!=m['source_prefix_sha256'] or sha(a.candidates)!=m['candidate_sha256']:raise ValueError('source/candidate SHA')
    blocks=[{'raw_top_cp':collections.Counter(),'raw_mate':collections.Counter(),'raw_other':collections.Counter(),'accepted':collections.Counter(),'raw_deep':collections.Counter(),'accepted_deep':collections.Counter()} for _ in range((n+99999)//100000)]
    count=0
    for i,line in enumerate(a.raw.open('rb')):
        if i>=n:raise ValueError('too many raw rows')
        x=json.loads(line); b=blocks[i//100000]; ph=phase(x['fen']); top=max(x['evals'],key=lambda e:e['depth']);pv=top['pvs'][0]
        if 'mate'in pv:b['raw_mate'][ph]+=1
        elif type(pv.get('cp')) is int:
            b['raw_top_cp'][ph]+=1
            if top['knodes']>=5000 and top['depth']>=35:b['raw_deep'][ph]+=1
        else:b['raw_other'][ph]+=1
        count+=1
    if count!=n:raise ValueError('wrong raw count')
    k=0
    for line in a.candidates.open('rb'):
        r=json.loads(line); i=r['line']-1; ph=r['strata']['phase']; assert phase(r['fen4'])==ph; assert 0<=i<n
        b=blocks[i//100000]; b['accepted'][ph]+=1
        if r['selection']['knodes']>=5000 and r['selection']['depth']>=35:b['accepted_deep'][ph]+=1
        k+=1
    if k!=m['candidate_rows']:raise ValueError('candidate count')
    for i,b in enumerate(blocks):
        b['raw_index_range']=[i*100000+1,min((i+1)*100000,n)];b['phase_selection_rate']={p:round(b['accepted'][p]/v,6) for p,v in b['raw_top_cp'].items() if v}
    result={'status':'QUARANTINE_DESCRIPTIVE_ONLY','source_report_sha256':a.report_sha,'source_prefix_sha256':m['source_prefix_sha256'],'candidate_sha256':m['candidate_sha256'],'raw_rows':count,'accepted_rows':k,'raw_phase_method':'material phase proxy from FEN piece letters (not board legality); differs from scale raw valid-FEN counts','blocks':blocks,'elapsed_s':round(time.monotonic()-t,3),'trainable_rows':0}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
