import json, hashlib, pathlib, numpy as np
P=pathlib.Path(__file__).resolve().parent; D=P.parent; S=D.parent; B=S.parent
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def load(p,h,n,sorted=False):
 assert sha(p)==h,(p,sha(p)); a=np.fromfile(p,'<u8');assert len(a)==n
 if sorted: assert np.all(a[1:]>a[:-1])
 return a
def hits(x,v):
 j=np.searchsorted(v,x); return (j<len(v))&(v[np.minimum(j,len(v)-1)]==x)
C=load(P/'confirm-deep80-games.u64','ab144220b3065acfd7d80bcd6867fb7113820274497687c79e43c27d0f72142f',218413,True)
old=load(D/'claude-0932/available-claude-union-v3.u64','c085afd52dbfb58f1ba96f4b5783eff97cf60dab8aa18d2786450b99044c0949',10883791,True)
x=load(D/'claude-0932/realized40k-ordered.u64','c87cb585d5ca93acaebe221c995f0b4c292b60f70dac19adf92420da5ae4b273',3549490)
sp=D/'claude-0932/handoff/devval.bits'; manifest=json.loads((sp.parent/'MANIFEST.json').read_text()); assert sha(sp)==manifest['split_bitmap']['sha256']; dev=np.unpackbits(np.fromfile(sp,'u1'),bitorder='little')[:len(x)].astype(bool)
static=S/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(static)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'; st=np.unique(np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in static.read_text().splitlines()],dtype='<u8')); assert len(st)==6023
h0=hits(x,old);hs=hits(x,st);prior=h0|hs; assert int(h0.sum())==34210 and int(prior.sum())==34217 and int(hs.sum())==13
hc=hits(x,C);new=hc&~prior; combined=prior|hc; u=np.union1d(old,C); out=P/'available-claude-union-v4.u64';u.tofile(out)
counts=lambda flag:{'all':int(flag.sum()),'train_candidate':int((flag&~dev).sum()),'devval':int((flag&dev).sum())}
report={'training_authorized':False,'scope':'actual-byte SHA-validated new confirmation digest union, prior 411-shard independent digest order verified; not independently replayed PGNs; historical/static prior counts unchanged; not a Research Gate','confirmation_sha256':sha(P/'confirm-deep80-games.u64'),'confirmation_count':len(C),'union_count':len(u),'union_sha256':sha(out),'new_union_digests':len(u)-len(old),'previous_exclusions':counts(prior),'confirmation_hits':counts(hc),'additional_exclusions':counts(new),'combined_exclusions':counts(combined),'remaining':counts(~combined),'missing':['external600 actual bytes','Kaggle prior15 bytes','8 local sealed holdouts','global cross-cloud join','confirmation PGNs independent replay and PV paths']}
(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)); print(json.dumps(report,indent=2))
