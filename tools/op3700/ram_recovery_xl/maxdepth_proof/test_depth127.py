import copy,json,pathlib,sys
import depth127 as m
from teacherxl_runner import parse_info
def extract(lines):
    infos=[z for t in lines if (z:=parse_info(t)) is not None]; n=m.NATIVE.fullmatch(lines[-2])
    if not n:return False
    return m.raw_proven(lines,infos,infos[-1],int(n[1]),n[5],n[4],5000)
def main(raw,src,exe,net):
    assert m.sha(raw)=='1d78a75247a698eecdd99541f952c1daf38e97e066cba096754006fb48f9876b'
    assert m.check_pins(src,exe,net)
    records=[json.loads(i) for i in pathlib.Path(raw).open()]; j=max(i for i,x in enumerate(records) if x['direction']=='in' and x['line'].startswith('go nodes '))
    assert records[j]['line']=='go nodes 5000'
    lines=[x['line'] for x in records[j+1:] if x['direction']=='out']
    assert extract(lines)
    inputs=[]
    for old,new in [('depth 127','depth 126'),('nodes 2921','nodes 2920'),('score 0','score 1'),('played g7g8','played g7f8'),('nodes 2921','nodes 5001')]:
        q=lines.copy();q[-2]=q[-2].replace(old,new);inputs.append(q)
    q=lines.copy();q[-3]=q[-3].replace('score cp 0','score cp 0 lowerbound');inputs.append(q)
    q=lines.copy();q[-3]=q[-3].replace('seldepth 1 ','');inputs.append(q)
    inputs.append(lines[1:]);inputs.append(lines[:-2]+['info depth 127 score cp 0 nodes 3000 pv g7g8']+lines[-2:])
    for q in inputs:assert not extract(q),q[-3:]
    print('DEPTH127_PROOF_ONLY PASS actual frozen pins, 127 complete exact depths, 2921 native nodes, nine altered telemetry rejects; source remains aborted')
if __name__=='__main__':main(*sys.argv[1:])
