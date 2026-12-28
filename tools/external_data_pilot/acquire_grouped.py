#!/usr/bin/env python3
"""Bounded sequential public CC0 Lichess prefix. No arbitrary compressed offsets."""
import argparse, urllib.request, pathlib, hashlib, io, zstandard, json, time
URL='https://database.lichess.org/lichess_db_eval.jsonl.zst'
class Capped(io.RawIOBase):
    def __init__(self,r,cap): self.r=r; self.cap=cap; self.n=0; self.h=hashlib.sha256()
    def readable(self): return True
    def readinto(self,b):
        x=self.r.read(min(len(b),self.cap-self.n)) if self.n<self.cap else b''
        n=len(x); b[:n]=x; self.n+=n; self.h.update(x); return n

def main():
    p=argparse.ArgumentParser();p.add_argument('--rows',type=int,required=True,choices=(100000,1000000));p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    cap=128*1024**2 if a.rows==100000 else 512*1024**2
    rawcap=256*1024**2 if a.rows==100000 else 2*1024**3
    if a.out.exists(): raise ValueError('refuse overwrite')
    a.out.mkdir(parents=True); t=time.monotonic(); path=a.out/'sample.jsonl'; h=hashlib.sha256(); n=raw=0
    req=urllib.request.Request(URL,headers={'Range':f'bytes=0-{cap-1}','User-Agent':'BlackthinkResearch/1.0 (bounded CC0 dataset pilot)'})
    with urllib.request.urlopen(req,timeout=15) as res:
        ran=res.headers.get('Content-Range','')
        if res.status!=206 or not ran.startswith(f'bytes 0-{cap-1}/'): raise ValueError('server did not confirm bounded Range')
        source=Capped(res,cap)
        with zstandard.ZstdDecompressor().stream_reader(source,read_size=131075) as z, io.BufferedReader(z,buffer_size=131072) as r, path.open('xb') as f:
            while n<a.rows:
                if time.monotonic()-t>250: raise TimeoutError('wall budget exceeded')
                b=r.readline(min(1<<20,rawcap-raw+1))
                if not b or not b.endswith(b'\n') or raw+len(b)>rawcap: raise ValueError('incomplete row or raw cap before target')
                x=json.loads(b)
                if not isinstance(x.get('fen'),str) or not isinstance(x.get('evals'),list): raise ValueError('unexpected schema')
                f.write(b); h.update(b); raw+=len(b); n+=1
            r.close()
        receipt={'status':'COMPLETE_RAW_PREFIX_QUARANTINE_ONLY','url':URL,'http_status':res.status,'range':ran,'etag':res.headers.get('ETag'),'last_modified':res.headers.get('Last-Modified'),'max_compressed_bytes':cap,'actual_compressed_bytes':source.n,'compressed_prefix_sha256':source.h.hexdigest(),'max_decoded_bytes':rawcap,'decoded_bytes':raw,'decoded_sha256':h.hexdigest(),'rows':n,'elapsed_s':round(time.monotonic()-t,3),'bias':'sequential prefix, no representative population inference'}
    (a.out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=='__main__':main()
