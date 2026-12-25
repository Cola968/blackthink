#!/usr/bin/env python3
"""Offline mount-type parser tests. No directory creation or compute lease."""
import importlib.util,pathlib,sys
def main():
 spec=importlib.util.spec_from_file_location('local_upper_gate',pathlib.Path(sys.argv[1]));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 cases=[(39,65040,'tmpfs\n',True),(39,65040,'tmpfs\ntmpfs\n',True),(39,65040,'tmpfs\n\n tmpfs \n',True),
        (39,65040,'',False),(39,65040,' \n\n',False),(39,65040,'tmpfs\next4\n',False),
        (39,65040,'ext4\ntmpfs\n',False),(39,65040,'tmpfs ext4\n',False),(39,39,'tmpfs\ntmpfs\n',False),
        (39,65040,'TMPFS\n',False)]
 for a,b,out,expected in cases:assert m.distinct_tmpfs(a,b,out)==expected,(a,b,out,expected)
 print(len(cases),'mount preflight checks PASS')
if __name__=='__main__':main()
