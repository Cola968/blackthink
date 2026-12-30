import json,subprocess,sys,collections
from pathlib import Path
D=Path(__file__).parent;cases=json.loads((D/'cases.json').read_text())
def get(exe):
 cmd=''.join(f"position fen {x['fen']}\nsee {x['move']}\n" for x in cases)+'quit\n'
 r=subprocess.run([exe],input=cmd,text=True,capture_output=True,timeout=60,check=True)
 vals=[int(s.split()[-1]) for s in r.stdout.splitlines() if s.startswith('info string see ')]
 assert len(vals)==len(cases),(len(vals),len(cases));return vals
old=get(sys.argv[1]);new=get(sys.argv[2]) if len(sys.argv)>2 else None
report={'old_trigger_mismatches':sum(x['trigger'] and v!=x['expected'] for x,v in zip(cases,old)),'exact325_old':old[0],'exact325_ref':cases[0]['expected'],'cases':len(cases),'trigger_cases':sum(x['trigger'] for x in cases)}
if new is not None:
 report.update(new_trigger_mismatches=sum(x['trigger'] and v!=x['expected'] for x,v in zip(cases,new)),nontrigger_changes=sum(not x['trigger'] and v!=w for x,v,w in zip(cases,old,new)),exact325_new=new[0])
 (D/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
 assert report['new_trigger_mismatches']==0 and report['nontrigger_changes']==0
else:(D/'original-failure.json').write_text(json.dumps(report,indent=2)+'\n');assert old[0]==-20000 and cases[0]['expected']==-400
print(report)
