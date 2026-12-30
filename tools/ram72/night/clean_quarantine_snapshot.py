"""Known-scope immutable derivative of original quarantine. Never training clearance."""
import argparse,pathlib,json,hashlib,collections,struct,sqlite3
from verify_night_selfplay import REC,board_from_key,packed,orbit,sha
import chess
def main():
 a=argparse.ArgumentParser();a.add_argument('--root',required=True);a.add_argument('--quality',required=True);a.add_argument('--exclude-bin',required=True);a.add_argument('--out',required=True);q=a.parse_args()
 root=pathlib.Path(q.root);quality=pathlib.Path(q.quality);report=json.loads(quality.read_text());assert report['total_rows']==2744065
 out=pathlib.Path(q.out);out.mkdir(exist_ok=False)
 p=pathlib.Path(q.exclude_bin);raw=p.read_bytes();assert len(raw)%25==0
 keys={raw[i:i+25] for i in range(0,len(raw),25)};assert len(keys)==len(raw)//25
 # Each known canonical key expands to all raw feature orientations.
 rm={}
 for k in keys:
  b=board_from_key(k);assert orbit(b)==k
  h=b.transform(chess.flip_horizontal)
  for b2 in (b,h,b.mirror(),h.mirror()):
   v=packed(b2);assert v not in rm or rm[v]==k;rm[v]=k
 files=[]
 for rel,h in report['receipts'].items():
  rp=root/rel;assert sha(rp)==h
  receipt=json.loads(rp.read_text())
  for n,s in receipt['files'].items():files.append((rp.parent/n,s, pathlib.Path(rel).parent/n))
 total=collections.Counter();hits=set();affected=set();counts=[];src_hashes={}
 for src,s,rel in files:
  data=src.read_bytes();assert hashlib.sha256(data).hexdigest()==s['sha256'] and len(data)==REC.size*s['rows']
  src_hashes[str(rel)]=s['sha256'];removed=0;kept=bytearray()
  for i in range(0,len(data),REC.size):
   r=data[i:i+REC.size];raw_key=r[:24]+r[27:28];k=rm.get(raw_key)
   if k is None:kept.extend(r)
   else:
    hits.add(k);affected.add(int.from_bytes(r[28:32],'little'));removed+=1
  dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True)
  dst.write_bytes(kept);assert len(kept)//REC.size+removed==s['rows']
  counts.append({'path':str(rel),'source_sha256':s['sha256'],'sha256':sha(dst),'input_rows':s['rows'],'removed':removed,'retained':len(kept)//REC.size});total['removed']+=removed;total['retained']+=len(kept)//REC.size
 assert total['removed']+total['retained']==2744065 and total['removed']==len(hits)
 # Independently re-scan cleaned outputs: every packed key misses all known orbit representatives.
 for rec in counts:
  data=(out/rec['path']).read_bytes();assert hashlib.sha256(data).hexdigest()==rec['sha256'];assert all(data[i:i+24]+data[i+27:i+28] not in rm for i in range(0,len(data),REC.size))
 (out/'affected-game-ids.json').write_text(json.dumps(sorted(affected))+'\n')
 receipt={'status':'PARTIAL_KNOWN_SCOPE_CLEANED_QUARANTINE_ONLY_NO_TRAINING','source_rows':2744065,'known_keys':len(keys),'exclusion_sha256':sha(p),'quality_sha256':sha(quality),'removed':total['removed'],'retained':total['retained'],'affected_games':len(affected),'files':counts,'limitations':'Only provided known exact key exclusions. Missing historical holdouts, later diagnostic/playon trajectories require new checks. No training or data release.'}
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print({k:v for k,v in receipt.items() if k!='files'})
if __name__=='__main__':main()
