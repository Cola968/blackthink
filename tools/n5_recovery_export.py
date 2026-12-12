"""Summarize offline results without distributing PGNs, networks or labels."""
from n5_recovery_compare import out, root, inputs, csv, hashlib, json
from collections import Counter
import ast, re

folder=root/'docs/V0.5'
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def export():
    themes='tactics king convert quiet_defence draw_defence strategy'.split()
    with (folder/'N5-recovery-positions.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['variant','limit','avg_depth','median_nps','exact','within50','last_change','tb','gross',
                         *['within50_'+k for k in themes],*['gross_'+k for k in themes],'exe_sha256','moves_sha256'])
        for line in (out/'stats.log').read_text().splitlines():
            name,k,d,nps,counts=line.split(maxsplit=4)
            t=Counter(ast.literal_eval(counts))
            moves=out/(name+'-moves.jsonl')
            if len(moves.read_text().splitlines())!=504:
                raise ValueError(name)
            writer.writerow([name,['25k','12ms'][int(k)],d,nps,t['agree'],t['within'],t['flip'],t['tb'],t['gross'],
                             *[t[k] for k in themes],*[t['gross_'+k] for k in themes],digest(inputs(name)[0]),digest(moves)])
    with (folder/'N5-recovery-pairs.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['variant','tc','W','D','L','p0','p1','p2','p3','p4','elo','lo95','hi95','forfeit_c','forfeit_b','pairs_sha256'])
        for p in sorted(out.glob('*-pairs.log')):
            name=p.stem.removesuffix('-pairs')
            rows=[json.loads(s) for s in p.with_suffix('.jsonl').read_text().splitlines()]
            text=p.read_text()
            if len(rows)!=(60 if name.endswith('-confirm') else 30):
                raise ValueError(name)
            wdl,penta,elo,lo,hi,ff=re.search(r'final: .*?W/D/L (\S+)  penta (\[.*?\])  Elo (\S+) \[([^,]+), ([^\]]+)\].*?forfeits c/b (\S+)',text).groups()
            counts=Counter(x['penta'] for x in rows)
            if [counts[i] for i in range(5)]!=json.loads(penta):
                raise ValueError(penta)
            writer.writerow([name,re.search(r'^tc ([^,]+)',text,re.M)[1],*wdl.split('/'),*json.loads(penta),elo,lo,hi,*ff.split('/'),digest(p.with_suffix('.jsonl'))])
if __name__=='__main__':
    export()
