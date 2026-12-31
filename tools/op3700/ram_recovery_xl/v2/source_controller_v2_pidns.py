"""Fresh EVAL-only controller, strict PID namespace extension; no engine on import."""
import os,pathlib
import source_controller_v2 as a
import teacherxl_checkpoint_contract as c
r=a.r
need=c.need
POLICY='SAME_BOOT_SAME_PID_NAMESPACE_EXIT_PROOF_V1'
ACK_SHA='9b49f6cff5b6a3d5c9869aa8ca43c6a3cafa546d221ff4bad0ed7b84366ce5d7'
LO,HI=0xf1000000,0xf1ffffff
old_ident=r.proc_identity;old_absent=r.group_absent
old_preflight=a.preflight;old_verify=a.verify_attempt;old_run=a.run_attempt;OldEngine=a.SourceEngine

def namespace(pid='self'):
    value=os.readlink(f'/proc/{pid}/ns/pid')
    need(value.startswith('pid:[') and value.endswith(']') and value[5:-1].isdigit(),'invalid PID namespace')
    return value

def boot():return pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()

def strict_ident(pid):
    before=namespace();first=old_ident(pid); child=namespace(pid);second=old_ident(pid)
    need(first==second and before==child==namespace() and first['boot_id']==boot(),'process identity/namespace changed or differs')
    need(type(first['start_ticks']) is int and first['start_ticks']>0 and first['pid']==pid,'invalid process identity');return dict(first,pid_ns=child)

def group_proof(pgid,expected_ns,expected_boot):
    need(expected_boot==boot() and expected_ns==namespace(),'old boot/PID namespace cannot prove group absence')
    need(old_absent(pgid) and namespace()==expected_ns and boot()==expected_boot and old_absent(pgid),'group presence or ambiguous absence')
    return True

def gid_plan(p):
    ids=p['reserved_gids'];need(type(p['gid']) is int and ids==list(range(p['gid'],p['gid']+17)) and all(type(x) is int and LO<=x<=HI for x in ids),'outside explicitly reserved 0xF1 range')

def preflight(m):
    need(m['namespace_policy']==POLICY,'missing namespace policy')
    need(a.bind(m['code']['namespace_adapter'])==pathlib.Path(__file__).resolve(),'namespace adapter identity mismatch')
    ack=a.bind(m['namespace_ack']);need(m['namespace_ack']['sha256']==ACK_SHA and any(x['sha256']==ACK_SHA for x in m['source_receipts']),'namespace authorization receipt missing')
    o=c.jread(ack);need(o['author']=='Cola968' and o['id']==8247946940 and '0xF1000000-0xF1FFFFFF: reserved for you' in o['body'],'namespace authorization mismatch')
    for plan in m['attempts']:gid_plan(plan)
    return old_preflight(m)

def exit_pins(lane,src):
    p=pathlib.Path(lane);s=pathlib.Path(src)
    i=c.jread(p/'SPAWN-IDENTITY.json');intent=c.jread(p/'SPAWN-INTENT.json');j=intent['controller'];start=c.jread(s/'START.json')['controller'];ex=c.jread(p/'EXIT.json')
    need(j==start and i['pid_ns']==j['pid_ns']==namespace() and i['boot_id']==j['boot_id']==intent['boot_id']==boot(),'spawn controller/child namespace or boot mismatch')
    need(i['pid']==i['pgid'] and i['pid']!=j['pid'] and 0<j['start_ticks']<=i['start_ticks'],'invalid ordered spawn identities')
    need(ex['exit']==0 and ex['group_empty'] is True,'unverified clean exit');group_proof(i['pgid'],i['pid_ns'],i['boot_id'])
    return dict(status=POLICY,boot_id=i['boot_id'],pid_ns=i['pid_ns'],controller=j,child=i,start_sha=c.sha(s/'START.json'),intent_sha=c.sha(p/'SPAWN-INTENT.json'),identity_sha=c.sha(p/'SPAWN-IDENTITY.json'),exit_sha=c.sha(p/'EXIT.json'))

class StrictEngine(OldEngine):
    def close(self):
        super().close()
        c.immutable(self.lane/'NAMESPACE-EXIT.json',exit_pins(self.lane,self.lane.parent))

def verify_attempt(src,plan,hit,prior_paths):
    gid_plan(plan); p=pathlib.Path(src);e=p/'engine';ns=c.jread(e/'NAMESPACE-EXIT.json');need(ns==exit_pins(e,p),'namespace exit receipt mismatch')
    if (p/'COMPLETE.json').exists():
        q=c.jread(p/'NAMESPACE-COMPLETE.json');need(q==dict(status=POLICY,complete_sha=c.sha(p/'COMPLETE.json'),namespace_exit_sha=c.sha(e/'NAMESPACE-EXIT.json'),hold_sha=c.sha(p/'HOLD.json')),'namespace complete receipt missing/mismatch')
    return old_verify(src,plan,hit,prior_paths)

def run_attempt(d,manifest_sha,plan,exe,net,hit,prior_paths,seconds,max_bytes,grant_sha):
    gid_plan(plan);out=old_run(d,manifest_sha,plan,exe,net,hit,prior_paths,seconds,max_bytes,grant_sha)
    p=pathlib.Path(d)/f"source-{plan['index']:03d}";e=p/'engine'
    c.immutable(p/'NAMESPACE-COMPLETE.json',dict(status=POLICY,complete_sha=c.sha(p/'COMPLETE.json'),namespace_exit_sha=c.sha(e/'NAMESPACE-EXIT.json'),hold_sha=c.sha(p/'HOLD.json')))
    q,_=verify_attempt(p,plan,hit,prior_paths);need(q==out['source_result'],'namespace complete readback');return out

def install():
    need(r.proc_identity is old_ident and a.SourceEngine is OldEngine,'unexpected prior adapter mutation')
    r.proc_identity=strict_ident;a.SourceEngine=StrictEngine;a.preflight=preflight;a.verify_attempt=verify_attempt;a.run_attempt=run_attempt

def main():install();a.main()
if __name__=='__main__':main()
