"""Public Lichess Syzygy bytes, offline diagnostics ONLY; no position uploads."""
import concurrent.futures,hashlib,json,re,subprocess,sys,time,urllib.request
from pathlib import Path
D=Path(sys.argv[1]);BASE='https://tablebase.lichess.ovh/tables/standard/';H={n:h for h,n in (l.split() for l in (D/'official-sha256.txt').read_text().splitlines())}; extra={'KRPvKR','KQRvKR','KRRvKR','KRBvKR','KRNvKR'};files=[n for n in H if re.fullmatch(r'K[QRBNP]*vK[QRBNP]*\.rtb[zw]',n) and (len(n.split('.')[0].replace('v',''))<=4 or n.split('.')[0] in extra)]
assert 20<len(files)<100 and all(k+'.rtbw' in files and k+'.rtbz' in files for k in extra)
# Official directory listing supplies lengths; cap total before downloading.
sizes={}
for kind in ('wdl','dtz'):
 u=BASE+'3-4-5-'+kind+'/'
 with urllib.request.urlopen(u,timeout=20) as f: page=f.read(2000000).decode('utf-8')
 for n,size in re.findall(r'<a href="([A-Zv]+\.rtb[zw])">[^<]+</a>\s+\S+\s+\S+\s+(\d+)',page):sizes[n]=int(size)
assert all(n in sizes for n in files), 'missing directory sizes'
assert sum(sizes[n] for n in files)<=128*1024**2, 'oracle cap exceeded'
print('planned files',len(files),'bytes',sum(sizes[n] for n in files),flush=True)
def get(n):
 p=D/n;kind='wdl' if n.endswith('w') else 'dtz'; url=BASE+'3-4-5-'+kind+'/'+n
 if p.exists(): raise ValueError('existing file')
 tmp=p.with_suffix(p.suffix+'.tmp');subprocess.run(['curl','-fsSL','--max-time','60','--max-filesize',str(sizes[n]),url,'-o',str(tmp)],check=True)
 b=tmp.read_bytes();assert len(b)==sizes[n] and hashlib.sha256(b).hexdigest()==H[n],n;tmp.rename(p);return {'file':n,'sha256':H[n],'bytes':len(b),'url':url}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex: results=list(ex.map(get,files))
(D/'receipt.json').write_text(json.dumps({'status':'VERIFIED_PUBLIC_SYZYGY_EVALUATION_ONLY','source_checksum':hashlib.sha256((D/'official-sha256.txt').read_bytes()).hexdigest(),'files':results,'bytes':sum(x['bytes'] for x in results)},indent=2));print('verified',len(results),'files',sum(x['bytes'] for x in results),flush=True)
