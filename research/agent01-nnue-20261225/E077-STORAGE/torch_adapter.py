"""Prospective explicit E077 integration. No self-issued data/training permission."""
import hashlib
from pathlib import Path
from checkpoint_store import StorageError
def sha(p):
 with open(p,"rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def save_full_state(store,state,expected_config,allow_step,slot="checkpoint.pt"):
    # Lazy import: tiny synthetic storage tests never require torch.
    import torch
    def validate(p,exact_step=None):
        x=torch.load(p,map_location="cpu",weights_only=True)
        if not isinstance(x,dict) or not {"model","optimizer","step","config"}<=x.keys() or x["config"]!=expected_config:
            raise StorageError("not a full optimizer/recipe checkpoint")
        if type(x["step"]) is not int or not allow_step(x["step"]) or (exact_step is not None and x["step"]!=exact_step):
            raise StorageError("checkpoint step invalid")
        if not isinstance(x["model"],dict) or not x["model"] or not isinstance(x["optimizer"],dict) or not {"state","param_groups"}<=x["optimizer"].keys():
            raise StorageError("checkpoint model/optimizer structure invalid")
        return x
    # Round-trip full exact state (not merely a zip header). Tensor shape, dtype, value and every optimizer field.
    def same(a,b):
        if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and a.shape==b.shape and a.dtype==b.dtype and torch.equal(a.detach().cpu(),b)
        if type(a)!=type(b):return False
        if isinstance(a,dict):return a.keys()==b.keys()and all(same(v,b[k])for k,v in a.items())
        if isinstance(a,(list,tuple)):return len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
        return a==b
    def verify(p):
        if not same(state,validate(p,state["step"])):raise StorageError("serialized full state differs")
    if slot.startswith("milestone-") and slot!=f'milestone-{state["step"]}.pt':raise StorageError("milestone step mismatch")
    receipt=store.save(slot,lambda file:torch.save(state,file),verify,validate)
    receipt["sha256"]=sha(store.dir/slot)
    return receipt
