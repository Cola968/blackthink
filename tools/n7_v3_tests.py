#!/usr/bin/env python3
"""H768 v3 research tests, CPU only, no checkpoint or champion is modified. Uses the trainer's own BTNet (QAT) and AdamW.
  grad      regression test of the v1 mechanism (output weight quantised to 0 blocks the input weights) and recovery
  exact     function-preserving widening by duplication: integer evaluation parent == child for every split rule
  symmetry  do duplicated units diverge? logged after 1, 10, 100, 1000 real training steps
  h512      zero output weights, weak/redundant/saturated units, gradient strength, quantisation error of the H512 nets
usage: n7_v3_tests.py grad|exact|symmetry|h512 ...   (results: gen2-run/n7/agents/h768v3/test-*.json)"""
import json, math, os, sys, time
os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ.setdefault('OMP_NUM_THREADS', '4')
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np, torch
torch.set_num_threads(4)

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'; OUT = R / 'n7/agents/h768v3'; PACK = R / 'pack-auto-16-train-p4'
sys.path.insert(0, str(W / 'bt-windowA2/tools'))
import nnue_train_fast as nt

QA, QB, SCALE, LR = nt.QA, nt.QB, nt.SCALE, 2e-4
NETS = {'h512-control-best': R / 'n7/h768/h512-control/best.pt', 'mirror-avg3': R / 'h512-n7a-g14m/avg3.pt'}


def say(*a):
    print(time.strftime('%T'), *a, flush=True)


def save(name, obj):
    (OUT / f'test-{name}.json').write_text(json.dumps(obj, indent=1), encoding='utf-8')


def state_of(path):
    d = torch.load(path, map_location='cpu', weights_only=True)
    return {k: v.clone() for k, v in (d['model'] if 'model' in d else d).items()}


def net_of(state, qat=True):
    n = nt.BTNet(state['b0'].shape[0], 6, qat=qat, arch=3, scheme=1)
    n.load_state_dict(state)
    return n


def rows(split, n, seed):
    """n random rows of one shard of the pack, decoded (development data, never benchmark or sealed sets)"""
    f = sorted(PACK.glob(f'*{split}*.btd'))[0]
    a = np.memmap(f, dtype=np.uint8, mode='r').reshape(-1, 32)
    i = np.sort(np.random.default_rng(seed).choice(len(a), size=n, replace=False))
    return nt.decode(torch.from_numpy(np.array(a[i])), 3, 1, need_classical=False)


def quantise(s):
    """export grids as integers (same rounding as the trainer's fake quantisation)"""
    return (torch.round(s['ft.weight'].double() * QA).long(), torch.round(s['b0'].double() * QA).long(),
            torch.round(s['w1'].double() * QB).long(), torch.round(s['b1'].double() * QA * QA * QB).long())


@torch.no_grad()
def int_eval(s, d, chunk=8192):
    ft, b0, w1, b1 = quantise(s)
    fl = ft.float()
    out = []
    for i in range(0, len(d['bucket']), chunk):
        h = []
        for key in ('f_stm', 'f_nstm'):
            acc = torch.nn.functional.embedding_bag(d[key][i:i + chunk], fl, None, mode='sum', padding_idx=fl.shape[0] - 1)
            h.append(torch.clamp(acc.round().long() + b0, 0, QA))
        c = torch.cat(h, 1)
        k = d['bucket'][i:i + chunk]
        S = (c * c * w1[k]).sum(1) + b1[k]
        out.append(torch.div(S * int(SCALE), QA * QA * QB, rounding_mode='trunc'))
    return torch.cat(out)


def split_int(k, rule):
    """integer split of quantised output weights k = k1 + k2, both within +-127"""
    if rule in ('1:1', '2:1', '3:1'):
        share = {'1:1': 0.5, '2:1': 2 / 3, '3:1': 0.75}[rule]
        k1 = torch.round(k.double() * share).long()
    elif rule == 'opposite':                       # (k + d, -d) with d = 8 steps, towards zero where the clip would be hit
        k1 = k + torch.where(k > 0, -8, 8) * -1
        k1 = torch.where(k1.abs() > 127, k - torch.where(k > 0, 8, -8), k1)
    elif rule == 'role':                           # original keeps the side-to-move half, the copy the other half
        k1 = k.clone(); H = k.shape[1] // 2; k1[:, H:] = 0
    elif rule == 'bucket':                         # original keeps output buckets 0-3, the copy 4-7
        k1 = k.clone(); k1[4:] = 0
    k2 = k - k1
    assert int(k1.abs().max()) <= 127 and int(k2.abs().max()) <= 127 and bool((k1 + k2 == k).all())
    return k1, k2


def widen_dup(state, units, rule):
    """append copies of `units` (same input column and bias) and split their output weights; parent is put on the export grid first"""
    ft, b0, w1, b1 = quantise(state)
    H, n = b0.shape[0], len(units)
    N = H + n
    nft = torch.cat([ft, ft[:, units]], 1); nb0 = torch.cat([b0, b0[units]])
    nw = torch.zeros((w1.shape[0], 2 * N), dtype=w1.dtype)
    nw[:, :H] = w1[:, :H]; nw[:, N:N + H] = w1[:, H:]
    sel = torch.cat([w1[:, :H][:, units], w1[:, H:][:, units]], 1)          # (buckets, 2n): stm half, nstm half
    k1, k2 = split_int(sel, rule)
    for side, off, o in ((0, 0, 0), (1, N, n)):
        nw[:, off + torch.as_tensor(units)] = k1[:, o:o + n]
        nw[:, off + H:off + N] = k2[:, o:o + n]
    return {'ft.weight': (nft.double() / QA).float(), 'b0': (nb0.double() / QA).float(),
            'w1': (nw.double() / QB).float(), 'b1': state['b1'].clone()}


def on_grid(state):
    ft, b0, w1, b1 = quantise(state)
    return {'ft.weight': (ft.double() / QA).float(), 'b0': (b0.double() / QA).float(), 'w1': (w1.double() / QB).float(),
            'b1': state['b1'].clone()}


@torch.no_grad()
def contribution(state, d):
    """variance of each unit's contribution to the output (cp^2), quantised"""
    net = net_of(state)
    w0, bias0, w1, _ = net.grid_params()
    a, b = [torch.clamp(torch.nn.functional.embedding_bag(d[k], w0, None, mode='sum', padding_idx=net.pad) + bias0, 0, 1) ** 2
            for k in ('f_stm', 'f_nstm')]
    H = net.hidden
    w = w1[d['bucket']]
    return ((a * w[:, :H] + b * w[:, H:]) * SCALE).var(0), torch.cat([a, b])


def test_grad():
    d = rows('train', 2048, 1)
    s = state_of(NETS['h512-control-best'])
    res = {}
    col = 100
    for name, value, qat in (('qat_w0', 0.0, True), ('qat_below_half_step', 0.4 / QB, True), ('qat_one_step', 1.0 / QB, True),
                             ('float_tiny', 1e-4, False), ('float_w0', 0.0, False)):
        t = {k: v.clone() for k, v in s.items()}
        t['w1'][:, col] = value; t['w1'][:, 512 + col] = value
        net = net_of(t, qat=qat)
        nt.loss_of(net, d, 0.0).backward()
        res[name] = dict(ft_grad=float(net.ft.weight.grad[:, col].abs().sum()), b0_grad=float(net.b0.grad[col].abs()),
                         w1_grad=float(net.w1.grad[:, col].abs().sum()))
    assert res['qat_w0']['ft_grad'] == 0 and res['qat_w0']['b0_grad'] == 0, 'quantised-zero output weight must block the inputs'
    assert res['qat_below_half_step']['ft_grad'] == 0
    assert res['qat_one_step']['ft_grad'] > 0 and res['float_tiny']['ft_grad'] > 0
    assert res['qat_w0']['w1_grad'] > 0, 'the output weight itself still learns: recovery is possible'
    # recovery from exactly zero with the real optimiser
    t = {k: v.clone() for k, v in s.items()}
    t['w1'][:, col] = 0; t['w1'][:, 512 + col] = 0
    net = net_of(t)
    opt = torch.optim.AdamW([net.ft.weight, net.b0, net.w1, net.b1], lr=LR, weight_decay=0)
    first = None
    for step in range(1, 301):
        opt.zero_grad(set_to_none=True)
        nt.loss_of(net, rows('train', 2048, 100 + step), 0.0).backward()
        if first is None and float(net.ft.weight.grad[:, col].abs().sum()) > 0:
            first = step
        opt.step(); net.clip_()
    res['recovery'] = dict(first_step_with_input_gradient=first, max_abs_w1_after_300=float(net.w1[:, col].abs().max()))
    res['passed'] = True
    save('grad', res)
    say(json.dumps(res))


def test_exact():
    s = on_grid(state_of(NETS['h512-control-best']))
    d = rows('validation', 100000, 2)
    parent = int_eval(s, d)
    var, _ = contribution(s, rows('validation', 4096, 3))
    units = torch.argsort(var, descending=True)[:16].tolist()
    res = dict(positions=len(parent), units=units, rules={})
    for rule in ('1:1', '2:1', '3:1', 'opposite', 'role', 'bucket'):
        child = widen_dup(s, units, rule)
        diff = int((int_eval(child, d) - parent).abs().max())
        res['rules'][rule] = diff
        say(rule, 'max integer difference', diff)
        assert diff == 0, f'{rule}: not function preserving'
    res['passed'] = True
    save('exact', res)


def test_symmetry(steps=1000, batch=16384):
    """H528: 16 duplicated units (the 16 largest contributors). Parent: the H512 control's last checkpoint including its
    optimiser moments, so 'warm state' is what a continued training would see."""
    ck = torch.load(R / 'n7/h768/h512-control/checkpoint.pt', map_location='cpu', weights_only=True)
    s = on_grid(ck['model'])
    var, _ = contribution(s, rows('validation', 4096, 3))
    units = torch.argsort(var, descending=True)[:16].tolist()
    ev = rows('validation', 4096, 4)
    variants = [('1:1', {}), ('2:1', {}), ('3:1', {}), ('opposite', {}), ('role', {}), ('bucket', {}),
                ('1:1+copy_lr3', dict(mult=3.0)), ('1:1+original_frozen_100', dict(freeze=100)), ('1:1+warm_original_state', dict(warm=True))]
    res = dict(units=units, steps=steps, batch=batch, lr=LR, note='all variants start with fresh AdamW moments except warm_original_state', variants={})
    H, N, n = 512, 528, 16
    orig, copy = torch.tensor(units), torch.arange(H, N)
    f = OUT / 'test-symmetry.json'
    if f.exists():                                   # resume: finished variants are kept
        old = json.loads(f.read_text(encoding='utf-8'))
        res['variants'] = {k: v for k, v in old['variants'].items() if str(steps) in {str(x) for x in v}}
    for name, o in variants:
        if name in res['variants']:
            say(name, 'already done'); continue
        child = widen_dup(s, units, name.split('+')[0])
        net = net_of(child)
        params = [net.ft.weight, net.b0, net.w1, net.b1]
        opt = torch.optim.AdamW(params, lr=LR, weight_decay=0)
        if o.get('warm'):
            for i, p in enumerate(params[:3]):
                old = ck['optimizer']['state'][i]
                st = dict(step=old['step'].clone(), exp_avg=torch.zeros_like(p), exp_avg_sq=torch.zeros_like(p))
                for k in ('exp_avg', 'exp_avg_sq'):
                    if i == 0: st[k][:, :H] = old[k]
                    elif i == 1: st[k][:H] = old[k]
                    else: st[k][:, :H] = old[k][:, :H]; st[k][:, N:N + H] = old[k][:, H:]
                opt.state[p] = st
        log = {}
        for step in range(1, steps + 1):
            d = rows('train', batch, 1000 + step)
            opt.zero_grad(set_to_none=True)
            nt.loss_of(net, d, 0.0).backward()
            before = [p.detach().clone() for p in params] if ('mult' in o or 'freeze' in o) else None
            grads = (net.ft.weight.grad.clone(), net.w1.grad.clone()) if step in (1, 10, 100, 1000) else None
            opt.step()
            with torch.no_grad():
                if 'mult' in o:
                    f, b, w = params[0], params[1], params[2]
                    f[:, H:] = before[0][:, H:] + o['mult'] * (f[:, H:] - before[0][:, H:])
                    b[H:] = before[1][H:] + o['mult'] * (b[H:] - before[1][H:])
                    for off in (0, N):
                        w[:, off + H:off + N] = before[2][:, off + H:off + N] + o['mult'] * (w[:, off + H:off + N] - before[2][:, off + H:off + N])
                if step <= o.get('freeze', 0):
                    params[0][:, orig] = before[0][:, orig]; params[1][orig] = before[1][orig]
                    for off in (0, N):
                        params[2][:, off + orig] = before[2][:, off + orig]
            net.clip_()
            if grads:
                with torch.no_grad():
                    ft = net.ft.weight; gf, gw = grads
                    wo = torch.cat([net.w1[:, orig], net.w1[:, N + orig]], 1); wc = torch.cat([net.w1[:, copy], net.w1[:, N + copy]], 1)
                    _, act = contribution({k: v.detach().clone() for k, v in net.state_dict().items()}, ev)
                    x, y = act[:, orig], act[:, copy]
                    cx, cy = x - x.mean(0), y - y.mean(0)
                    corr = (cx * cy).sum(0) / (cx.norm(dim=0) * cy.norm(dim=0)).clamp(min=1e-12)
                    go, gc = gf[:, orig], gf[:, copy]
                    cos = torch.nn.functional.cosine_similarity(go, gc, dim=0)
                    log[step] = dict(
                        input_rms_float=float((ft[:, orig] - ft[:, copy]).pow(2).mean().sqrt()),
                        input_entries_differing_quantised=float((torch.round(ft[:, orig] * QA) != torch.round(ft[:, copy] * QA)).float().mean()),
                        output_abs_diff_float=float((wo - wc).abs().mean()),
                        output_abs_diff_quantised_steps=float((torch.round(wo * QB) - torch.round(wc * QB)).abs().mean()),
                        input_grad_cosine_median=float(cos.median()),
                        input_grad_norm_ratio=float(gc.norm() / go.norm().clamp(min=1e-20)),
                        activation_abs_diff=float((x - y).abs().mean()), activation_correlation_median=float(corr.median()))
                say(name, step, json.dumps(log[step]))
        res['variants'][name] = log
        save('symmetry', res)


def test_h512():
    d = rows('validation', 20000, 5)
    out = {}
    for name, path in NETS.items():
        s = state_of(path)
        q = on_grid(s)
        _, _, w1, _ = quantise(s)
        H = s['b0'].shape[0]
        per_unit = torch.stack([w1[:, :H], w1[:, H:]]).abs()
        var, act = contribution(q, d)
        net = net_of(q)
        X = act - act.mean(0); X = X / X.norm(dim=0).clamp(min=1e-12)
        C = (X.T @ X).abs(); C.fill_diagonal_(0)
        with torch.no_grad():
            tgt = nt.targets(d, 0.0)
            base = float(((torch.sigmoid(net(d['f_stm'], d['f_nstm'], d['bucket'])) - tgt) ** 2).mean())
            raw = net_of(s); fl = raw(d['f_stm'], d['f_nstm'], d['bucket'], qat=False); qu = raw(d['f_stm'], d['f_nstm'], d['bucket'], qat=True)
        ablation = {}
        order = torch.argsort(var)
        for k in (8, 32, 64, 128):
            for label, pick in (('weakest', order[:k]), ('random', torch.randperm(H, generator=torch.Generator().manual_seed(k))[:k])):
                t = {kk: v.clone() for kk, v in q.items()}
                t['w1'][:, pick] = 0; t['w1'][:, H + pick] = 0
                t['b1'] = t['b1'].clone()
                n2 = net_of(t)
                with torch.no_grad():   # the mean contribution of the removed units is given back to the bias
                    full = net(d['f_stm'], d['f_nstm'], d['bucket']); cut = n2(d['f_stm'], d['f_nstm'], d['bucket'])
                    fix = torch.zeros(8)
                    for b in range(8):
                        m = d['bucket'] == b
                        if m.any(): fix[b] = (full - cut)[m].mean()
                    cut = cut + fix[d['bucket']]
                    ablation[f'{label}{k}'] = dict(mse=float(((torch.sigmoid(cut) - tgt) ** 2).mean()),
                                                   mean_abs_cp=float(((full - cut).abs() * SCALE).mean()))
        g = net_of(s, qat=True)
        grad = torch.zeros(H)
        for i in range(4):
            g.zero_grad(set_to_none=True)
            nt.loss_of(g, rows('train', 16384, 200 + i), 0.0).backward()
            grad += g.ft.weight.grad.pow(2).mean(0).sqrt() / 4
        out[name] = dict(
            hidden=H, output_weights_quantised_zero=float((w1 == 0).float().mean()), output_weights_abs_le_1=float((w1.abs() <= 1).float().mean()),
            units_zero_in_all_16=int((per_unit.sum(dim=(0, 1)) == 0).sum()),
            unit_output_abs_mean_steps_quantiles=[float(x) for x in torch.quantile(per_unit.float().mean(dim=(0, 1)), torch.tensor([0.0, 0.05, 0.5, 0.95, 1.0]))],
            dead_units=int((act.max(0).values == 0).sum()), almost_constant_units=int((act.std(0) < 1e-3).sum()),
            saturated_share=float((act >= 1.0).float().mean()), units_with_twin_corr_over_090=int((C.max(1).values > 0.9).sum()),
            contribution_sd_cp_quantiles=[float(x) for x in torch.quantile(var.sqrt(), torch.tensor([0.0, 0.05, 0.5, 0.95, 1.0]))],
            input_gradient_rms_quantiles=[float(x) for x in torch.quantile(grad, torch.tensor([0.0, 0.05, 0.5, 0.95, 1.0]))],
            input_weights_at_clip=float((s['ft.weight'].abs() >= nt.CLIP - 1e-6).float().mean()),
            float_vs_quantised_mean_abs_cp=float(((fl - qu).abs() * SCALE).mean()), mse=base, ablation=ablation)
        say(name, json.dumps(out[name]))
        save('h512', out)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for what in sys.argv[1:]:
        say('==', what)
        try:
            {'grad': test_grad, 'exact': test_exact, 'h512': test_h512, 'symmetry': test_symmetry}[what]()
        except Exception as e:
            say(what, 'FAILED', repr(e))
            save(f'{what}-failed', dict(error=repr(e)))
