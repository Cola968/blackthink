"""Independent square-set oracle for own Blackthink research head."""
FEATURES=32
RES_Q=8
MAX_WEIGHT=512
def extract(white,black):
    def squares(board): return {(s%8,s//8) for s in range(64) if board>>s&1}
    w,b=squares(white),squares(black)
    if w&b or max(len(w),len(b))>8 or any(r not in range(1,7) for _,r in w|b):
        raise ValueError("invalid pawn bitboards")
    def counts(own,enemy,side):
        # Normalize advancement by ranks, no file orientation needed.
        turn=lambda x: (x[0],x[1] if side==0 else 7-x[1])
        a={turn(x) for x in own}; z={turn(x) for x in enemy}; y=[0]*32
        for f,r in sorted(a):
            k=0 if r in (1,2) else 1 if r in (3,4) else 2 if r==5 else 3
            support=sum((f+j,r-1) in a for j in (-1,1))
            same=int((f+1,r) in a)
            contact=sum((f+j,r+1) in z for j in (-1,1))
            blocked=int((f,r+1) in z)
            passed=int(not any(abs(g-f)<=1 and h>r for g,h in z))
            isolated=int(not any(abs(g-f)==1 for g,h in a))
            own_ahead=int(any(g==f and h>r for g,h in a))
            values=(support,same,contact,blocked,passed,passed*(support>0),isolated,own_ahead)
            for i,v in enumerate(values):y[4*i+k]+=v
        return y
    return tuple(x-y for x,y in zip(counts(w,b,0),counts(b,w,1)))
def score(x,w,black_stm=False):
    if len(w)!=FEATURES or any(abs(z)>MAX_WEIGHT for z in w): raise ValueError("bad weights")
    s=sum(a*b for a,b in zip(x,w))
    cp=min(128,abs(s)//RES_Q)*(1 if s>=0 else -1)
    return -cp if black_stm else cp

def flip(board,file=False,rank=False):
    return sum(1<<(s^(7 if file else 0)^(56 if rank else 0)) for s in range(64) if board>>s&1)

def bb(coords):
    return sum(1<<(f+8*r) for f,r in coords)
