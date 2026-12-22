# separate fast copy of the pilot trainer; bt-windowA2/tools/nnue_train.py itself is not touched
src = open('bt-windowA2/tools/nnue_train.py', encoding='utf-8').read(); s = src
def rep(a, b, n=1):
    global s; assert s.count(a) == n, (a, s.count(a)); s = s.replace(a, b)
rep("def decode(rec, arch=1, scheme=0):\n", "def decode(rec, arch=1, scheme=0, *, need_classical=True):\n")
rep('''    return {"f_stm": feats(stm), "f_nstm": feats(1 - stm), "bucket": out_bucket,
            "score": score.float(), "wdl": r[:, 26], "pieces": bits.sum(1),
            "classical": classical_cp(color, typ, valid, sq.expand(B, 64), stm)}
''', '''    d = {"f_stm": feats(stm), "f_nstm": feats(1 - stm), "bucket": out_bucket,
         "score": score.float(), "wdl": r[:, 26], "pieces": bits.sum(1)}
    if need_classical:   # only a residual (hybrid) net uses it
        d["classical"] = classical_cp(color, typ, valid, sq.expand(B, 64), stm)
    return d
''')
rep('''        d = decode(data[s:s + batch].to(device), getattr(net, "arch", 1), getattr(net, "scheme", 0))''', '''        d = decode(data[s:s + batch].to(device), getattr(net, "arch", 1), getattr(net, "scheme", 0), need_classical=getattr(net, "residual", False))''')
rep('''        g = torch.Generator().manual_seed(args.seed * 1000003 + epoch)
        perm = torch.randperm(n, generator=g)
        batch_idx = perm[k * args.batch:(k + 1) * args.batch]
        d = decode(train_data[batch_idx.to(train_data.device)].to(device), args.arch, args.bucket_scheme)''', '''        if epoch != perm_epoch:   # same permutation as before, computed once per epoch instead of once per step
            g = torch.Generator().manual_seed(args.seed * 1000003 + epoch)
            perm, perm_epoch = torch.randperm(n, generator=g).to(train_data.device), epoch
        batch_idx = perm[k * args.batch:(k + 1) * args.batch]
        d = decode(train_data[batch_idx].to(device), args.arch, args.bucket_scheme, need_classical=args.residual)''')
rep("    t0 = time.time()\n    while step < total_steps:\n", "    t0 = time.time()\n    perm_epoch = -1\n    while step < total_steps:\n")
open('bt-windowA2/tools/nnue_train_fast.py', 'w', encoding='utf-8', newline='\n').write(s)
