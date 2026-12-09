"""Small deterministic tests for resume protocol, no match workload."""
import copy,json,tempfile
from pathlib import Path
from match_v18 import atomic_json,validate_checkpoint,fens
m={'protocol':'v18-pairs-v1','net_sha256':'test-only'}
rows=[{'pair':10,'fen':fens[10],'white':'V18-can','black':'V18-base'}, {'pair':10,'fen':fens[10],'white':'V18-base','black':'V18-can'}]
doc={'manifest':m,'games':rows}
assert validate_checkpoint(doc,m,'can',10,2)=={10}
for bad in ['manifest','partial','duplicate','opening','color']:
 d=copy.deepcopy(doc)
 if bad=='manifest':d['manifest']['net_sha256']='wrong'
 elif bad=='partial':d['games'].pop()
 elif bad=='duplicate':d['games'].append(d['games'][0])
 elif bad=='opening':d['games'][0]['fen']=fens[11]
 else:d['games'][0]['black']='V18-can'
 try:validate_checkpoint(d,m,'can',10,2)
 except ValueError:pass
 else:raise AssertionError(bad)
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'state.json'
 atomic_json(p,doc);assert json.loads(p.read_text())==doc
 atomic_json(p,{'manifest':m,'games':[]});assert json.loads(p.read_text())['games']==[]
 assert not p.with_suffix('.tmp').exists()
print('resume: correct pair, five corrupt/mismatched checkpoints rejected, atomic replacement OK')
