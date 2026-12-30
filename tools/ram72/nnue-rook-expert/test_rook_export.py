#!/usr/bin/env python3
"""EVAL_ONLY actual G3 BTN4 -> BTRX copy/zero/marker and negative tests.
No training. Requires already built isolated engine. All generated positions are
synthetic technical probes, not labels, and must be excluded from future training.
"""
import argparse,hashlib,pathlib,re,struct,subprocess
import chess
def need(x,msg):
    if not x:raise RuntimeError(msg)
def copy_tail(blob):
    m,H,l1,l2=struct.unpack_from('<4sIII',blob)
    need(m==b'BTN4' and H==768 and l1==16 and l2==32 and hashlib.sha256(blob[48:]).digest()==blob[16:48],'not valid G3 BTN4')
    p=48+(6144+1)*H*2+8*H*16+8*16*4
    chunks=[]
    for n in (1024,32,32,1):
        chunks.append(blob[p+n*4:p+2*n*4]);p+=8*n*4
    need(p==len(blob),'bad original length')
    return b''.join(chunks)
def image(blob,tail):
    p=blob[48:]+tail
    return b'BTRX'+blob[4:16]+hashlib.sha256(p).digest()+p
def fix(blob):
    return blob[:16]+hashlib.sha256(blob[48:]).digest()+blob[48:]
def route(b):
    return len(b.pieces(chess.ROOK,True))==len(b.pieces(chess.ROOK,False))==1 and bool(b.pawns) and not (b.knights|b.bishops|b.queens)
def probes():
    fens=[
        chess.STARTING_FEN,
        '6k1/8/8/8/2p5/8/P4R2/6Kr w - - 0 1',
        '6k1/8/8/8/8/8/R7/6Kr w - - 0 1',
        '6k1/P7/8/8/8/8/R7/6Kr w - - 0 1',
        '6k1/8/8/8/8/8/2p5/2R1K2r w - - 0 1',
        '6k1/8/8/8/8/2B5/RP6/6Kr w - - 0 1',
        '6k1/8/8/8/8/8/RP5R/6Kr w - - 0 1',
        '6k1/8/8/8/8/8/RP6/6K1 w - - 0 1',
        '6k1/8/8/8/8/8/RP5r/6K1 b - - 0 1',
        '4k3/8/8/3pP3/8/8/R6r/4K3 w - d6 0 2',
        '7k/P7/r7/8/8/8/2R5/4K3 w - - 0 1',
        '7k/8/8/8/7r/8/1pR5/4K3 w - - 0 1',
        '7k/8/8/8/8/8/1pRr4/4K3 w - - 0 1',
        '7k/8/8/8/7r/8/1pRb4/4K3 w - - 0 1',
        '7k/8/8/8/8/8/p1R5/r3K3 w - - 0 1',
        '7k/8/8/8/8/8/p1R5/r3K3 b - - 0 1',
        '7k/8/8/8/8/8/1pR5/r3K3 w - - 0 1',
        '7k/8/8/8/8/8/1pR5/r3K3 b - - 0 1',
    ]
    boards=[chess.Board(f) for f in fens];bs=[b for b in boards if b.is_valid()]
    before=len(bs); flags=set()
    for b in bs[:]:
        for m in b.legal_moves:
            if b.is_capture(m) or m.promotion or b.piece_type_at(m.from_square)==chess.PAWN:
                c=b.copy(stack=False);c.push(m);need(c.is_valid(),'illegal child');bs.append(c)
                if route(b) and not route(c): flags.add('exit')
                if not route(b) and route(c): flags.add('entry')
                if m.promotion and route(b) and not route(c): flags.add('promotion_exit')
                if b.is_en_passant(m): flags.add('ep')
                if b.is_capture(m) and route(b) and not route(c) and not c.pawns:flags.add('last_pawn')
    need(len(bs)>before and flags >= {'exit','entry','promotion_exit','ep','last_pawn'},'missing legal transitions '+str(flags))
    return list({v.fen():v for b in bs for v in (b,b.mirror(),b.transform(chess.flip_horizontal))}.values())
def evals(engine,net,bs,valid=True):
    cmd='uci\nsetoption name EvalFile value '+str(net)+'\nisready\n'
    cmd+=''.join('position fen '+b.fen()+'\neval\n' for b in bs)+'quit\n'
    p=subprocess.run([str(engine)],input=cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    if not valid:
        need('EvalFile rejected' in p.stdout,'corrupt net accepted '+net.name);return
    need(p.returncode==0 and 'EvalFile rejected' not in p.stdout,'valid network rejected '+net.name+'\n'+p.stdout[:4000])
    x=[int(v) for v in re.findall(r'info string eval (-?\d+) \(side to move, NNUE\)',p.stdout)]
    need(len(x)==len(bs),'missing NNUE eval '+net.name)
    return x
def main():
    p=argparse.ArgumentParser();p.add_argument('--engine',type=pathlib.Path,required=True);p.add_argument('--parent',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);o=p.parse_args()
    o.out.mkdir(exist_ok=False);blob=o.parent.read_bytes();tail=copy_tail(blob);need(len(tail)==4356,'tail size')
    paths={}
    def write(name,data):
        n=o.out/(name+'.bnn');n.write_bytes(data);paths[name]=n.resolve()
    write('copied',image(blob,tail));write('zero',image(blob,bytes(len(tail))))
    # Marker is zero late weights, scalar final bias = 0.25 => exactly 100cp.
    write('marker',image(blob,bytes(len(tail)-4)+struct.pack('<f',.25)))
    data=paths['copied'].read_bytes();write('truncated',data[:-1]);write('extra',data+b'\0')
    v=bytearray(data);v[-1]^=1;write('bad_sha',v)
    write('nan',fix(data[:-4]+struct.pack('<f',float('nan'))))
    write('huge',fix(data[:-4]+struct.pack('<f',1e30)))
    bs=probes();a=evals(o.engine.resolve(),o.parent.resolve(),bs);c=evals(o.engine.resolve(),paths['copied'],bs)
    z=evals(o.engine.resolve(),paths['zero'],bs);m=evals(o.engine.resolve(),paths['marker'],bs)
    need(a==c,'copied tail parity mismatch')
    k=0
    for b,x,y,q in zip(bs,a,z,m):
        r=route(b);k+=r
        need(y==(0 if r else x) and q==(100 if r else x),'route mismatch '+b.fen())
    for name in ('truncated','extra','bad_sha','nan','huge'):evals(o.engine.resolve(),paths[name],[],False)
    (o.out/'eval-only-fens.txt').write_text('\n'.join(b.fen() for b in bs)+'\n')
    print(f'EVAL_ONLY PASS {len(bs)} probes ({k} routed); copied parity exact, zero/marker route exact, five malformed exports rejected. No training.')
if __name__=='__main__':main()
