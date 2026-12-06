#!/usr/bin/env python3
"""Generate one bounded, reviewable LMR hypothesis in a fresh source directory."""
import argparse
import json
import math
import re
import shutil
from pathlib import Path

TERM = re.compile(r"(std::log\(double\(m\)\) / )(\d+(?:\.\d+)?)")


def patch_lmr(source, divisor):
    if not math.isfinite(divisor) or not 1 <= divisor <= 5:
        raise ValueError("Divisor must be finite and between 1 and 5")
    matches=list(TERM.finditer(source))
    if len(matches)!=1:
        raise ValueError("LMR source pattern changed: manual review required")
    old=matches[0][2]
    if float(old)==divisor:
        raise ValueError("No-op candidate")
    new=format(divisor,".6g")
    if "." not in new:
        new+=".0"
    updated=TERM.sub(lambda m:m[1]+new,source,count=1)
    updated=updated.replace("ln(moveNumber) / "+old,"ln(moveNumber) / "+new,1)
    return updated,old,new


def propose(source, out, divisor):
    source=source.resolve()
    out=out.resolve()
    changed,old,new=patch_lmr((source/"src/search.cpp").read_text(encoding="utf-8"),divisor)
    out.mkdir(parents=True,exist_ok=False)
    for folder in ("src","tests"):
        shutil.copytree(source/folder,out/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    shutil.copy2(source/"CMakeLists.txt",out/"CMakeLists.txt")
    (out/"src/search.cpp").write_text(changed,encoding="utf-8")
    (out/"hypothesis.json").write_text(json.dumps({"kind":"search","parameter":"LMR divisor","old":old,"new":new,"source":str(source)},indent=2)+"\n",encoding="utf-8")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--divisor",type=float,required=True)
    a=p.parse_args()
    propose(a.source,a.out,a.divisor)


if __name__=="__main__":
    main()
