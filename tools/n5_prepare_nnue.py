"""Read-only preflight for Claude. Prints a plan, never launches a trainer."""
from n5_recovery import work, net, exe, verify, hashlib, json
from collections import Counter

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def prepare(full=False):
    verify()
    clean=work/'blackthink-n4-fast-v5-2026-12-09/d2clean-v1'
    pack=clean/'pack'
    manifest=pack/'manifest.json'
    gate=json.loads((clean/'quality-gate.json').read_text())
    expected='479e428cec044c1806ecf80a2baf74d80b6806af720ac8f1bfb78559738a0f2b'
    if not gate['qc_passed'] or sha(manifest)!=expected or gate['pack_manifest_sha256']!=expected:
        raise ValueError('d2clean quality or identity')
    counts=Counter()
    for part in json.loads(manifest.read_text())['files']:
        p=pack/part['file']
        if not p.is_file() or (full and sha(p)!=part['sha256']):
            raise ValueError(p)
        counts[part['split']]+=part['rows']
    if counts!=dict(train=22500158,validation=2507889):
        raise ValueError(counts)
    ck=net.parent/'runs/wdl-15/best.pt'
    if sha(ck)!='5bd67ee5a04ddf5a7dbbd350f21d033d0f3a23e035b7c9be6cd605d56f510641':
        raise ValueError('checkpoint')
    plan=json.loads((net.parent/'plan.json').read_text())
    args=next(x['argv'] for x in plan['arms'] if x['name']=='wdl-15')
    trainer=work/'blackthink-n4-rapid-iteration/tools/nnue_train.py'
    if (plan['trainer_sha256']!='1473b7a75339c770ec8dabcde81638cf406c15c1c3722a8912ab94ef955cf0ca'
            or sha(trainer)!='64976481e9665fc977928a1500cb206be4c92b7b53b87375d11ca03a3074aee2'):
        raise ValueError('trainer drift')
    # Reuse the verified WDL recipe. Do not copy launch/permission switches.
    settings={k:args[args.index('--'+k)+1] for k in
              ['arch','hidden','bucket-scheme','activation','batch','lr-final-ratio','weight-decay','seed','wdl-lambda']}
    settings.update({'qat':True,'lr':0.00003,'epochs':2,'save-best':True})
    return dict(status='PLAN_ONLY', pack_manifest=expected, counts=counts, all_shards_checked=full,
                original_trainer_sha256=plan['trainer_sha256'],
                trainer_sha256=sha(trainer), checkpoint=sha(ck), common_B_C=settings,
                A={'network':sha(net),'frozen':True},
                B={'pack':'d2clean-v1/pack','training_fraction':1.0},
                C={'base_fraction':0.9,'replacement_fraction':0.1,'teacher':sha(net),
                   'teacher_binary':sha(exe),
                   'nodes':40000,'selection':'Replace train labels in place, stratified by phase, side, result and material. Keep validation frozen. Preserve game split and WDL. Exclude all test games and evaluation fixtures.',
                   'requires_approval':True},
                D={'status':'parked','reason':'H512 prior negative, H384 needs a compatible checkpoint and a throughput test'})

if __name__=='__main__':
    import sys
    print(json.dumps(prepare('--full' in sys.argv),indent=2))
