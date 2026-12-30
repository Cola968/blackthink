"""paired: hard 5000-node limit against a soft limit (last iteration finished); yardstick = 200k nodes, same net, empty hash each"""
import glob,statistics as st,sys
d=[];n=[];h=[];s=[];st_=0; big=0
for f in glob.glob(sys.argv[1]+'/study-*.txt'):
    for l in open(f):
        x=l.rstrip('\n').split('|')
        if len(x)<16: continue
        y=int(x[10]); a=min(abs(int(x[7])-y),400); b=min(abs(int(x[13])-y),400); h.append(a); s.append(b); d.append(b-a); n.append(int(x[14])); st_+=x[15]=='S'
m=st.mean(d); e=1.96*st.stdev(d)/len(d)**.5
print(f'{len(d)} positions; mean nodes soft {st.mean(n):.0f} (hard 5000); error hard {st.mean(h):.1f} soft {st.mean(s):.1f}; difference soft-hard {m:+.2f} +- {e:.2f}; still cut {100*st_/len(d):.1f} %')
