import sys,io,re,hashlib
sys.path.insert(0,sys.argv[4])
import zstandard
src,dst,maxgames=sys.argv[1],sys.argv[2],int(sys.argv[3])
d=zstandard.ZstdDecompressor().stream_reader(open(src,'rb'))
t=io.TextIOWrapper(d,encoding='utf-8',errors='replace',newline='\n')
def hdr(b,k):
    m=re.search(r'^\[%s "([^"]*)"\]'%k,b,re.M);return m.group(1) if m else ''
n=kept=0;buf=[];out=open(dst,'w',encoding='utf-8',newline='\n')
def flush(b):
    global n,kept
    n+=1
    if hdr(b,'Variant') not in ('','Standard') or hdr(b,'Termination')!='Normal':return
    if 'Title "BOT"' in b or '[FEN ' in b or '%eval' in b or '%clk' in b and False:return
    if hdr(b,'Result') not in('1-0','0-1','1/2-1/2'):return
    try:
        if min(int(hdr(b,'WhiteElo')),int(hdr(b,'BlackElo')))<2200:return
        base=int(hdr(b,'TimeControl').split('+')[0])
    except ValueError:return
    if base<180:return
    out.write(re.sub(r'\{[^}]*\}\s*','',b)); kept+=1
cur=[];seen_moves=False
try:
    for line in t:
        if line.startswith('[Event ') and seen_moves:
            flush(''.join(cur));cur=[];seen_moves=False
            if kept>=maxgames:break
        cur.append(line)
        if line.strip() and not line.startswith('['):seen_moves=True
except Exception as e:
    print('stream end:',type(e).__name__,e)
print('read',n,'kept',kept)
