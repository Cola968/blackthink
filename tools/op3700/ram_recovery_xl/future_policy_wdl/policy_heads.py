"""Source-only optional heads. No import by the existing trainer, no training loss or release."""
import torch
from torch import nn
class PolicyWDLHeads(nn.Module):
 def __init__(self,context=320,d=96):
  super().__init__();self.ctx=nn.Linear(context,d);self.frm=nn.Embedding(64,d);self.dst=nn.Embedding(64,d);self.promo=nn.Embedding(5,d);self.policy=nn.Sequential(nn.LayerNorm(4*d),nn.Linear(4*d,d),nn.GELU(),nn.Linear(d,1));self.wdl=nn.Sequential(nn.LayerNorm(context),nn.Linear(context,128),nn.GELU(),nn.Linear(128,3))
 def forward(self,context,row,actions):
  # row/actions are verified legal ragged indices, grouped by source board.
  if row.ndim!=1 or actions.ndim!=1 or row.shape!=actions.shape or row.dtype!=torch.long or actions.dtype!=torch.long:raise ValueError('bad ragged legal input')
  if context.ndim!=2 or ((row<0)|(row>=len(context))).any() or ((actions<0)|(actions>=20480)).any():raise ValueError('invalid row/action')
  if len(row) and torch.unique(row*20480+actions).numel()!=len(row):raise ValueError('duplicate legal action')
  p=actions%5;d=(actions//5)%64;f=actions//320
  z=torch.cat([self.ctx(context)[row],self.frm(f),self.dst(d),self.promo(p)],dim=1)
  return self.policy(z).squeeze(1),self.wdl(context)
