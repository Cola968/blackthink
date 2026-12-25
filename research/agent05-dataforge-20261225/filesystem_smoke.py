#!/usr/bin/env python3
"""Actual synthetic filesystem smoke for AG05. No real data, training, or release."""
import argparse, ctypes, errno, json, os, shutil, tempfile
from pathlib import Path
import stream_shard_writer as sw
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def write_new(path,b):
    with open(path,"xb") as f:
        f.write(b); f.flush(); os.fdatasync(f.fileno())
    check(path.read_bytes()==b,"byte roundtrip")
def reject(msg,fn,expected):
    try: fn()
    except expected as e:
        return {"test":msg,"exception":type(e).__name__,"detail":str(e)}
    raise RuntimeError("negative accepted: "+msg)
def run(parent):
    parent=Path(parent).resolve(strict=True)
    check(parent==Path("/tmp").resolve() or parent.name=="agent05-dataforge","only /tmp or agent-owned directory")
    total,free=shutil.disk_usage(parent).total,shutil.disk_usage(parent).free
    check(free>=max(sw.MIN_FLOOR,(total+9)//10)+8*1024**2,"low disk BLOCK")
    with tempfile.TemporaryDirectory(prefix="ag05-synthetic-smoke-",dir=parent) as tmp:
        root=Path(tmp); c=sw.stage_contract([],[])
        (root/"frozen").mkdir(); (root/"complete").mkdir()
        write_new(root/"contract.json",sw.doc(c))
        report=sw.selftest(root)
        fs=sw.FileStore(root)
        check(sw.Writer(fs,c).resume()["complete"]==1,"fresh reopen failed")
        negatives=[]
        # Exercise Linux syscall itself against a preexisting empty directory.
        source=root/"rename-source"; target=root/"rename-target"
        source.mkdir(); target.mkdir(); write_new(source/"proof",b"source")
        libc=ctypes.CDLL(None,use_errno=True); fn=libc.renameat2
        fn.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
        fn.restype=ctypes.c_int
        check(fn(-100,os.fsencode(source),-100,os.fsencode(target),1)==-1 and ctypes.get_errno()==errno.EEXIST,"RENAME_NOREPLACE did not refuse destination")
        check((source/"proof").read_bytes()==b"source" and not list(target.iterdir()),"rename failure mutated target/source")
        negatives.append({"test":"actual RENAME_NOREPLACE duplicate", "errno":errno.EEXIST})
        negatives.append(reject("actual duplicate shard",lambda:fs.atomic("frozen",sw.named(0),{"proof.json":b"{}"}),ValueError))
        # Deliberately create a crash-shaped pending directory in test's own private root.
        pending=root/"complete"/".pending-shard-000001"; pending.mkdir(); write_new(pending/"partial.json",b"{")
        negatives.append(reject("actual pending directory blocks resume",lambda:sw.Writer(sw.FileStore(root),c),ValueError))
        check((pending/"partial.json").read_bytes()==b"{","resume altered pending evidence")
        file_bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
        check(file_bytes<=8*1024**2,"synthetic bytes cap")
        result={"run_id":"AG05-FS-SMOKE-20261225T1953Z","status":"PASS","backend":report,
                "real_negative":negatives,"files_bytes":file_bytes,"free_bytes_before":free,
                "filesystem_total_bytes":total,"scratch_mount":str(parent),"cleanup":"only mkdtemp owned test directory",
                "actual_fsync_writer":True,"actual_fdatasync":True,"training_authorized":False}
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--scratch-parent",required=True);a=p.parse_args()
    print(json.dumps(run(a.scratch_parent),sort_keys=True))
