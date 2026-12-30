"""Pure synthetic final-only union tests, no filesystem/engine/DB operations."""
import copy,hashlib,io,struct,numpy as np
import build_g4_final_delivery_union_stream as u
def reject(fn):
 try:fn()
 except (ValueError,AssertionError):return
 raise AssertionError('unsafe terminal/union accepted')
def run():
 ts='a'*64;rs='b'*64;entry={'wave':206,'receipt_sha':rs,'archive':'/mock/archive.zip::'+'c'*64}
 state={'status':'DEADLINE_COMPLETE','controller':'CLAIMSAFE_V2','variant':'RAM72_MID_V1','next_wave':207,'totals':{'10000':3050338,'20000':1738939}}
 proof={'status':'ROOT_PINNED_MID_CLEAN_TERMINAL_NO_TRAINING','terminal_sha256':ts,'next_wave':207,'last_verified_wave':206,'last_verified_receipt_sha':rs,'controller_exit_verified':True,'no_active_workers':True,'all_completed_waves_archived':True}
 assert u.terminal_contract(state,ts,proof,[entry])=={'10000':3,'20000':4}
 for k,v in [('status','WAVE_RUNNING'),('variant','RAM72_MID_V5_NOREUSE'),('next_wave',208),('no_active_workers',False),('totals',{'10000':1,'20000':2})]:reject(lambda k=k,v=v:u.terminal_contract(dict(state,**{k:v}),ts,proof,[entry]))
 for k,v in [('terminal_sha256','x'*64),('controller_exit_verified',False),('no_active_workers',False),('all_completed_waves_archived',False),('last_verified_receipt_sha','x'*64)]:reject(lambda k=k,v=v:u.terminal_contract(state,ts,dict(proof,**{k:v}),[entry]))
 reject(lambda:u.terminal_contract(state,ts,{},[entry]));reject(lambda:u.terminal_contract(state,ts,proof,[]));reject(lambda:u.terminal_contract(state,ts,proof,[dict(entry,wave=207)]))
 names=['QUARANTINE-train-n10000-mid.btd','QUARANTINE-train-n20000-end.btd'];workers=[{'path':f'worker-{i}','budget':10000 if i<2 else 20000}for i in range(3)]
 r=dict(schema='RAM72_CLAIMSAFE_VERIFIED_V2',status='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY',mid_binding={'variant':'RAM72_MID_V1'},gate_sha256='d'*64,budgets={'10000':3,'20000':4},counts={names[0]:3,names[1]:4},files={names[0]:{'rows':3,'sha256':'e'*64},names[1]:{'rows':4,'sha256':'f'*64}},workers=workers)
 fm={'verified/verified.json':rs,**{'verified/'+n:x['sha256']for n,x in r['files'].items()}}
 for w in workers:
  for n in ('receipt.json','all-trajectories.jsonl','attempts.jsonl'):fm[w['path']+'/'+n]='0'*64
  fm[w['path']+'.log']='0'*64
 m=dict(status='ARCHIVED_VERIFIED_MID_QUARANTINE_ONLY',verified_receipt_sha=rs,wave=206,mid_binding=r['mid_binding'],gate_sha=r['gate_sha256'],budget_counts=r['budgets'],phase_role_counts=r['counts'],files_sha256=fm)
 raw=b'{"verified":"synthetic"}';hraw=hashlib.sha256(raw).hexdigest();u.archived_receipt_pin(raw,hraw);reject(lambda:u.archived_receipt_pin(raw+b'x',hraw));reject(lambda:u.archived_receipt_pin(raw,'d'*64))
 marker=u.final_marker();assert marker['status']=='KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING'and marker['final_delivery_only']is True and 'residual_scope'not in marker
 inventory=list(fm)+['archive-manifest.json'];assert dict(u.wave_metadata(entry,r,m,inventory))=={'10000':3,'20000':4}
 reject(lambda:u.wave_metadata(entry,r,dict(m,verified_receipt_sha='x'*64),inventory));reject(lambda:u.wave_metadata(entry,r,m,inventory[:-1]));reject(lambda:u.wave_metadata(entry,dict(r,budgets={'10000':4,'20000':3}),m,inventory));reject(lambda:u.wave_metadata(entry,r,dict(m,files_sha256={k:v for k,v in fm.items()if k!='worker-0.log'}),inventory))
 n=750000;reserve=3*1024**3+max(64*1024**2,n*60);assert u.derivative_reserve(n)==reserve and u.required_free(n,230000000)==reserve+230000000+1024**2;u.before_guard(reserve+230000000+1024**2,n,230000000);reject(lambda:u.before_guard(reserve+230000000+1024**2-1,n,230000000));u.after_guard(reserve,n);reject(lambda:u.after_guard(reserve-1,n))
 n=2500000;assert u.derivative_reserve(n)==3*1024**3+150000000
 a=np.array([0,2,4,8,11,2**64-1],dtype='<u8');b=np.array([1,2,3,4,7,8,10,2**64-1],dtype='<u8');c=np.array([0,3,6,8,9,10],dtype='<u8')
 expected=np.unique(np.concatenate([a,b,c]));h=hashlib.sha256(expected.tobytes()).hexdigest()
 for size in (1,2,3,4,17):
  z=list(u.chunks([a,b,c],size));assert np.array_equal(np.concatenate(z),expected)
  f=io.BytesIO();assert u.stream([a,b,c],size,f)==(len(expected),h)and f.getvalue()==expected.tobytes()
 reject(lambda:u.ordered(a,len(a)-1));reject(lambda:u.ordered(np.array([1,1],dtype='<u8'),2));reject(lambda:u.ordered(np.array([2,1],dtype='<u8'),2));reject(lambda:u.pin('a'*64,'b'*64));u.member(expected,a)
 def k(sq):return u.canonical25(struct.pack('<Q16sB',(1<<0)|(1<<sq),bytes([0xb5])+bytes(15),0))
 keys=sorted([k(63),k(62)]);lines=[x.hex()+'\n'for x in keys];assert len(u.hex_digest_lines(lines,2))==2;reject(lambda:u.hex_digest_lines(lines[::-1],2))
 print('PASS clean terminal proof/contiguous index/budget totals; legacy archive receipt actual bytes mutation/mandatory inventory errors; final-only incompatible prospective marker; final derivative reserve preflight/late failure; exact streaming merge and canonical source validation')
if __name__=='__main__':run()
