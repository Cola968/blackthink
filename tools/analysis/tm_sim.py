"""Pure arithmetic simulation of clock use under each engine's soft-time rule (no engine, no randomness): per move spend = soft_stop(t), t += inc - spend.
Blackthink RC1: base=t/30+0.75*inc, stop at base/2 (+overhead ignored). Fable v14: soft=t/26+0.85*inc, stop at soft (scale factors 1.0). Reports spend after N moves.
This models the *budget rule only*; real spend varies with iteration granularity, node-share and stability scaling."""
def sim(rule,T=10.0,inc=0.1,moves=80):
    t=T;tot=0;row=[]
    for m in range(1,moves+1):
        s=min(rule(t,inc),t*0.9);t=t-s+inc;tot+=s
        if m in(1,20,40,80):row.append((m,round(s*1000),round(t,2)))
    return round(tot,1),row
bt=lambda t,i:(t/30+0.75*i)/2
bt100=lambda t,i:(t/30+0.75*i)
fa=lambda t,i:(t/26+0.85*i)
for n,r in(('Blackthink RC1 (stop at 50% of soft)',bt),('Blackthink TMStopPct=100',bt100),('Fable v14 soft rule',fa)):
    for T,inc in((10,.1),(3,.03)):
        print(n,f'{T}+{inc}',sim(r,T,inc))
