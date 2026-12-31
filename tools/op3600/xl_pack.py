"""training file for all Teacher XL pilots, local and on Kaggle: the filtered old rows of pack-g4 (source 'base'), reduced to what the training needs: board, side to move, search score. Result byte = unknown, game id = 0. Order unchanged.
Also the exam list: validation rows of pack-g4 (never uploaded)."""
import hashlib,json,os,numpy as np
from pathlib import Path
C=Path(__file__).resolve().parent; M=json.load(open(C/'pack-g4/manifest.json')); D=C/'xl/pack'; D.mkdir(); n=0; h=hashlib.sha256(); parts=[]
with open(D/'t00.btd','wb') as o:
    for m in M['sources']:
        if m['source']!='base': continue
        for w in m['written']:
            assert w.startswith('t'); r=np.fromfile(C/'pack-g4'/w,np.uint8).reshape(-1,32); assert (r[:,27]<=1).all(); r[:,26]=255; r[:,28:]=0; b=r.tobytes(); o.write(b); h.update(b); n+=len(r); parts.append(dict(input=m['file'],rows=len(r)))
ex=[f'pack-g4/{w}' for m in M['sources'] if m['source'].startswith('val') or m['source']=='ramval' for w,v in m['written'].items() if w.startswith('v') and v['rows']>=2000]
json.dump(dict(rows=n,sha256=h.hexdigest(),bytes=n*32,fields='occupancy, pieces, search score, side to move; result removed, game id removed',protected_rows='see verify',parts=parts),open(D/'manifest.json','w'),indent=1); json.dump(ex,open(C/'xl/exam2.json','w')); print(n,h.hexdigest(),len(ex),'exam files')
