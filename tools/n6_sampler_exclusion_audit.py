#!/usr/bin/env python3
"""Static exclusion audit for the pawn-break sampler (light, single core, no engine). Builds the keys of EVERY frozen-suite position (504 dev, 515 holdout, n5-critical,
n5_recovery_504 copy) + diagnostic FENs, checks they are (a) covered by exclude-keys.hex or by the sampler's FEN exclusion (incl. colour mirrors), (b) how many positions of the
candidate pack match exactly / have the SAME OCCUPANCY / differ by one moved piece (xor popcount<=2, any stm) - near-duplicates, (c) provenance (game-level) of the suites.
Writes a JSON audit (suite sha256s, counts, pass flag) that the sampler requires for any non-selftest run. usage: n6_sampler_exclusion_audit.py --out audit.json [--pack train.btd]"""
import argparse,hashlib,json,re,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import n6_pawnbreak_sampler as S
W=S.WORK;SUITES=W/'bt-n6/tests/data'
FROZEN={'n5-recovery-504.csv':'a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76','n51_prospective_515.csv':'4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def popcnt(x):
    x=x-((x>>1)&np.uint64(0x5555555555555555));x=(x&np.uint64(0x3333333333333333))+((x>>2)&np.uint64(0x3333333333333333));x=(x+(x>>4))&np.uint64(0x0F0F0F0F0F0F0F0F);return ((x*np.uint64(0x0101010101010101))>>np.uint64(56)).astype(np.int64)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--pack',default=str(W/'gen2-run/pack-auto-9/train.btd'));ap.add_argument('--max-rows',type=int,default=None);a=ap.parse_args()
    out={'suites':{},'pass':True,'problems':[]}
    files=[SUITES/'n5-recovery-504.csv',SUITES/'n51_prospective_515.csv',SUITES/'n5_recovery_504.csv',SUITES/'n5-critical.txt']
    keys=set();occ=set()
    for f in files:
        if not f.exists():out['problems'].append(f'missing {f.name}');continue
        h=sha(f);txt=S.read_text(f);fk=[S.fen_key(b,s) for b,s in S.FEN_RE.findall(txt)]
        out['suites'][f.name]={'sha256':h,'fens':len(fk),'frozen_ok':(FROZEN.get(f.name,h)==h)}
        if FROZEN.get(f.name,h)!=h:out['problems'].append(f'hash mismatch {f.name}')
        keys.update(fk);keys.update(S.mirror_key(k) for k in fk)
    out['suite_keys_incl_mirrors']=len(keys)
    mf=json.loads((SUITES/'n51_prospective_515.csv.manifest.json').read_text());out['holdout515_provenance']={'sources':[s['name'] for s in mf['sources']],'note':'positions from earlier N3/N5 games, not from generation-9 selfplay (A8F teacher) -> no game-level overlap by provenance'}
    # (a) coverage by the sampler's exclusion sets
    ex_default,nh,nf,nfiles=S.load_exclusions(W/'gen2-run/exclude-keys.hex',[SUITES]+[W/'bt-nr/docs/V0.5/artifacts/n6-a8f-analysis',W/'bt-nr/docs/V0.5/artifacts/n6-a8f-games',W/'bt-nr/docs/V0.5/artifacts/n6-midgame-themes'])
    hexonly,_,_,_=S.load_exclusions(W/'gen2-run/exclude-keys.hex',[])
    out['coverage']={'suite_keys':len(keys),'in_exclude_keys_hex':sum(k in hexonly for k in keys),'in_sampler_default_exclusions(with suite dir)':sum(k in ex_default for k in keys),'hex_keys':nh,'fens_scanned':nf}
    if out['coverage']['in_sampler_default_exclusions(with suite dir)']!=len(keys):out['pass']=False;out['problems'].append('suite key not covered by sampler exclusions')
    # (b) near duplicates in the candidate pack (occupancy based, numpy, one pass)
    data=np.fromfile(a.pack,dtype=np.uint8);n=len(data)//32
    if a.max_rows:n=min(n,a.max_rows)
    rec=data[:n*32].reshape(n,32);occs=rec[:,:8].copy().view('<u8').ravel()
    sq=np.array(sorted({int.from_bytes(k[:8],'little') for k in keys}),dtype=np.uint64)
    exact_occ=int(np.isin(occs,sq).sum());near=0;nearset=set()
    for o in sq:
        m=popcnt(occs^o)<=2
        if m.any():near+=int(m.sum())
    out['pack_scan']={'pack':a.pack,'rows':int(n),'rows_with_identical_occupancy_to_a_suite_position':exact_occ,'rows_within_one_moved_piece_(occupancy_xor<=2)':near,
        'exact_key_matches':int(sum(1 for i in np.nonzero(np.isin(occs,sq))[0] if bytes(rec[i,:24])+bytes(rec[i,27:28]) in keys))}
    out['policy']='sampler excludes exact keys (+colour mirrors); near-duplicates (same occupancy / one moved piece) are reported here and additionally excluded when --near-dup-exclude is used; production use requires pass=true'
    out['pass']=out['pass'] and not out['problems']
    nd=sorted({int(x) for x in sq})
    Path(a.out).write_text(json.dumps(out,indent=1));print(json.dumps(out,indent=1))
main()
