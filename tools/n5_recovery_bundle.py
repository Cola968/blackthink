"""Assemble the measured, offline-only W39 executable and its local network."""
from n5_recovery import out, work, net, verify, hashlib, pins, sp, low
from pathlib import Path
import shutil
import zipfile

expected='6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def bundle():
    verify()
    source=out/'syzygy/candidate.exe'
    if digest(source)!=expected:
        raise RuntimeError('unmeasured build')
    folder=out/'N5-WDL15-TB-offline'
    folder.mkdir(exist_ok=True)
    exe=folder/'blackthink.exe'
    weights=folder/'wdl-15.bnn'
    license=folder/'Fathom-LICENSE.txt'
    tables=work/'syzygy-345'
    shutil.copyfile(source,exe)
    shutil.copyfile(net,weights)
    shutil.copyfile(out/'Fathom/LICENSE',license)
    if digest(exe)!=expected or digest(weights)!=pins[net]:
        raise RuntimeError('copy failed')
    commands='\n'.join(['uci',f'setoption name EvalFile value {weights}',
        f'setoption name SyzygyPath value {tables}','setoption name Syzygy50MoveRule value true',
        'setoption name Threads value 1','setoption name Hash value 16',
        'setoption name OwnBook value false','isready'])+'\n'
    result=sp.run([exe],input=commands+'quit\n',text=True,capture_output=True,timeout=10,
                  creationflags=low,check=True)
    for ack in ('uciok','info string EvalFile loaded: hidden 256','info string SyzygyPath loaded','readyok'):
        if ack not in result.stdout.splitlines():
            raise RuntimeError(result.stdout)
    instructions=folder/'OFFLINE.txt'
    instructions.write_text('N5 WDL15 offline experiment on W39. No release approval.\n'
        'Local use only. No live play. Table files are external.\n'
        'Set EvalFile explicitly to avoid classical fallback. Update paths if moved.\n'
        'Use the following UCI setup and check for both load confirmations.\n\n'+commands+
        '\nFathom c9c6fef0dddc05d2e242c183acf5833149ab676d, see Fathom-LICENSE.txt.\n'
        'Frozen search, experimental root probes only. Historical tactical gates failed.\n',
        encoding='utf8')
    manifest=folder/'SHA256SUMS.txt'
    manifest.write_text(''.join(f'{digest(p)}  {p.name}\n' for p in (exe,weights,license,instructions)))
    path=folder.with_suffix('.zip')
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for p in (exe,weights,license,instructions,manifest):
            z.write(p,p.name)
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None or hashlib.sha256(z.read(exe.name)).hexdigest()!=expected:
            raise RuntimeError('bad archive')
    print(path,digest(path))

if __name__=='__main__':
    bundle()
