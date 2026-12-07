import os, subprocess, sys
exe=os.environ['BLACKTHINK_EXE']
p=subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
def command(text):
 p.stdin.write(text+'\n');p.stdin.flush()
def until(target):
 lines=[]
 while True:
  line=p.stdout.readline()
  if not line: raise RuntimeError('engine exited before '+target+'; '+p.stderr.read())
  lines.append(line.rstrip())
  if line.rstrip()==target:return lines
command('uci'); lines=until('uciok')
options={name:next((line for line in lines if line.startswith('option name '+name+' ')),None) for name in ('Hash','Move Overhead','Ponder')}
print('uciok=True')
print('options='+','.join(options))
for name,value in [('Hash','128'),('Move Overhead','100'),('Ponder','false')]:
 if options[name] is None: raise RuntimeError('unsupported option '+name)
 command(f'setoption name {name} value {value}')
command('isready');until('readyok');command('position startpos');command('go depth 1')
while True:
 line=p.stdout.readline()
 if not line:raise RuntimeError('engine exited before bestmove')
 if line.startswith('bestmove '):print(line.strip());break
command('quit');p.wait(timeout=3)
print('clean_exit='+str(p.returncode==0))

