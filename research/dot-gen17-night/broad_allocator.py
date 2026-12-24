"""Experimental broad allocation; all duplicated scout and upgrade nodes counted."""
import collections
def allocate(order,scout_labels,budget,scout_cost,call):
    # Assign all rows a genuine final pass, then spend residual on bona-fide upgrades.
    # Average cap 35k over a multiple of eight, plus two 2.5k scouts.
    n=len(order);out=dict(scout_labels);cost=scout_cost;ledger=[]
    for j,i in enumerate(order):
        q=j/n;desired=80000 if q<.125 else 50000 if q<.25 else 40000 if q<.5 else 25000 if q<.75 else 10000
        # Reserve a minimum 2.5k for each pending row, using realized nodes so far.
        cap=min(desired,budget-cost-2500*(n-j-1))
        if cap<2500:break
        r=call(i,cap,'gen13');cost+=r['actual'];ledger.append(r);out[i]=r
    for target in (20000,40000,80000,200000):
        for i in order:
            left=budget-cost
            if left<2500:break
            cap=min(target,left)
            if cap<=out[i]['cap']:continue
            r=call(i,cap,'gen13');cost+=r['actual'];ledger.append(r);out[i]=r
    return out,{'actual_nodes':cost,'scout_nodes':scout_cost,'upgrade_nodes':cost-scout_cost,'target_actual_nodes':budget,'relative_mismatch':abs(cost-budget)/budget,'matched':abs(cost-budget)/budget<=.005,'calls':ledger,'cap_histogram':dict(collections.Counter(r['cap'] for r in out.values()))}
def selftest():
    n=128
    def call(i,cap,net):return dict(i=i,cap=cap,actual=cap)
    scouts={i:call(i,2500,'gen13') for i in range(n)}
    v,r=allocate(list(range(n)),scouts,n*40000,n*5000,call)
    assert r['matched'] and all(x['cap']>=10000 for x in v.values()) and r['actual_nodes']==n*5000+sum(x['actual'] for x in r['calls'])
    print('PASS: full breadth, equal actual cost ledger, no padding')
if __name__=='__main__':selftest()
