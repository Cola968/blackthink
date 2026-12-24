import subprocess, sys, time
eng=sys.argv[1]; n=int(sys.argv[2])
p=subprocess.Popen([eng],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
def wl(): return p.stdout.readline().decode().rstrip()
p.stdin.write(b"uci\nisready\n"); 
while wl()!="readyok": pass
anom=0
for i in range(n):
    p.stdin.write(b"position startpos moves e2e4\ngo nodes 30\n")
    got=[]
    while True:
        l=wl(); got.append(l)
        if l.startswith("bestmove"): break
    # expected: info lines then exactly one bestmove; next command must see none left
    if sum(1 for g in got if g.startswith("bestmove"))!=1: anom+=1
p.stdin.write(b"isready\n")
extra=[]
while True:
    l=wl()
    if l=="readyok": break
    extra.append(l)
print("searches",n,"extra lines before readyok:",len(extra),extra[:3])
p.stdin.write(b"quit\n")
