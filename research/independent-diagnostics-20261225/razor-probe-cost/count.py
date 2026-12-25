import json,pathlib,subprocess
p=pathlib.Path('.').resolve();net=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';data=json.loads((p/'FIXTURES.json').read_text())['fens'];rows=[]
for phase in ('opening','mid','end'):
 for f in [z for z in data if z['phase']==phase][12:20]:
  def r(bin):
   x=subprocess.run([str(bin),str(net),'200000','0','0',f['fen']],capture_output=True,text=True,check=True,timeout=60).stdout.splitlines();z=next(l for l in x if l.startswith('RESULT')).split('\t');assert z[1]=='200000' and z[7]=='0';return z[:5]+z[7:],x
  a,_=r(p/'../speed-lazy/build/base_driver');b,l=r(p/'probe-driver');assert a==b
  c=list(map(int,next(z for z in l if z.startswith('COUNTS')).split('\t')[1:]));assert c[3]<=c[2] and c[4]<=c[3];rows.append({'id':f['id'],'phase':phase,'nodes':200000,'tt_probes':c[0],'q_probes':c[1],'razor_calls':c[2],'razor_q_probes':c[3],'razor_q_hits':c[4],'parity':True})
report={'scope':'24 technical position cost screen; counter-only, no search algorithm change or timing claim','rows':rows,'totals':{k:sum(r[k] for r in rows) for k in ('nodes','tt_probes','q_probes','razor_calls','razor_q_probes','razor_q_hits')}};t=report['totals'];report['avoided_probe_share']=t['razor_q_probes']/t['tt_probes'];report['optimistic_profile_cpu_fraction']=report['avoided_probe_share']*.2976;(p/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='rows'})
