import json,hashlib,pathlib,numpy as np
P=pathlib.Path(__file__).resolve().parent; D=P.parent
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def load(p,h,n):
 assert sha(p)==h; a=np.fromfile(p,'<u8');assert len(a)==n;return a
def hit(x,v):
 j=np.searchsorted(v,x);return (j<len(v))&(v[np.minimum(j,len(v)-1)]==x)
a=load(P/'members-deep20-255k.u64','eb093a73ee65b7095cbc0eb19a505b4fe7175e461daed8a7d65aa785bc4a3b5c',255000);b=load(P/'members-deep80-255k.u64','b23cadb6a4bd543d7ae34a88ad63b5c50f0d4b2f4175a19694d5f43a0ac1f158',255000);old=load(D/'claude-0932/available-claude-union-v3.u64','c085afd52dbfb58f1ba96f4b5783eff97cf60dab8aa18d2786450b99044c0949',10883791);new=load(P/'confirm-deep80-games.u64','ab144220b3065acfd7d80bcd6867fb7113820274497687c79e43c27d0f72142f',218413);x=load(D/'claude-0932/realized40k-ordered.u64','c87cb585d5ca93acaebe221c995f0b4c292b60f70dac19adf92420da5ae4b273',3549490);r={};common=np.intersect1d(a,b);assert len(np.unique(a))==len(a) and len(np.unique(b))==len(b)
for name,rows in [('deep20',a),('deep80',b),('common',common),('deep20_only',np.setdiff1d(a,b)),('deep80_only',np.setdiff1d(b,a))]:
 u=hit(rows,old);v=hit(rows,new);w=hit(rows,np.sort(x));r[name]={'rows':len(rows),'old_path_hits':int(u.sum()),'confirmation_path_hits':int(v.sum()),'additional_confirmation_hits':int((v&~u).sum()),'all_path_hits':int((u|v).sum()),'ram_realized_crosscloud_key_hits':int(w.sum())}
report={'training_authorized':False,'scope':'canonical-key counts, not proof of complete non-score byte equality, independent of Claude report; played paths not necessarily PV paths; realized crosscloud overlap not automatically a holdout hit','same_digest_multiset':bool(np.array_equal(np.sort(a),np.sort(b))),'same_order_digest_positions':int((a==b).sum()),'common_digest_rows':len(common),'counts':r}
(P/'MEMBERSHIP.json').write_text(json.dumps(report,indent=2,sort_keys=True));print(json.dumps(report,indent=2))
