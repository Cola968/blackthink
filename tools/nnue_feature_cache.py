"""Lossless cache of the existing decoder's integer-valued tensors.

No compaction or summation-order change: keep all 64 entries per perspective,
including padding. Cache int16 -> restore the original int64/float32 dtypes.
No GPU is touched until the caller explicitly requests a cache.
"""
SLOTS=64
COLUMNS=2*SLOTS+4
ROW_BYTES=COLUMNS*2
GIB=1<<30

def cache_bytes(rows):
    if rows<0:raise ValueError("negative row count")
    return rows*ROW_BYTES

def gate(rows, free, reserve=3*GIB):
    needed=cache_bytes(rows)
    if reserve<0 or needed+reserve>free:
        raise ValueError(f"decoded cache needs {needed/ GIB:.2f} GiB + {reserve/GIB:.2f} GiB reserve; free {free/GIB:.2f} GiB")
    return needed

def pack_decoded(d):
    import torch
    if "classical" in d:raise ValueError("residual mode is not supported")
    return torch.cat((d["f_stm"].to(torch.int16),d["f_nstm"].to(torch.int16),
        d["bucket"].to(torch.int16).unsqueeze(1),d["score"].to(torch.int16).unsqueeze(1),
        d["wdl"].to(torch.int16).unsqueeze(1),d["pieces"].to(torch.int16).unsqueeze(1)),dim=1)

def unpack_decoded(rows):
    if rows.ndim!=2 or rows.shape[1]!=COLUMNS:raise ValueError("bad cache shape")
    return {"f_stm":rows[:,:64].long(),"f_nstm":rows[:,64:128].long(),
        "bucket":rows[:,128].long(),"score":rows[:,129].float(),
        "wdl":rows[:,130].long(),"pieces":rows[:,131].long()}

def build_cache(raw, decode, arch, scheme, chunk=32768):
    import torch
    if chunk<1:raise ValueError("positive chunk required")
    # Allocation happens only after a combined train/validation memory gate.
    out=torch.empty((len(raw),COLUMNS),dtype=torch.int16,device=raw.device)
    for start in range(0,len(raw),chunk):
        d=decode(raw[start:start+chunk],arch,scheme,include_classical=False)
        out[start:start+chunk].copy_(pack_decoded(d))
    # Independent exact round-trip smoke on beginning/end, including padding.
    for start in sorted({0,max(0,len(raw)-min(chunk,1024))}):
        end=min(start+1024,len(raw))
        expected=decode(raw[start:end],arch,scheme,include_classical=False)
        actual=unpack_decoded(out[start:end])
        if set(expected)!=set(actual) or any(
            expected[k].dtype!=actual[k].dtype or not torch.equal(expected[k],actual[k])
            for k in expected
        ):raise ValueError("decoded cache round-trip mismatch")
    return out
