import json,pathlib,subprocess
p=pathlib.Path('.').resolve();net=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';data=json.loads((p/'FIXTURES.json').read_text())['fens'];rows=[]
for phase in ('opening','mid','end'):
 for f in [z for z in data if z['phase']==phase][12:20]:
  def r(bin):
   x=subprocess.run([str(bin),str(net),'200000','0','0',f['fen']],capture_output=True,text=True,check=True,timeout=60).stdout.splitlines();z=next(l for l in x if l.startswith('RESULT')).split('\t');assert z[1]=='200000' and z[7]=='0';return z[:5]+z[7:],x
  a,_=r(p/'../speed-lazy/build/base_driver');b,l=r(p/'probe-driver');assert a==b
  c=list(map(int,next(z for z in l if z.startswith('COUNTS')).split('\t')[1:]));assert c[4]<=c[3]<=c[2]<=c[0] and c[4]<=c[1];rows.append({'id':f['id'],'phase':phase,'nodes':200000,'qnodes':c[0],'exists_probes':c[1],'tactical_generated':c[2],'tactical_positive':c[3],'redundant_prior_exists':c[4],'noncheck_terminal':c[5],'parity':True})
report={'scope':'24 actual Gen13 fixed-node technical cost screen only, no algorithm or timing change','rows':rows,'totals':{k:sum(r[k]for r in rows)for k in('nodes','qnodes','exists_probes','tactical_generated','tactical_positive','redundant_prior_exists','noncheck_terminal')}};t=report['totals'];report['redundant_share_of_exists']=t['redundant_prior_exists']/t['exists_probes'];report['redundant_share_of_search_nodes']=t['redundant_prior_exists']/t['nodes'];(p/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items()if k!='rows'})
