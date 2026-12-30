"""label error (own 200k-node search of the same net as yardstick) for positions whose search was cut while its result was changing (S) against the rest"""
import glob,statistics as st,sys
R={'S':[],'-':[]}
for f in glob.glob(sys.argv[1]+'/study-*.txt'):
    for l in open(f):
        x=l.rstrip('\n').split('|')
        if len(x)>=13: R[x[-1]].append((abs(int(x[2])-int(x[10])),x[11]=='t',abs(int(x[2]))))
n=sum(map(len,R.values()))
for k,v in R.items():
    if len(v)<5: print(k,len(v)); continue
    e=[min(a,400) for a,_,_ in v]; m=st.mean(e); s=st.stdev(e)/len(e)**.5; print({'S':'cut while changing','-':'other'}[k],f'{len(v)} = {100*len(v)/n:.1f} %  mean error {m:.1f} +- {1.96*s:.1f}  median {st.median(e):.0f}  best move tactical after deep search {100*st.mean(t for _,t,_ in v):.1f} %')
