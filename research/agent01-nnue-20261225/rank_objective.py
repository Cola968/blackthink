"""Research-only, no engine/format change; same-bucket, cross-game pairwise distillation.

All eligible ordered pairs inside a shuffled microbatch (<=256) are used.
Per-anchor averaging prevents quadratically abundant pair pools from dominating; each row retains its ordinary pointwise weight.
No new model or data gate is opened by this module.
"""
import math
import torch

VERSION = "AG01-SAME-BUCKET-RANK-v1"
RANK_WEIGHT = 0.25
SCALE = 400.0

def game_indices(rec):
    if rec.shape[-1] != 32 or rec.dtype != torch.uint8:
        raise ValueError("expected BTDATA1 u8 records")
    u = rec[:,28:32].long()
    return ((u[:,3] << 24) | (u[:,2] << 16) | (u[:,1] << 8) | u[:,0])

def eligible(score,bucket,game):
    if score.ndim != 1 or bucket.shape != score.shape or game.shape != score.shape:
        raise ValueError("one-dimensional aligned vectors required")
    if len(score) < 2 or len(score) > 256:
        raise ValueError("rank pair batch must have 2..256 rows")
    if not bool(torch.isfinite(score).all()) or not bool((score.abs()<=1000).all()):
        raise ValueError("invalid/clipped target outside [-1000,1000]")
    if not bool(((bucket>=0)&(bucket<=7)).all()) or not bool(((game>=0)&(game<=4294967295)).all()):
        raise ValueError("invalid bucket or game identity")
    mask=(bucket[:,None]==bucket[None,:]) & (game[:,None]!=game[None,:])
    count=mask.sum(1)
    # Unpaired rows retain the entire ordinary pointwise objective and receive
    # zero auxiliary term. Stop if >5% in any batch, and preregister total
    # coverage >=99% before a project run. No resampling or row dropping.
    if int((count>0).sum()) * 20 < len(score)*19:
        raise RuntimeError("rank coverage below 95% in a batch; stop candidate")
    return mask,count

def rank_loss(out,score,bucket,game):
    if out.shape != score.shape or not bool(torch.isfinite(out).all()):
        raise ValueError("invalid prediction")
    mask,count=eligible(score,bucket,game)
    # out is CP/SCALE, exactly the input to the pointwise sigmoid.
    pred=torch.sigmoid(out[:,None]-out[None,:])
    target=torch.sigmoid((score[:,None]-score[None,:])/SCALE)
    return (((pred-target).square()*mask).sum(1)/count.clamp_min(1)).mean()

def mixed_loss(out,score,bucket,game,weight=RANK_WEIGHT):
    if not math.isfinite(weight) or weight not in (0.0,RANK_WEIGHT):
        raise ValueError("only baseline 0 and preregistered 0.25 are supported")
    base=(torch.sigmoid(out)-torch.sigmoid(score/SCALE)).square().mean()
    if weight == 0:
        return base
    # Add an auxiliary gradient without cutting the baseline pointwise term.
    # The sole experimental variable is the rank objective at weight 0.25.
    return base + weight*rank_loss(out,score,bucket,game)
