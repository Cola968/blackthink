"""Private single-writer job-register validator. Does not launch machines or change billing."""
import argparse, datetime as dt, json, pathlib, sys
ACTIVE={'starting','running','reported_running'}
PAUSED={'reserved','assigned','blocked','waiting_evidence'}
TERMINAL={'complete','failed','cancelled'}
STATUSES=ACTIVE|PAUSED|TERMINAL
KEYS={'id','task','owner','machine','priority','status','config','budget','budget_eur','data_gate','run_id','last_progress_utc','checkpoints','result_evidence','stop_evidence','private_only'}
def stamp(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def fail(m):raise ValueError(m)
def validate(d):
 if d.get('schema')!=1 or d.get('dispatcher')!='Ram Dotman' or not isinstance(d.get('revision'),int):fail('invalid schema, revision or dispatcher')
 ids=set();run_ids=set();occupied={}
 for j in d['jobs']:
  if not KEYS<=j.keys():fail('missing fields '+str(KEYS-j.keys()))
  if j['id'] in ids:fail('duplicate job ID '+j['id'])
  ids.add(j['id'])
  if j['status'] not in STATUSES or j['budget_eur']!=0 or j['private_only'] is not True:fail('invalid status, cost or privacy '+j['id'])
  stamp(j['last_progress_utc'])
  run=j['run_id']
  if run is not None:
   if not isinstance(run,str) or not run.strip():fail('invalid blank run/lease ID '+j['id'])
   if run in run_ids:fail('duplicate run/lease ID '+run)
   run_ids.add(run)
  if j['status'] in {'running','starting'} and run is None:fail('active job lacks run/lease ID '+j['id'])
  if j['status'] in ACTIVE:
   if j['machine'] in {'unassigned','unknown',''}:fail('active job has no assigned machine')
   if j['machine'] in occupied:fail('machine already reserved by '+occupied[j['machine']])
   occupied[j['machine']]=j['id']
  if j['status'] in TERMINAL and (not isinstance(j['stop_evidence'],str) or not j['stop_evidence'].strip()):fail('terminal job lacks stop evidence '+j['id'])
  if j.get('requires_training_release') and j['status'] in ACTIVE and j.get('training_release') is not True:fail('training gate not passed '+j['id'])
  if j.get('requires_transfer_approval') and j['status'] in ACTIVE and j.get('transfer_approved') is not True:fail('transfer not authorized '+j['id'])
 return occupied
def check_start(d,job_id,availability_receipt):
 occupied=validate(d);j=next((x for x in d['jobs'] if x['id']==job_id),None)
 if not j:fail('unknown job')
 if j['status'] not in {'reserved','assigned'}:fail('not startable from '+j['status'])
 if not availability_receipt or not availability_receipt.strip():fail('actual free-machine receipt required')
 if j['machine'] in occupied or j['machine'] in {'unassigned','unknown',''}:fail('machine occupied or unassigned')
 if j.get('requires_training_release') and j.get('training_release') is not True:fail('training gate not passed')
 if j.get('requires_transfer_approval') and j.get('transfer_approved') is not True:fail('transfer not authorized')
 if not j['config'] or not j['budget']:fail('missing reproducible configuration or budget')
 return {'job_id':job_id,'machine':j['machine'],'status':'eligible_to_record_starting_lease_ONLY','availability_receipt':availability_receipt}
def audit_transition(old,new):
 validate(old);validate(new)
 if new['revision']!=old['revision']+1:fail('stale or nonsequential revision')
 before={x['id']:x for x in old['jobs']};after={x['id']:x for x in new['jobs']}
 if not before.keys()<=after.keys():fail('job history removed')
 for k,p in before.items():
  q=after[k]
  if p['status'] in ACTIVE:
   if q['machine']!=p['machine'] or q['owner']!=p['owner'] or q['run_id']!=p['run_id'] and p['run_id'] is not None:fail('active job identity changed; record stop first '+k)
   if q['status'] not in ACTIVE|TERMINAL:fail('active job lost reservation without stop '+k)
   # The planned experiment is immutable once leased; append actual runtime details to result_evidence/checkpoints instead.
   for field in ('task','config','budget','budget_eur','data_gate','private_only','requires_training_release','training_release','requires_transfer_approval','transfer_approved'):
    if q.get(field)!=p.get(field):fail('active job plan edited; stop and issue new ID: '+k+' '+field)
  if p['status'] in TERMINAL and q['status']!=p['status']:fail('terminal job cannot restart; use a new ID '+k)
  if stamp(q['last_progress_utc'])<stamp(p['last_progress_utc']):fail('progress timestamp reversed '+k)
 return True
def stale(d,minutes=45,now=None):
 validate(d);now=now or dt.datetime.now(dt.timezone.utc)
 return [{'job_id':j['id'],'machine':j['machine'],'last_progress_utc':j['last_progress_utc'],'action':'CHECK actual stop/run evidence, never automatic reassign'} for j in d['jobs'] if j['status'] in ACTIVE and now-stamp(j['last_progress_utc'])>dt.timedelta(minutes=minutes)]
def main():
 p=argparse.ArgumentParser();p.add_argument('registry',type=pathlib.Path);p.add_argument('--check-start');p.add_argument('--receipt');p.add_argument('--previous',type=pathlib.Path);args=p.parse_args()
 d=json.loads(args.registry.read_text());occ=validate(d)
 if args.previous:audit_transition(json.loads(args.previous.read_text()),d)
 if args.check_start:print(json.dumps(check_start(d,args.check_start,args.receipt)))
 else:print(json.dumps({'revision':d['revision'],'active_machine_reservations':occ,'stale_needs_verification':stale(d)},indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,KeyError,TypeError) as e:print('FAIL CLOSED:',e,file=sys.stderr);sys.exit(2)
