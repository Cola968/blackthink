"""Read-only route capacity estimate on known-scope cleaned QUARANTINE_ONLY data. No labels read."""
import pathlib,json,hashlib,collections,numpy as np
p=pathlib.Path(__file__).parent.parent/'night/original-cleaned-after-200-adaptive-20261230'
r=json.loads((p/'receipt.json').read_text());assert r['status']=='PARTIAL_KNOWN_SCOPE_CLEANED_QUARANTINE_ONLY_NO_TRAINING'
counts=collections.Counter();gids=collections.defaultdict(set);n=0
for f in r['files']:
 path=p/f['path'];data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==f['sha256']
 a=np.frombuffer(data,dtype=np.uint8).reshape(-1,32);assert len(a)==f['retained'];n+=len(a)
 # actual pieces in packed occupancy order, not padding nibbles
 occ=np.unpackbits(a[:,:8],axis=1).sum(axis=1)
 c=np.empty((len(a),32),np.uint8);c[:,::2]=a[:,8:24]&15;c[:,1::2]=a[:,8:24]>>4
 mask=np.arange(32)[None,:]<occ[:,None]
 rook=((c==3)&mask).sum(axis=1)==1;rook&=((c==9)&mask).sum(axis=1)==1
 pawn=(((c==0)|(c==6))&mask).any(axis=1)
 forbidden=(np.isin(c,[1,2,4,7,8,10])&mask).any(axis=1)
 route=rook&pawn&~forbidden
 k=path.name.split('.')[0];counts[k]+=int(route.sum())
 for x in a[route,28:32]:gids[k].add(int.from_bytes(x.tobytes(),'little'))
assert n==2738592
report={'scope':'QUARANTINE_ONLY known-scope derivative; exact route upper bound prior to missing/latest exclusions','rows_examined':n,'route_counts':counts,'game_counts':{k:len(v) for k,v in gids.items()},'distinct_train_games':len(set().union(*(v for k,v in gids.items() if '-train-' in k))),'distinct_val_games':len(set().union(*(v for k,v in gids.items() if '-val-' in k))),'routed_train_rows':sum(v for k,v in counts.items() if '-train-' in k),'routed_val_rows':sum(v for k,v in counts.items() if '-val-' in k)}
out=pathlib.Path(__file__).with_name('rook-route-capacity.json');out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
