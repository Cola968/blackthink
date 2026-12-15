"""Fast Lichess PGN filter (bytes, header-first). Same acceptance rules as filter_pgn.py:
Variant Standard, Termination Normal, no BOT title, no [FEN], valid Result, both Elo >= MINELO, TimeControl base >= 180 s;
comments {..} stripped. Truncated last game is dropped. usage: filter_pgn_fast.py src.zst dst.pgn maxgames pylib [minelo]"""
import sys,io,re
sys.path.insert(0,sys.argv[4])
import zstandard
src,dst,maxgames=sys.argv[1],sys.argv[2],int(sys.argv[3]);minelo=int(sys.argv[5]) if len(sys.argv)>5 else 2200
d=zstandard.ZstdDecompressor().stream_reader(open(src,'rb'),read_size=1<<22)
f=io.BufferedReader(d,buffer_size=1<<24)
cm=re.compile(rb'\{[^}]*\}\s*')
n=kept=0;out=open(dst,'wb')
hdr={};hl=[];mv=[];state=0
def decide(h):
    if h.get(b'Variant',b'Standard')!=b'Standard' or h.get(b'Termination')!=b'Normal':return False
    if h.get(b'WhiteTitle')==b'BOT' or h.get(b'BlackTitle')==b'BOT' or b'FEN' in h:return False
    if h.get(b'Result') not in (b'1-0',b'0-1',b'1/2-1/2'):return False
    try:
        if min(int(h[b'WhiteElo']),int(h[b'BlackElo']))<minelo:return False
        if int(h[b'TimeControl'].split(b'+')[0])<180:return False
    except (KeyError,ValueError):return False
    return True
def flush():
    global n,kept
    if not hl:return
    n+=1
    if mv and decide(hdr):
        out.write(b''.join(hl)+b'\n'+cm.sub(b'',b''.join(mv))+b'\n');kept+=1
hdrre=re.compile(rb'^\[(\w+) "([^"]*)"\]')
try:
    for line in f:
        if line.startswith(b'['):
            if mv:
                flush();hdr={};hl=[];mv=[]
                if kept>=maxgames:break
            m=hdrre.match(line)
            if m:hdr[m.group(1)]=m.group(2)
            hl.append(line)
        elif line.strip():mv.append(line)
except Exception as e:
    print('stream end:',type(e).__name__,e)
else:
    pass
# last (possibly truncated) game intentionally dropped
out.close();print('read',n,'kept',kept)
