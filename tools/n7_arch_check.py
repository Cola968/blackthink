#!/usr/bin/env python3
"""PERMANENT gate for every architecture widening (owner 2026-12-22, after H768 v1 ran with 256 dead neurons unnoticed).
Also defines the paired widening "v2": new neurons come in pairs with the same random input weights and output weights +1/64 / -1/64
(one QAT grid step), so the initial evaluation is exactly the parent's (also in integers), gradients flow from step 1, pairs differ from
each other and the two members of a pair drift apart. Checks: parity, gradient flow through the fake quantisation, distinctness of
the new neurons, dead fraction / activations / weight movement per epoch, float vs quantised evaluation.
usage: n7_arch_check.py report CKPT INIT_CKPT   (prints the report and the gate)"""
import json, sys, subprocess
from pathlib import Path
import numpy as np, torch
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; T = W / 'bt-windowA2/tools'
sys.path.insert(0, str(T)); import nnue_train_fast as nt, nnue_export as ex
OLD = 512; SAMPLE_PACK = R / 'pack-auto-16-train-p4'; ENGINE = R / 'n7/h768/build-static/blackthink.exe'
def widen_paired(state, hidden, seed=6, std=0.05, bias=0.25):
    """state: H512 BT-A3 model; returns a function-preserving wider state with paired new neurons"""
    ft0, b00, w10, b10 = (state[k] for k in ('ft.weight', 'b0', 'w1', 'b1')); old = b00.shape[0]; new = hidden - old
    if old != OLD or new <= 0 or new % 2 or hidden % 16 or hidden > 1024: raise ValueError('paired widening needs H512 and an even number of new neurons, H <= 1024')
    g = torch.Generator().manual_seed(seed * 7919 + hidden); half = new // 2
    col = torch.randn(ft0.shape[0], half, generator=g) * std; col[-1] = 0.0                      # padding row stays zero
    col = torch.round(col * 255) / 255                                                           # already on the export grid
    ft = ft0.new_zeros((ft0.shape[0], hidden)); ft[:, :old] = ft0; ft[:, old::2] = col; ft[:, old + 1::2] = col
    b0 = b00.new_full((hidden,), bias); b0[:old] = b00
    w1 = w10.new_zeros((w10.shape[0], 2 * hidden)); w1[:, :old] = w10[:, :old]; w1[:, hidden:hidden + old] = w10[:, old:]
    for off in (old, hidden + old): w1[:, off:off + new:2] = 1 / 64; w1[:, off + 1:off + new:2] = -1 / 64
    return {'ft.weight': ft, 'b0': b0, 'w1': w1, 'b1': b10.clone()}
def make_net(state, seed=6):
    net = nt.BTNet(state['b0'].shape[0], seed, qat=True, arch=3, scheme=1); net.load_state_dict(state); return net
def sample(n=4096, pack=SAMPLE_PACK):
    f = sorted(pack.glob('*validation*.btd'))[0]; a = np.fromfile(f, dtype=np.uint8, count=32 * 200000).reshape(-1, 32)
    return nt.decode(torch.from_numpy(a[:: max(1, len(a) // n)][:n].copy()), 3, 1, need_classical=False)
@torch.no_grad()
def activations(net, d):
    """activations of every neuron on the quantised grid, both perspectives stacked"""
    w0, bias0, _, _ = net.grid_params()
    return torch.cat([torch.clamp(torch.nn.functional.embedding_bag(d[k], w0, None, mode='sum', padding_idx=net.pad) + bias0, 0, 1) ** 2 for k in ('f_stm', 'f_nstm')])
def duplicates(A):
    """share of (non-constant) neurons that have a near-identical twin elsewhere (correlation > 0.995 and almost the same values)"""
    live = A.std(0) > 1e-6
    if int(live.sum()) < 2: return 1.0
    X = A[:, live]; Z = (X - X.mean(0)) / X.std(0); C = (Z.T @ Z) / (len(Z) - 1); C.fill_diagonal_(0); best, j = C.max(1)
    twin = (best > 0.995) & ((X - X[:, j]).abs().max(0).values < 0.02)
    return float(twin.float().mean())
def report(state, init, d=None):
    d = d or sample(); net = make_net(state); H = state['b0'].shape[0]; new = slice(OLD, H); A = activations(net, d)
    q1 = torch.round(state['w1'] * 64); out_zero = ((q1[:, OLD:H] != 0).sum(0) + (q1[:, H + OLD:] != 0).sum(0)) == 0
    constant = A[:, new].std(0) < 1e-6
    q0, qi = torch.round(state['ft.weight'] * 255), torch.round(init['ft.weight'] * 255); moved = (q0 != qi).sum(0)
    pairs_a, pairs_b = A[:, OLD::2], A[:, OLD + 1::2]
    with torch.no_grad():
        f = net(d['f_stm'], d['f_nstm'], d['bucket'], qat=False) * nt.SCALE; z = net(d['f_stm'], d['f_nstm'], d['bucket'], qat=True) * nt.SCALE
    return dict(hidden=H, new=H - OLD, dead_new=float((constant | out_zero).float().mean()), constant_new=float(constant.float().mean()), output_zero_new=float(out_zero.float().mean()),
                never_active_new=float((A[:, new].max(0).values <= 0).float().mean()), mean_activation_new=float(A[:, new].mean()), mean_activation_old=float(A[:, :OLD].mean()),
                ft_moved_new=float((moved[new] >= 200).float().mean()), ft_changed_entries_new=float(moved[new].float().mean()), ft_changed_entries_old=float(moved[:OLD].float().mean()),
                duplicate_new=duplicates(A[:, new]), duplicate_old=duplicates(A[:, :OLD]), pairs_diverged=float(((pairs_a - pairs_b).abs().max(0).values > 0.05).float().mean()),
                float_vs_quantised_cp=float((f - z).abs().mean()))
def gradient_check(state, d=None):
    """one backward pass through the fake quantisation: do the new inputs and outputs get gradients?"""
    d = d or sample(); net = make_net(state); H = state['b0'].shape[0]
    loss = ((torch.sigmoid(net(d['f_stm'], d['f_nstm'], d['bucket'], qat=True)) - torch.sigmoid(d['score'] / nt.SCALE)) ** 2).mean(); loss.backward()
    g = net.ft.weight.grad[:, OLD:H]; gw = net.w1.grad[:, OLD:H]; a, b = g[:, 0::2], g[:, 1::2]
    cos = torch.nn.functional.cosine_similarity(a, b, dim=0)
    return dict(ft_grad_columns_nonzero=float((g.abs().sum(0) > 0).float().mean()), w1_grad_columns_nonzero=float((gw.abs().sum(0) > 0).float().mean()), pair_gradient_cosine=float(cos.mean()))
def parity(parent, child, tmp, engine=ENGINE):
    """engine evaluation of parent and widened net (integer path) on the reference positions"""
    F = json.load(open(R / 'release-test/equality-fens.json')); F = [f if isinstance(f, str) else f.get('fen') for f in (F if isinstance(F, list) else F.values())]
    out = []
    for name, st in (('parent', parent), ('child', child)):
        q = ex.quantise({k: st[k] for k in ('ft.weight', 'b0', 'w1', 'b1')}, scheme=1, arch=3); q.provenance = bytes(32); p = Path(tmp) / f'{name}.bnn'; ex.write_btnn(q, p)
        out.append([ex.engine_eval(engine, p, f) for f in F])
    return sum(a != b for a, b in zip(*out)), len(F)
def gate(r, stage):
    """list of failed criteria; empty = passed. stage 'init' or 'trained' (after epoch 1, 5, 10, 20)"""
    if stage == 'init':
        c = [('dead new neurons <= 10 %', r['dead_new'] <= 0.10), ('different pairs carry different features (duplicates only the partner)', r['pairs_diverged'] == 0.0)]
    else:
        c = [('dead new neurons <= 10 %', r['dead_new'] <= 0.10), ('>= 90 % of new neurons changed >= 200 input weights on the grid', r['ft_moved_new'] >= 0.90),
             ('near-duplicate new neurons <= 5 %', r['duplicate_new'] <= 0.05), ('>= 90 % of the pairs drifted apart', r['pairs_diverged'] >= 0.90),
             ('float vs quantised evaluation <= 15 cp mean', r['float_vs_quantised_cp'] <= 15.0)]
    return [name for name, ok in c if not ok]
if __name__ == '__main__':
    torch.set_num_threads(1)
    load = lambda p: torch.load(p, map_location='cpu', weights_only=True)['model']
    r = report(load(sys.argv[2]), load(sys.argv[3])); print(json.dumps(r, indent=1)); print('failed:', gate(r, 'trained'))
