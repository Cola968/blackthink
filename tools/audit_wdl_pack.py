"""Read-only WDL coverage audit for hash-verified BTDATA1 packs."""
import argparse,collections,hashlib,json,pathlib

def audit(root):
    root=pathlib.Path(root);manifest_bytes=(root/'manifest.json').read_bytes();m=json.loads(manifest_bytes)
    if m.get('schema')!=1 or m.get('format')!='BTDATA1' or m.get('record_bytes')!=32:raise ValueError('unsupported pack')
    files=m['files'];names={f['file'] for f in files}
    if len(names)!=len(files) or names!={p.name for p in root.glob('*.btd')}:raise ValueError('missing, duplicate or extra shards')
    counts={s:collections.Counter() for s in ('train','validation')}
    for f in files:
        name=f['file'];p=root/name
        if p.parent!=root or f['split'] not in counts:raise ValueError('invalid shard path/split')
        sha=hashlib.sha256();n=0;c=collections.Counter()
        with p.open('rb') as stream:
            while block:=stream.read(32*65536):
                if len(block)%32:raise ValueError('truncated record')
                sha.update(block);n+=len(block)//32;c.update(block[26::32])
        if sha.hexdigest()!=f['sha256'] or n!=f['rows'] or set(c)-{0,1,2,255}:raise ValueError('invalid shard '+name)
        counts[f['split']].update(c)
    out={}
    for split,c in counts.items():
        n=sum(c.values());assert n==m['rows'][split];out[split]={'rows':n,'loss':c[0],'draw':c[1],'win':c[2],'unknown':c[255],'known_fraction':(n-c[255])/n if n else None}
    if (root/'manifest.json').read_bytes()!=manifest_bytes:raise ValueError('manifest changed during read')
    return {'manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),'splits':out}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--pack',required=True);args=a.parse_args();print(json.dumps(audit(args.pack),indent=2))

