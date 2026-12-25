#!/usr/bin/env python3
"""Offline CTest parser/gate checks; no full engine build or remote process."""
import argparse,hashlib,importlib.util,pathlib

def checks(m,raw,futility):
    assert hashlib.sha256(raw.encode()).hexdigest()=='94b7311a901fcc436b23ecfecec9a020c4132e8f13fabb9a34f8e7d1852836cd'
    assert hashlib.sha256(futility.encode()).hexdigest()=='8717169c841fe280cc76c55b9e7a23f997ac4901c54aebf35c53d9be0fa60805'
    n=0
    def check(v):
        nonlocal n
        assert v;n+=1
    def reject(f,fragment=None):
        nonlocal n
        try:f()
        except RuntimeError as e:
            if fragment is not None:assert fragment in str(e),str(e)
            n+=1
        else:raise AssertionError('unsafe acceptance '+str(fragment))
    def render(names,overrides={}):
        lines=[]
        for i,name in enumerate(names,1):
            status=overrides.get(name,'Passed')
            lines.append(f'{i}/{len(names)} Test #{m.TESTS.index(name)+1}: {name} ...................'+('   Passed' if status=='Passed' else '***'+status)+'   0.02 sec')
        bad=sum(overrides.get(name,'Passed')!='Passed' for name in names)
        lines.append(f'{round(100*(len(names)-bad)/len(names))}% tests passed, {bad} tests failed out of {len(names)}')
        return '\n'.join(lines)+'\n',8 if bad else 0
    # Actual untouched E099 raw replay, including starred lines that old regex missed.
    old=m.parse_ctest(raw,8,m.TESTS)
    check(len(old)==12 and sum(x['status']=='Passed' for x in old.values())==9)
    check(old['futility_check']['status']=='Not Run' and old['see']['status']=='Failed' and old['nnue']['status']=='Timeout')
    check(old['nnue']['seconds']==20.02)
    check(m.classify_build_futility(2,futility)=='IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK')
    check(m.classify_build_futility(0,'')=='PASS')
    check(m.classify_build_futility(2,'error other')=='UNKNOWN_BUILD_FAILURE')
    normal={x:r for x,r in old.items() if x!='nnue'}; nnue={'nnue':old['nnue']}
    reject(lambda:m.regress_gate('IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK',normal,nnue),'see')
    normal['see']=dict(normal['see'],status='Passed')
    reject(lambda:m.regress_gate('IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK',normal,nnue),'nnue')
    # Genuine PASS still requires the separate original NNUE row.
    normal_good=m.parse_ctest(*render(m.NORMAL),m.NORMAL)
    nnue_good=m.parse_ctest(*render(('nnue',)),('nnue',))
    check(all(v=='Passed' for v in m.regress_gate('PASS',normal_good,nnue_good)['statuses'].values()))
    reject(lambda:m.regress_gate('PASS',normal_good,{}),'all 12')
    # Real narrow fixture blocker can be kept as a blocker, not full PASS.
    normal_macro=m.parse_ctest(*render(m.NORMAL,{'futility_check':'Not Run'}),m.NORMAL)
    gate=m.regress_gate('IDENTICAL_KNOWN_PRIVATE_MACRO_BLOCK',normal_macro,nnue_good)
    check(gate['statuses']['futility_check']=='Not Run' and gate['statuses']['nnue']=='Passed')
    reject(lambda:m.regress_gate('PASS',normal_macro,nnue_good),'futility_check')
    reject(lambda:m.regress_gate('UNKNOWN_BUILD_FAILURE',normal_macro,nnue_good),'unknown futility')
    crash=m.parse_ctest(*render(('nnue',),{'nnue':'Exception: SegFault'}),('nnue',))
    check(crash['nnue']['status']=='Exception: SegFault')
    reject(lambda:m.regress_gate('PASS',normal_good,crash),'nnue')
    # Missing and duplicate rows, invalid counts, malformed result lines and summary/return mismatches.
    rows=raw.splitlines()
    reject(lambda:m.parse_ctest('\n'.join(x for x in rows if '8/12 Test' not in x),8,m.TESTS),'coverage')
    dup=raw+'\n'+next(x for x in rows if '8/12 Test' in x)+'\n'
    reject(lambda:m.parse_ctest(dup,8,m.TESTS),'duplicate')
    reject(lambda:m.parse_ctest(raw.replace('8/12 Test','8/13 Test'),8,m.TESTS),'count')
    reject(lambda:m.parse_ctest(raw.replace('20.02 sec','20.02 apples'),8,m.TESTS),'malformed')
    reject(lambda:m.parse_ctest(raw.replace('3 tests failed out of 12','2 tests failed out of 12'),8,m.TESTS),'summary')
    reject(lambda:m.parse_ctest(raw,0,m.TESTS),'return')
    reject(lambda:m.parse_ctest(raw.replace('75% tests passed, 3 tests failed out of 12',''),8,m.TESTS),'summary')
    reject(lambda:m.parse_ctest(raw,8,m.NORMAL),'count')
    # Capturing an overall timeout in the parent wrapper is not a complete CTest result.
    reject(lambda:m.parse_ctest('TIMEOUT\n',124,('nnue',)),'coverage')
    check(m.NNUE_TIMEOUT==300 and len(m.FENS)==len(set(m.FENS))==24)
    return n

def main():
    a=argparse.ArgumentParser()
    a.add_argument('harness',type=pathlib.Path);a.add_argument('raw_ctest',type=pathlib.Path);a.add_argument('raw_futility',type=pathlib.Path)
    z=a.parse_args()
    spec=importlib.util.spec_from_file_location('remote_upper_gate_v2',z.harness);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    n=checks(m,z.raw_ctest.read_text(),z.raw_futility.read_text())
    print(n,'parser/gate checks PASS')
if __name__=='__main__':main()
