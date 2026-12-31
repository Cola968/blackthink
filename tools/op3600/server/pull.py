"""on the owner's PC: fetch finished files and small results from the server, verify the checksums, never overwrite. pull.py USER@HOST KEYFILE   -> server/received/"""
import hashlib,subprocess,sys; from pathlib import Path
H,K=sys.argv[1:3]; D=Path(__file__).resolve().parent/'received'; D.mkdir(exist_ok=True); S=['-i',K,'-o','BatchMode=yes','-o','ConnectTimeout=20']; ssh=lambda c: subprocess.run(['ssh',*S,H,c],capture_output=True,text=True,check=True).stdout
new=bad=0
for l in ssh("cd bt && find finished -name '*.tar'").split():
    t=D/l
    if t.exists(): continue
    t.parent.mkdir(parents=True,exist_ok=True); h=ssh(f"cat 'bt/{l}.sha256'").strip(); p=Path(str(t)+'.part'); subprocess.run(['scp',*S,'-q',f'{H}:bt/{l}',str(p)],check=True)
    if hashlib.sha256(p.read_bytes()).hexdigest()==h: p.replace(t); new+=1
    else: p.unlink(); bad+=1
q=D/'results'; q.mkdir(exist_ok=True)
for l in ssh("cd bt && find results -maxdepth 2 -type f \\( -name '*.json*' -o -name '*.log' -o -name '*.txt' -o -name 'games.pgn' \\) -size -200M").split(): t=q/l.replace('/','__'); subprocess.run(['scp',*S,'-q',f'{H}:bt/{l}',str(t)],check=True)
print('new',new,'damaged (fetched again next time)',bad)
