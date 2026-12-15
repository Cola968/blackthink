#!/usr/bin/env python3
"""Compact replay output for Git without losing decision-level fields."""
import argparse,csv,json
from n6_candidate_screen import read
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',nargs='+',required=True);p.add_argument('--output',required=True)
a=p.parse_args()
fields=['id','arm','budget','move','score','depth','nodes']
with open(a.output,'w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
 for path in a.input:
  for x in read(path):w.writerow(x)
