"""reference values for server.py check, from the Windows programs: node counts of engines/n14, rows of night/bt_gen17.exe with the package files"""
import sys,json,os,re,subprocess; from pathlib import Path
Q=Path(__file__).resolve().parent; C=Q.parent; sys.path.insert(0,str(Q)); here=Q/'package'; import server as V
V.P=here; os.chdir(here); V.NET=str(here/'net.bnn')
s=subprocess.run([str(C/'engines/n14/blackthink.exe')],input=f'setoption name EvalFile value {(here/"net.bnn").as_posix()}\nbench 18\nquit\n',capture_output=True,text=True).stdout; n=re.findall(r'(?:nodes|Nodes:?) (\d+)',s); assert n
x=dict(nodes=n,rows=V.genrows(Q/'ref-tmp',C/'night/bt_gen17.exe')); import shutil; shutil.rmtree(Q/'ref-tmp'); (here/'expected.json').write_bytes(json.dumps(x).encode()); print(x)
