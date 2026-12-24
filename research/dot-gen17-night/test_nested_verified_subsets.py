"""Synthetic selection test only, never creates a training gate."""
from nested_verified_subsets import select_groups
groups={i:(i%7)+3 for i in range(1,100)}
t=[101,203,400];r=select_groups(groups,t,79);r2=select_groups(groups,t,79)
assert r==r2 and r[101][0]<=r[203][0]<=r[400][0]
for k,(ids,n) in r.items():assert n==sum(groups[i] for i in ids) and 0<=k-n<max(groups.values())
try:select_groups(groups,[sum(groups.values())+1],79)
except ValueError:pass
else:raise AssertionError('oversized target accepted')
print('PASS: deterministic nested whole-game prefixes, bounded underfill, oversized target rejected')
