"""Lossless cache of the existing decoder's integer-valued tensors.

Default: retain all 64 slots. Experimental compact cache: keep active
features in the same square order, followed by padding to 32 slots.
Compact embedding reductions require a separate exact optimizer parity gate.
No GPU is touched until the caller explicitly requests a cache.
"""
SLOTS=64
COLUMNS=2*SLOTS+4
ROW_BYTES=COLUMNS*2
GIB=1<<30

def cache_bytes(rows, *, compact=False):
    if rows<0:raise ValueError("negative row count")
    return rows*((2*32+4)*2 if compact else ROW_BYTES)

def gate(rows, free, reserve=3*GIB, *, compact=False):
    needed=cache_bytes(rows, compact=compact)
    if reserve<0 or needed+reserve>free:
        raise ValueError(f"decoded cache needs {needed/ GIB:.2f} GiB + {reserve/GIB:.2f} GiB reserve; free {free/GIB:.2f} GiB")
    return needed

def compact_features(d, pad):
    """Preserve ordered active feature IDs, moving only padding.
    BTDATA1 has at most 32 pieces. A malformed record must never be truncated.
    """
    import torch
    square=torch.arange(64,device=d["f_stm"].device).expand_as(d["f_stm"])
    active=d["f_stm"]!=pad
    if not torch.equal(active,d["f_nstm"]!=pad) or not torch.equal(active.sum(1),d["pieces"]):
        raise ValueError("inconsistent feature masks")
    if bool((d["pieces"]>32).any()):
        raise ValueError("record exceeds 32 pieces")
    keys=torch.where(active,square,64)
    slots=keys.topk(32,dim=1,largest=False,sorted=True).values
    return {**d, **{k:torch.where(slots<64,d[k].gather(1,slots.clamp(max=63)),pad)
                     for k in ("f_stm","f_nstm")}}

def pack_decoded(d):
    import torch
    if "classical" in d:raise ValueError("residual mode is not supported")
    return torch.cat((d["f_stm"].to(torch.int16),d["f_nstm"].to(torch.int16),
        d["bucket"].to(torch.int16).unsqueeze(1),d["score"].to(torch.int16).unsqueeze(1),
        d["wdl"].to(torch.int16).unsqueeze(1),d["pieces"].to(torch.int16).unsqueeze(1)),dim=1)

def unpack_decoded(rows):
    if rows.ndim!=2 or rows.shape[1] not in (COLUMNS,68):raise ValueError("bad cache shape")
    slots=(rows.shape[1]-4)//2
    end=slots*2
    return {"f_stm":rows[:,:slots].long(),"f_nstm":rows[:,slots:end].long(),
        "bucket":rows[:,end].long(),"score":rows[:,end+1].float(),
        "wdl":rows[:,end+2].long(),"pieces":rows[:,end+3].long()}

def build_cache(raw, decode, arch, scheme, chunk=32768, *, compact=False):
    import torch
    if chunk<1:raise ValueError("positive chunk required")
    # Allocation happens only after a combined train/validation memory gate.
    out=torch.empty((len(raw),68 if compact else COLUMNS),dtype=torch.int16,device=raw.device)
    for start in range(0,len(raw),chunk):
        d=decode(raw[start:start+chunk],arch,scheme,include_classical=False)
        if compact:d=compact_features(d,6144 if arch==2 else 768)
        out[start:start+chunk].copy_(pack_decoded(d))
    # Independent exact round-trip smoke on beginning/end, including padding.
    for start in sorted({0,max(0,len(raw)-min(chunk,1024))}):
        end=min(start+1024,len(raw))
        expected=decode(raw[start:end],arch,scheme,include_classical=False)
        if compact:expected=compact_features(expected,6144 if arch==2 else 768)
        actual=unpack_decoded(out[start:end])
        if set(expected)!=set(actual) or any(
            expected[k].dtype!=actual[k].dtype or not torch.equal(expected[k],actual[k])
            for k in expected
        ):raise ValueError("decoded cache round-trip mismatch")
    return out
