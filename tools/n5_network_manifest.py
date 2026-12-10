"""Verify BTNN identity without torch. Header v2 retained for A2/A3 compatibility."""
import hashlib
import struct
from pathlib import Path

SCHEMAS = {
    1: "BT-A1/v1:768-PSQ",
    2: "BT-A2/v2:8-king-buckets*768-PSQ;rank-pairs;horizontal-mirror",
    3: "BT-A3/v2:BT-A2+276;defended[0:96];phalanx[96:180];passed[180:276];own/enemy;oriented",
}
def inspect(path):
    b = Path(path).read_bytes()
    if len(b)<128 or b[:4]!=b"BTNN": raise ValueError("not BTNN")
    version, arch, fs, nf, h, buckets, act, qa, qb, scale, flags = struct.unpack_from("<11I", b, 4)
    if arch not in SCHEMAS or fs!=arch or version!=(1 if arch==1 else 2) or nf!={1:768,2:6144,3:6420}[arch]:
        raise ValueError("architecture/feature-set mismatch")
    if not 16<=h<=512 or h%16 or buckets!=8 or act not in (1,2) or (act==2 and (arch==1 or h%32)):
        raise ValueError("invalid shape/activation")
    if (qa,qb,scale)!=(255,64,400) or flags not in ((0,) if arch==1 else (0,1)) or any(b[120:128]):
        raise ValueError("invalid constants/flags")
    size=struct.unpack_from("<Q",b,48)[0]
    if size!=(2*nf+2+(16 if act==2 else 32))*h+32 or len(b)!=128+size: raise ValueError("invalid payload size")
    if hashlib.sha256(b[:56]+b[88:120]+b[128:]).digest()!=b[56:88]: raise ValueError("checksum mismatch")
    return {"architecture_id":arch,"feature_set_id":fs,"hidden":h,"features":nf,
            "feature_schema_sha256":hashlib.sha256(SCHEMAS[arch].encode("ascii")).hexdigest(),
            "file_sha256":hashlib.sha256(b).hexdigest(),"provenance_sha256":b[88:120].hex()}
if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("net");p.add_argument("--arch",type=int,required=True);p.add_argument("--hidden",type=int,required=True);a=p.parse_args()
    d=inspect(a.net)
    if (d["architecture_id"],d["hidden"])!=(a.arch,a.hidden): raise SystemExit("wrong architecture or width")
    print(json.dumps(d,indent=2))
