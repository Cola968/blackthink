"""Native replay smoke: isolation, reproducibility, legal-input failure."""
import subprocess,sys
engine,net=sys.argv[1:3]
a=b'0 e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6\n'
b=b'1 d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7\n'
def run(mode,rows,check=True):
    return subprocess.run([engine,'label-soft-pilot',net,'16',mode,'4'],input=rows,capture_output=True,check=check)
for mode in ('fresh40','warm40','warm7','hard7','spike','spike-narrow','spike-predict'):
    joint=run(mode,a+b).stdout
    assert joint==run(mode,a).stdout+run(mode,b).stdout
    assert joint==run(mode,a+b).stdout
    assert len(joint.splitlines())==8
    for row in joint.splitlines():
        _,_,_,depth,move,nodes,spike,soft=row.decode().split('\t')
        assert int(depth)>0 and int(nodes)>0 and len(move) in (4,5)
    assert run(mode,b'0 e2e5 e7e5 g1f3 b8c6 f1b5\n',False).returncode!=0
    assert run(mode,b+a,False).returncode!=0
print('all seven modes: per-game reset, determinism, illegal move and ID rejection passed')
