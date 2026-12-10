"""Stage the recursive PE import closure from the selected compiler, app-locally."""
import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile


def pe_imports(path):
    b = path.read_bytes()
    def u(fmt, off):
        return struct.unpack_from("<" + fmt, b, off)[0]
    try:
        pe = u("I", 60)
        if b[:2] != b"MZ" or b[pe:pe+4] != b"PE\0\0":
            raise ValueError("not a PE file")
        machine, n, size = u("H", pe+4), u("H", pe+6), u("H", pe+20)
        opt = pe+24
        magic = u("H", opt)
        if magic not in (0x10b, 0x20b):
            raise ValueError("unknown PE optional header")
        wide = magic == 0x20b
        base = u("Q" if wide else "I", opt+(24 if wide else 28))
        dirs = opt+(112 if wide else 96)
        count = u("I", dirs-4)
        headers = u("I", opt+60)
        sections = [struct.unpack_from("<IIII", b, opt+size+i*40+8) for i in range(n)]
        def offset(rva, length):
            if rva < headers and rva+length <= min(headers, len(b)):
                return rva
            for _, va, rawsize, raw in sections:
                if va <= rva and rva-va+length <= rawsize and raw+rva-va+length <= len(b):
                    return raw+rva-va
            raise ValueError("unmapped PE RVA")
        names = set()
        for index, stride in ((1,20),(13,32)):
            if index >= count:
                continue
            if dirs+8*(index+1) > opt+size:
                raise ValueError("truncated PE directory")
            rva, length = struct.unpack_from("<II", b, dirs+8*index)
            if not rva:
                continue
            for pos in range(0, length-stride+1, stride):
                off = offset(rva+pos, stride)
                if not any(b[off:off+stride]):
                    break
                name = u("I", off+(12 if index==1 else 4))
                if index==13 and not (u("I",off)&1):
                    name -= base
                start = offset(name,1)
                end = b.find(b"\0",start,start+256)
                if end < 0:
                    raise ValueError("unterminated DLL name")
                value = b[start:end].decode("ascii").lower()
                if not re.fullmatch(r"[a-z0-9._+\-]+\.dll", value):
                    raise ValueError("invalid import name")
                names.add(value)
            else:
                raise ValueError("unterminated import table")
        return machine, names
    except (struct.error, UnicodeError, ValueError) as e:
        raise ValueError(f"{path}: {e}") from e


def stage(exe, runtime_dirs, system_dir, verify_only=False):
    exe = exe.resolve()
    machine, imports = pe_imports(exe)
    # Index known directories only; never use the process PATH or download DLLs.
    def index(path):
        return {p.name.lower():p for p in path.iterdir() if p.is_file()} if path.is_dir() else {}
    runtimes = [index(p) for p in runtime_dirs]
    local = index(exe.parent)
    system = index(system_dir)
    seen, copies = set(), {}
    pending = list(imports)
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        if name.startswith(("api-ms-win-", "ext-ms-")):
            continue
        candidates = [d[name] for d in runtimes if name in d]
        source = None
        for candidate in candidates:
            if pe_imports(candidate)[0] == machine:
                source = candidate
                break
        if source is None:
            if name in system and name not in local:
                continue
            raise ValueError(f"{name}: matching runtime not found in selected toolchain; searched {runtime_dirs}")
        dll_machine, deps = pe_imports(source)
        if dll_machine != machine:
            raise ValueError(f"{source}: machine mismatch")
        if name in local:
            if local[name].read_bytes() != source.read_bytes():
                raise ValueError(f"{local[name]}: conflicting app-local runtime; use a clean isolated build")
        else:
            if verify_only:
                raise ValueError(f"{name}: app-local runtime missing")
            copies[name] = source
        pending.extend(deps)
    for name, source in sorted(copies.items()):
        dest = exe.parent/name
        # Identical concurrent staging by two build targets is harmless.
        with tempfile.NamedTemporaryFile(dir=exe.parent, delete=False) as f:
            tmp = Path(f.name)
        try:
            shutil.copyfile(source, tmp)
            if dest.exists():
                if dest.read_bytes() != tmp.read_bytes():
                    raise ValueError(f"{dest}: conflicting concurrent runtime")
            else:
                # Windows rename cannot overwrite an existing destination.
                # If a concurrent target already staged it, verify its bytes.
                try:
                    if os.name == "nt":
                        os.rename(tmp, dest)
                    else:
                        os.replace(tmp, dest)
                except FileExistsError:
                    if dest.read_bytes() != tmp.read_bytes():
                        raise ValueError(f"{dest}: conflicting concurrent runtime")
        finally:
            tmp.unlink(missing_ok=True)
    return sorted(seen)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--compiler", required=True, type=Path)
    p.add_argument("--runtime-dir", action="append", type=Path, default=[])
    p.add_argument("--verify-only",action="store_true")
    p.add_argument("--smoke",action="store_true",help="UCI engine only")
    p.add_argument("--net",type=Path)
    a = p.parse_args()
    if os.name != "nt":
        p.error("runtime staging CLI is for Windows builds")
    compiler = a.compiler.resolve(strict=True)
    machine,_ = pe_imports(a.exe)
    triplet = {0x8664:"x86_64",0x14c:"i686",0xaa64:"aarch64"}.get(machine)
    root = Path(os.environ["SystemRoot"])
    sysdir = root/("SysWOW64" if machine==0x14c and (root/"SysWOW64").is_dir() else "System32")
    dirs = [compiler.parent, *a.runtime_dir]
    if triplet:
        dirs.append(compiler.parent.parent/(triplet+"-w64-mingw32")/"bin")
    print("Runtime imports:", ", ".join(stage(a.exe,dirs,sysdir,a.verify_only)))
    if a.smoke:
        env = dict(os.environ, PATH=os.pathsep.join(map(str,(sysdir,root))))
        commands = ["uci"]
        if a.net:
            net = str(a.net.resolve(strict=True))
            if "\n" in net or "\r" in net:
                raise ValueError("invalid net path")
            commands += ["setoption name EvalFile value "+net]
        commands += ["isready","quit"]
        r = subprocess.run([str(a.exe.resolve())], input="\n".join(commands)+"\n",
                           env=env, cwd=a.exe.resolve().parent, capture_output=True,
                           text=True, timeout=60, check=True)
        if "uciok" not in r.stdout.splitlines() or "readyok" not in r.stdout.splitlines() or (a.net and "EvalFile loaded" not in r.stdout):
            raise RuntimeError("UCI smoke failed: "+r.stdout[:2000]+r.stderr[:1000])
        print("UCI smoke passed without compiler PATH")

if __name__ == "__main__":
    main()
