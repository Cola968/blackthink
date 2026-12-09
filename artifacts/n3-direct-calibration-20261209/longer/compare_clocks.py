"""Matched two-clock difference, resampling opening blocks jointly across all opponents."""
import collections,json,math,random,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent/'tools'))
try:import calibrate
except ImportError:
 sys.path.insert(0,str(pathlib.Path(__file__).parent.parent));import calibrate

def load(p,r):
 p=pathlib.Path(p);m=json.loads((p/'manifest.json').read_text());g=[json.loads(l) for l in (p/'games.jsonl').read_text().splitlines()];groups,f=calibrate.prepare(g,r,m);return m,g,groups['V11-N3'],f

def run(short,long,ratings_file):
 r=json.loads(pathlib.Path(ratings_file).read_text());ratings={x['id']:x['rating'] for x in r};a,ga,sa,fa=load(short,r);b,gb,sb,fb=load(long,r)
 for k in ('hash','pairs','concurrency','opening_sha256','versions','opponents','runner_sha256','game_loop_sha256'):assert a[k]==b[k],k
 order=sorted(sa);assert order==sorted(sb)
 ia={(g['opponent'],g['pair'],g['blackthink_white']):g['opening'] for g in ga};ib={(g['opponent'],g['pair'],g['blackthink_white']):g['opening'] for g in gb};assert ia==ib
 n=a['pairs'];rng=random.Random(20261209);diff=[]
 for _ in range(10000):
  idx=rng.choices(range(n),k=n);rr={x['id']:rng.gauss(x['rating'],x['error']/1.96) for x in r};x={o:[sa[o][i] for i in idx] for o in order};y={o:[sb[o][i] for i in idx] for o in order};diff.append(calibrate.estimate(y,rr)-calibrate.estimate(x,rr))
 diff.sort();print(f"Clock change {a['tc']} -> {b['tc']}: {calibrate.estimate(sb,ratings)-calibrate.estimate(sa,ratings):+.1f} Elo (matched 95% CI [{diff[250]:+.1f}, {diff[9749]:+.1f}])")
 print('Same engine/network, reference source builds, opening blocks and concurrency. The difference is not a new engine strength gain.')
if __name__=='__main__':run(*sys.argv[1:])
