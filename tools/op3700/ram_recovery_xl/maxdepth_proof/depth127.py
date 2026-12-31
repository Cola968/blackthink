"""Inactive proof-only helper. Requires explicit policy selection before future use."""
import hashlib,pathlib,re
POLICY='MAX_DEPTH_127_EXACT_COMPLETED_V1'
MARK='MAX_DEPTH_127'
ENGINE='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
SOURCES={'search.cpp':'8f05125c664ee637434298465e522b6ab5a864a6e1a69b024f6f2c5cb8a0ec9f','search.hpp':'a1b2afcaca793fc979b2c3a34c87bea91dcff627e631ef1de1f2a126c3627737','uci.cpp':'9b7fc61d71bdfd66d890c9ac7463e8c8e205c0947b5e6c80c2bbee6b08a7f53a'}
NATIVE=re.compile(r'^info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)$')
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def check_pins(src,engine,net):
    return sha(engine)==ENGINE and sha(net)==NET and all(sha(pathlib.Path(src)/n)==s for n,s in SOURCES.items())
def proven(q,budget):
    return (type(q.get('nodes')) is int and 0<q['nodes']<budget and q.get('depth')==127 and q.get('bound')=='exact' and type(q.get('cp')) is int and q.get('mate') is None and q.get('bestmove')==q.get('completed_move') and bool(q.get('bestmove')))
def raw_proven(lines,infos,top,n,best,completed,budget):
    if not (type(n) is int and 0<n<budget and len(lines)==129 and len(infos)==127 and infos[-1]==top and lines[-1].split()[:2]==['bestmove',best]):return False
    if not all(i['depth']==j and i['completed'] and i['bound']=='exact' and i['mpv']==1 and i['pv'] for j,i in enumerate(infos,1)):return False
    if not (all(lines[j].startswith('info depth ') for j in range(127)) and all(a['nodes']<=b['nodes'] for a,b in zip(infos,infos[1:])) and top['score_type']=='cp' and top['nodes']==n and top['pv'][0]==best==completed):return False
    m=NATIVE.fullmatch(lines[-2]);return bool(m and (int(m[1]),int(m[2]),int(m[3]),m[4],m[5],int(m[6]))==(n,top['score'],127,completed,best,768))
