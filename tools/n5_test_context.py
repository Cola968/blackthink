"""Red/green test for experimental histories on Windows, without changing defaults."""
import shutil
from n5_recovery import root, out, work, sp, low

def check(baseline):
    stage=out/('red' if baseline else 'green')
    stage.mkdir(exist_ok=True)
    src=stage/'src'
    shutil.copytree(root/'src',src,dirs_exist_ok=True)
    if baseline:
        (src/'search.cpp').write_bytes(sp.check_output([
            'git','-c','safe.directory='+root.as_posix(),'-C',root,'show','07dd945:src/search.cpp']))
    path=src/'search.hpp'
    text=path.read_text()
    for flag in ('corr_hist','cont_hist'):
        name='static constexpr int '+flag+' = 0;'
        if text.count(name)!=1:
            raise ValueError(flag)
        text=text.replace(name,name.replace('= 0','= 1'))
    path.write_text(text)
    binary=stage/'context.exe'
    clang=work/'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'
    units='position movegen eval see tt nnue sha256 evaluator search'.split()
    sp.run([clang,'-std=c++20','-O2','-static','-pthread','-I'+str(src),'-Wl,--stack,33554432',
            '-Wl,--threads=1',root/'tests/test_n5_search_context.cpp',
            *[src/(name+'.cpp') for name in units],'-o',binary],check=True,creationflags=low)
    result=sp.run([binary],capture_output=True,text=True,creationflags=low)
    print(stage.name,result.returncode,result.stdout,flush=True)
    expected='evasion 0 fail-low capture 0 fail-low quiet 1' if baseline else 'evasion 1 fail-low capture 1 fail-low quiet 1'
    if result.returncode!=int(baseline) or result.stdout.strip()!=expected:
        raise RuntimeError(result)

if __name__=='__main__':
    check(True)
    check(False)
