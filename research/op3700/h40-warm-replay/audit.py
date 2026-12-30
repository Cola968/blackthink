"""Independent historical logged field replay audit; no engine calls."""
import collections,json,pathlib,re,statistics,time
import chess
from verify_night_selfplay import orbit,sha
D=pathlib.Path('blackthink-audit/ram72/night/g4-h40-warm-replay-20261230');F=D/'freeze';R=D/'run';O=D/'audit';PRE=D.parent/'g4-h40-depth-stability-20261230'
def ck(v,m):
 if not v:raise RuntimeError(m)
def jd(p):return json.loads(p.read_bytes())
def raw_segments(p):
 marker=None;lines=[]
 for l in p.open():
  l=l.rstrip('\n')
  if l.startswith('@@ game ')or l.startswith('@@ query '):
   if marker is not None:yield marker,lines
   marker=l.split()[1:];lines=[]
  elif marker is not None:lines.append(l)
 if marker is not None:yield marker,lines
def main():
 t=time.monotonic();ck(not O.exists(),'audit fresh');rows=jd(F/'manifest.json');keys=set();errors=[];tot=0;plus=0;queries=0;matches=collections.Counter();res=collections.defaultdict(dict);first_mismatch={};files={};ledger_nodes=0;wd=0;cold16=0
 def key(b):keys.add(orbit(b).hex())
 def replay(h):
  b=chess.Board();key(b)
  for u in h:b.push(b.parse_uci(u));key(b)
  return b
 for r in rows:replay(r['full_history'])
 for cpu in (4,5):
  p=R/f'worker-{cpu}.jsonl';q=R/f'worker-{cpu}.raw'
  files[p.name]=sha(p);files[q.name]=sha(q);ledger={};summ={}
  for l in p.open():
   x=json.loads(l)
   if x['event']=='terminal':ledger_nodes+=x['nodes']
   elif x['event']=='row':summ[x['index']]=x
   else:
    k=(x['index'],x['step'],'warm64')if x['event']=='warm'else(x['index'],rows[x['index']]['selected_search_index'],x['mode'])
    ck(k not in ledger,'duplicate ledger');ledger[k]=x
  game=None;step=-1
  for marker,lines in raw_segments(q):
   try:
    tag=marker[0];i=int(marker[1]);r=rows[i];mode=marker[3]
    if tag=='game':
     ck(int(marker[2])==r['gid']and i%2==cpu-4,'game marker')
     ck(lines[0]=='>> uci'and 'uciok'in lines and 'info string EvalFile loaded: hidden 768'in lines and lines[-1]=='readyok','engine setup')
     commands=[l for l in lines if l.startswith('>> ')]
     if mode=='warm64':
      ck(len(commands)==5 and commands[1].startswith('>> setoption name EvalFile value ')and commands[2]=='>> setoption name Hash value 64'and commands[3:] == ['>> ucinewgame','>> isready'],'historical setup exact')
     else:
      ck('>> ucinewgame'not in commands and '>> setoption name Clear Hash'not in commands and ('>> setoption name Hash value 64'in commands)==(mode=='cold64'),'cold setup')
     game=(i,mode);step=-1;continue
    j=int(marker[2]);ck(tag=='query'and game==(i,mode),'query marker order')
    if mode=='warm64':
     ck(j==step+1,'historical chronological order');step=j
     hist=r['original_prefix']+[q['uci']for q in r['original_queries'][:j]]
    else:ck(j==r['selected_search_index']and step==-1,'cold selected position');step=j;hist=r['history']
    b=replay(hist);pos='>> position startpos moves '+' '.join(hist);budget=r['budget']
    if mode=='warm64':ck(lines[:2]==[pos,'>> go nodes '+str(budget)],'historical exact UCI query')
    else:
     ck(lines[:6]==['>> ucinewgame','>> setoption name Clear Hash',pos,'>> d','>> eval','>> isready'],'cold reset/query')
     fen=[l.removeprefix('info string fen ')for l in lines if l.startswith('info string fen ')];st=[re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',l)for l in lines];st=[x for x in st if x]
     ck(len(fen)==1 and fen[0]in(b.fen(),b.fen(en_passant='fen'))and len(st)==1 and int(st[0].group(1))==r['static_cp'],'cold static FEN')
    parsed=[];pvc=0
    for l in lines:
     if l.startswith('info depth ')and ' pv 'in l:
      z=l.split();v=b.copy();pv=z[z.index('pv')+1:]
      for u in pv:v.push(v.parse_uci(u));key(v)
      pvc+=1
      if 'seldepth'in z:parsed.append(dict(depth=int(z[2]),kind=z[z.index('score')+1],score=int(z[z.index('score')+2]),nodes=int(z[z.index('nodes')+1]),pv=pv))
    tele=[l for l in lines if l.startswith('info string ram72 nodes ')];ck(len(tele)==1,'native telemetry');f=dict(zip(tele[0].split()[3::2],tele[0].split()[4::2]));n=int(f['nodes']);tot+=n;queries+=1
    best=[l for l in lines if l.startswith('bestmove ')];ck(len(best)==1 and lines.count('>> go nodes '+str(budget))==1,'one go/bestmove')
    mv=b.parse_uci(best[0].split()[1]);v=b.copy();v.push(mv);key(v)
    d1=[z['nodes']for z in parsed if z['depth']==1];ck(len(d1)==1 and 0<d1[0]<=budget and d1[0]<=n<=budget+1 and (d1[0]<budget or n==budget),'node cap')
    plus+=n==budget+1;z=parsed[-1];aligned=f['completed']==f['played']and z['pv'][0]==mv.uci()
    ck(f['hidden']=='768' and f['played']==mv.uci() and int(f['depth'])==z['depth']and (z['kind']!='cp'or int(f['score'])==z['score']),'raw score/depth')
    x=ledger.pop((i,j,mode));ck(x['gid']==r['gid'] and x['nodes']==n and x['complete']==parsed and x['d1']==d1[0]and x['score']==z['score'] and x['kind']==z['kind'] and x['depth']==z['depth']and x['played']==mv.uci() and x['completed']==f['completed']and x['reported_score']==int(f['score']) and x['aligned']==aligned and x['pv_count']==pvc,'raw ledger exact')
    if mode=='warm64':
     old=r['original_queries'][j];fields=dict(uci=mv.uci(),cp=int(f['score'])if abs(int(f['score']))<31999 else None,nodes=n,completed_depth=z['depth'],aligned=aligned);dif=[k for k in fields if fields[k]!=old[k]]
     ck(x['differences']==dif and x['fields_match']==(not dif),'historical logged field parity')
     if dif and i not in first_mismatch:first_mismatch[i]=j
     matches.update(k for k in fields if k not in dif);matches['all_fields_exact']+=not dif;wd+=1
     if j==r['selected_search_index']:res[i]['warm64']=x
    else:
     if mode=='cold16':
      old=r['cold16_prior'];ck(all(x[k]==old[k]for k in('nodes','budget','depth','kind','score','reported_score','completed','played','aligned','pv_count','d1','exact','valid_budget','static_cp','complete')),'cold16 prior exact');cold16+=1
     res[i][mode]=x
   except Exception as e:errors.append(str((q.name,marker,repr(e))))
  if ledger:errors.append(f'{p.name} {len(ledger)} unpaired')
  for i,s in summ.items():
   ck(s['first_mismatch']==first_mismatch.get(i)and s['full_parity']==(i not in first_mismatch),'sequence parity')
   ck(s['arms'].keys()==res[i].keys()and all(s['arms'][m]['played']==res[i][m]['played']and s['arms'][m]['score']==res[i][m]['score'] for m in res[i]),'selected arms summary')
 oldkeys=set((PRE/'audit/eval-only-orbits.hex').read_text().splitlines());runner=set()
 for p in R.glob('*.hex'):runner.update(p.read_text().splitlines())
 if not runner<=keys:errors.append('runner keys not contained')
 tr=jd(R/'terminal.json');ck(tr['codes']==[0,0]and tr['failure']is None,'terminal code')
 for f,h in tr['files'].items():ck(sha(R/f)==h,'terminal hash')
 result=jd(R/'result.json');ck(result['actual_native_nodes']==tot==ledger_nodes and result['queries']==queries==810 and wd==778 and result['historical_field_match_counts']==dict(matches)and result['full_sequence_parity']==16-len(first_mismatch)and result['cold16_prev_exact']==cold16==16,'result/match parity')
 def usable(q):return q['kind']=='cp'and q['aligned']and q['valid_budget']
 def subset(indices):
  errs=collections.defaultdict(list);a=[];b=[];c=[]
  for i in indices:
   r=rows[i];ref=r['reference200k'];x=res[i]
   if usable(ref):
    for m,q in x.items():
     if usable(q):errs[m].append(abs(q['score']-ref['score']))
    errs['stored_old'].append(abs(r['old_cp']-ref['score']))
    if all(usable(q)for q in x.values()):
     w,h,s=[abs(x[m]['score']-ref['score'])for m in ('warm64','cold64','cold16')];a.append(h-w);b.append(s-h);c.append(abs(r['old_cp']-ref['score'])-w)
  avg=lambda xs:statistics.mean(xs)if xs else None
  return dict(roots=len(indices),mae={m:dict(n=len(v),mean=avg(v))for m,v in errs.items()},paired_all_three_numeric_n=len(a),cold64_minus_warm64_abs_error_mean=avg(a),cold16_minus_cold64_abs_error_mean=avg(b),stored_old_minus_warm64_abs_error_mean=avg(c))
 exact=[i for i in range(16)if i not in first_mismatch];subsets=dict(exact_context=subset(exact),mismatched_context=subset([i for i in range(16)if i in first_mismatch]),all_descriptive=subset(list(range(16))))
 for s,x in subsets.items():
  y=result['subsets'][s]
  for k in ('roots','paired_all_three_numeric_n','cold64_minus_warm64_abs_error_mean','cold16_minus_cold64_abs_error_mean','stored_old_minus_warm64_abs_error_mean'):ck(x[k]==y[k],'result mean parity')
  for m,v in x['mae'].items():ck(v['n']==y['mae'][m]['n']and v['mean']==y['mae'][m]['mean'],'result MAE parity')
 O.mkdir();fp=O/'replay-eval-only-orbits.hex';fp.write_text(''.join(sorted(x+'\n'for x in keys)));up=O/'combined-depth-and-warm-eval-only-orbits.hex';up.write_text(''.join(sorted(x+'\n'for x in keys|oldkeys)))
 out=dict(status='COMPLETE_CLEAN_EVAL_ONLY'if not errors else'INVALID_SALVAGE_ONLY',queries=queries,historical_queries=wd,native_nodes=tot,ledger_nodes=ledger_nodes,conditional_plus_one=plus,historical_field_matches=dict(matches),full_sequence_parity=16-len(first_mismatch),first_mismatch=first_mismatch,cold16_exact=cold16,subsets=subsets,replay_keys=len(keys),new_keys_vs_depth=len(keys-oldkeys),replay_keys_sha=sha(fp),combined_eval_keys=len(keys|oldkeys),combined_keys_sha=sha(up),whole_source_gid_sha=sha(PRE/'freeze/eval-only-source-gids.txt'),raw_files=files,result_sha=sha(R/'result.json'),terminal_sha=sha(R/'terminal.json'),errors=errors[:30],error_count=len(errors),wall_seconds=time.monotonic()-t)
 (O/'receipt.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps(out,sort_keys=True));ck(not errors,'audit errors')
if __name__=='__main__':main()

