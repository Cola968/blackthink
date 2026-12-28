#!/usr/bin/env python3
"""Independent read-only exact-source, legal PV, and distribution audit; never admits data."""
import argparse,collections,hashlib,json,pathlib,time
import chess
from pilot import pack,key
P=pathlib.Path

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check(a):
    t=time.monotonic(); inp=P(a.input); report=P(a.report); out=P(a.output)
    if out.exists() or inp.stat().st_size>256*1024**2:raise ValueError('output/input cap')
    if digest(inp)!=a.input_sha or digest(report)!=a.report_sha:raise ValueError('input digest mismatch')
    m=json.loads(report.read_text()); assert m['output_sha256']==a.input_sha and m['selected']==a.rows and m['trainable_rows']==0 and m['global_holdout_verified'] is False
    items={e['sha']:e for e in m['input_sources']}; files={}
    for p in map(P,a.source):
        if p.stat().st_size>512*1024**2:raise ValueError('source cap')
        d=digest(p); assert d in items and d not in files; files[d]=p.open('rb')
    assert set(files)==set(items)
    n=0; exact=set();fens=set();orbits=set(); starts=set(); phases=collections.Counter(); stm=collections.Counter(); quality=collections.defaultdict(collections.Counter); pv_errors=[];source_counts=collections.Counter()
    try:
        for line in inp.open('rb'):
            n+=1
            if n>a.rows:raise ValueError('row cap')
            x=json.loads(line); sel=x.pop('balanced_selection'); src=sel['input_candidate_sha256']; off=sel['input_candidate_byte_offset']; assert isinstance(off,int) and off>=0
            f=files[src]; f.seek(off); old=f.readline(8*1024*1024); assert old.endswith(b'\n') and hashlib.sha256(old).hexdigest()==sel['input_candidate_line_sha256'] and x==json.loads(old)
            ident=(src,off); assert ident not in starts; starts.add(ident);source_counts[src]+=1
            b=chess.Board(x['fen4']+' 0 1'); fen=' '.join(b.fen(en_passant='fen').split()[:4]); k=key(pack(b,0,0)); assert b.is_valid() and fen==x['fen4'] and k.hex()==x['network_key'] and k not in exact and fen not in fens
            exact.add(k); fens.add(fen)
            orb=min(k,key(pack(b.mirror(),0,0)),key(pack(b.transform(chess.flip_horizontal),0,0)),key(pack(b.mirror().transform(chess.flip_horizontal),0,0))); assert orb.hex()==sel['geometric_orbit_key'] and orb not in orbits;orbits.add(orb)
            cp=x['original_cp_white']; assert x['projected_cp_stm']==(cp if b.turn else -cp)
            ph=x['strata']['phase']; phases[ph]+=1; stm['white' if b.turn else 'black']+=1
            q=quality[ph];q['rows']+=1;q['cp_zero']+=cp==0;q['abs_cp_le100']+=abs(cp)<=100;q['depth_ge40']+=x['selection']['depth']>=40;q['nodes_ge5m']+=x['selection']['knodes']>=5000
            pv=x['selection']['pv'].split(); assert pv
            q['pv_plies_listed']+=len(pv)
            first=None;error=None
            for i,u in enumerate(pv):
                try:
                    move=b.parse_uci(u)
                    if not move or move not in b.legal_moves:raise ValueError('illegal move')
                    if i==0: first=(b.is_capture(move),bool(move.promotion),b.gives_check(move))
                    b.push(move)
                except ValueError:
                    error=i;break
            if error is not None:
                q['pv_invalid']+=1
                if len(pv_errors)<32:pv_errors.append({'output_row':n,'source_row_sha256':sel['input_candidate_line_sha256'],'first_invalid_ply':error+1})
            else:q['pv_legal_full']+=1
            if first:
                q['first_capture']+=first[0];q['first_promotion']+=first[1];q['first_gives_check']+=first[2]
    finally:
        for f in files.values():f.close()
    assert n==a.rows and dict(phases)==m['quota_plan']['phase'] and dict(stm)==m['quota_plan']['stm']
    r={'status':'QUARANTINE_DESCRIPTIVE_ONLY','input_sha256':a.input_sha,'report_sha256':a.report_sha,'rows':n,'unique_source_offsets':len(starts),'exact_unique_network':len(exact),'exact_unique_fen4':len(fens),'unique_geometric_orbit':len(orbits),'phase':dict(phases),'stm':dict(stm),'quality_by_phase':dict(quality),'pv_error_examples_hash_only':pv_errors,'source_counts':dict(source_counts),'elapsed_seconds':round(time.monotonic()-t,3),'global_holdout_verified':False,'normalization_verified':False,'trainable_rows':0,'notes':'Source equality proves unchanged selection records, not original public source game history. FEN4 projection, geometric orbit and PV legality are descriptive, not proof of quality, external label calibration or strength.'}
    out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(json.dumps(r,sort_keys=True));return r
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--input-sha',required=True);p.add_argument('--report',required=True);p.add_argument('--report-sha',required=True);p.add_argument('--rows',required=True,type=int,choices=[140520]);p.add_argument('--source',required=True,action='append');p.add_argument('--output',required=True);check(p.parse_args())
