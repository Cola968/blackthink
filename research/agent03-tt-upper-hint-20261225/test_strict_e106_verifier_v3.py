#!/usr/bin/env python3
import types,pathlib,copy,hashlib,json,sys
src=pathlib.Path(sys.argv[1]).read_text()
m=types.ModuleType('v3');exec(compile(src,'strict_v3.py','exec'),m.__dict__)
chess=m.pinned_chess();n=0
def check(x):
 global n
 assert x;n+=1
def reject(f):
 global n
 try:f()
 except (RuntimeError,ValueError,TypeError):n+=1
 else:raise AssertionError('unsafe acceptance '+str(n))
base=m.BASE_DIR;build=pathlib.Path('/tmp/AG03-DRAFT/candidate-build')
for t in m.TESTS:
 b=(base/('base-test-'+t+'.log')).read_bytes();c=b.replace(str(base/'base-build').encode(),str(build).encode());check(m.compare_suite(t,b,c,build,1 if t=='nnue' else 0))
 if t!='see':reject(lambda:m.compare_suite(t,b,c.splitlines()[-1]+bytes([10]),build,1 if t=='nnue'else 0))
b=(base/'base-test-search.log').read_bytes();c=b.replace(b'(169 ms)',b'(170 ms)');assert b!=c;check(m.compare_suite('search',b,c,build,0));reject(lambda:m.compare_suite('search',b,b.replace(b'(169 ms)',b'(251 ms)'),build,0))
rows=[];raw={}
for i,f in enumerate(m.PIN['fens']):
 board=chess.Board(f);move=next(iter(board.legal_moves)).uci();r=['50000','5','0',move,'12345','50001',move]
 for arm in ('base','candidate'):
  rows.append({'fen_id':i,'arm':arm,'mode':0,'nodes_limit':50000,'result':r.copy(),'counts':[0]*5});raw[i,arm]=('RESULT'+chr(9)+chr(9).join(r)+chr(10)+'COUNTS'+chr(9)+chr(9).join(['0']*5)+chr(10)).encode()
check(m.validate_rows(rows,raw,chess)=='24_OF_24_OFF_EXACT_FIELDS_AND_INDEPENDENT_LEGAL_PV');
for k,val in [('mode',False),('nodes_limit',50000.0),('fen_id',False),('counts',[False]*5),('counts',[0.0]*5)]:
 z=copy.deepcopy(rows);z[1][k]=val;reject(lambda:m.validate_rows(z,raw,chess))
for j,val in [(2,'nan'),(2,'32001'),(4,str(2**64)),(4,'-1'),(4,'1.2'),(6,'a1a8')]:
 z=rows[0]['result'].copy();z[j]=val;txt=('RESULT'+chr(9)+chr(9).join(z)+chr(10)+'COUNTS'+chr(9)+chr(9).join(['0']*5)+chr(10)).encode();reject(lambda:m.parse_result(txt,m.PIN['fens'][0],chess))
z=rows[0]['result'][:6];txt=('RESULT'+chr(9)+chr(9).join(z)+chr(10)+'COUNTS'+chr(9)+chr(9).join(['0']*5)+chr(10)).encode();reject(lambda:m.parse_result(txt,m.PIN['fens'][0],chess));reject(lambda:m.validate_rows(rows[:-1],raw,chess));z=copy.deepcopy(rows);z[0]['result'][4]='12346';reject(lambda:m.validate_rows(z,raw,chess))
plan=m.records_for(pathlib.Path('/tmp/AG03-DRAFT'));check(len([k for k in plan if k.startswith('candidate-test-')])==12 and len([k for k in plan if k.startswith('search-')])==48 and plan['candidate-real-uci']['stdin_sha'] is not None)
for f,h in m.PIN['base_build_sha'].items():assert m.sha(base/'base-build'/f)==h
check(len(m.PIN['base_build_sha'])==11)
for f,h in m.OLD_BLOBS.items():
 p=m.E106_DIR/'old'/f;a=p.read_bytes();assert hashlib.sha1(b'blob '+str(len(a)).encode()+b'\0'+a).hexdigest()==h
check(len(m.OLD_BLOBS)==22)
p=plan['candidate-compile-position'];ex=pathlib.Path(m.TOOL_PINS['g++'][0]);cmd={'name':'candidate-compile-position','argv':p['argv'],'cwd':p['cwd'],'exit':0,'pid':123,'started_utc':'2026-12-26T01:00:00+00:00','ended_utc':'2026-12-26T01:00:01+00:00','log_sha':'a'*64,'output_sha':'b'*64,'stdin_sha':None,'exec_path':str(ex),'exec_sha':m.TOOL_PINS['g++'][1]};check(m.validate_command_fields(cmd,p,cmd['name']))
for field,val in [('argv',p['argv']+['-fno-inline']),('cwd','/tmp/other'),('exit',False),('exit',0.0),('pid',True),('exec_path','/usr/bin/other'),('exec_sha','a'*64),('log_sha','abc'),('stdin_sha','b'*64)]:
 z=copy.deepcopy(cmd);z[field]=val;reject(lambda:m.validate_command_fields(z,p,cmd['name']))
print(n,'hardened offline checks PASS');print(hashlib.sha256(src.encode()).hexdigest())