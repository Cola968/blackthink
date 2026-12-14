import sys,json,collections,random,math
ANCHOR={'Weiss 1.0':(2896,17),'Weiss 1.3':(3138,15),'Stash 27.0':(3049,16),'Stockfish 11':(3564,15)}
rows=[json.loads(l)for p in sys.argv[1:]for l in open(p) if l.strip()];groups=collections.defaultdict(list)
for r in rows:groups[r['opponent']].append(r)
for nm,g in sorted(groups.items()):
 c=collections.Counter(r['score']for r in g);n=sum(c[k]for k in (0,.5,1));s=c[1]+.5*c[.5];p=s/n if n else None;perf=ANCHOR[nm][0]+400*math.log10(p/(1-p)) if nm in ANCHOR and p is not None and 0<p<1 else None;print(nm,n,'WDL',c[1],c[.5],c[0],'points',s,'score%',round(100*p,2)if p is not None else None,'perf',round(perf)if perf is not None else None,'reasons',dict(collections.Counter(r['reason'] for r in g)))
# Pooled logistic expected-score fit, not a BayesElo reproduction. Exclude an anchor with no current rating, Laser.
valid=[r for r in rows if r['opponent'] in ANCHOR and r['score'] is not None]
# only complete color pairs
pairs=collections.defaultdict(list)
for r in valid:pairs[(r['opponent'],r['opening'])].append(r)
pairs={k:v for k,v in pairs.items() if len(v)==2 and len({r['candidate_color']for r in v})==2}
valid=[r for v in pairs.values()for r in v]
def fit(rs,refs):
 if not rs:return float('nan')
 score=sum(s for _,s in rs)
 lo,hi=1000.,5000.
 for _ in range(50):
  mid=(lo+hi)/2;pred=sum(1/(1+10**((refs[nm]-mid)/400))for nm,_ in rs)
  if pred<score:lo=mid
  else:hi=mid
 return (lo+hi)/2
ref={k:v[0]for k,v in ANCHOR.items()};rs=[(r['opponent'],r['score'])for r in valid];point=fit(rs,ref);rng=random.Random(135);byopen=collections.defaultdict(list)
for r in valid:byopen[r['opening']].append((r['opponent'],r['score']))
ids=list(byopen);boot=[]
for i in range(10000):
 if not ids:break
 sample=[r for j in rng.choices(ids,k=len(ids))for r in byopen[j]];refs={k:rng.gauss(v[0],v[1]/1.96)for k,v in ANCHOR.items()};boot.append(fit(sample,refs))
boot.sort();out={'point':point,'sample_ci95':[boot[250],boot[9749]] if len(boot)==10000 else [],'rated_games':len(valid),'total_games':len(rows),'unscored':sum(r['score']is None for r in rows),'time_losses':[(r['opponent'],r['candidate_color'],r['score'],r['reason'])for r in rows if r['reason']in ('time','timeout','illegal','crash')],'anchors':ANCHOR,'moves':sum(len(r['elapsed'])for r in rows),'min_remaining_ms':min((x[2]for r in rows for x in r['elapsed']),default=None)};print(json.dumps(out))
