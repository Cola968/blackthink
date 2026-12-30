#!/usr/bin/env python3
"""P0 smoke: raw zero-row lift, synthetic signed weights/overflow/corrupt loader, UCI parity.
No training; use only own frozen G3 net shape and synthetic FENs. Output directory must not exist.
"""
import argparse,hashlib,pathlib,random,re,struct,subprocess
def bte0(raw,rows):
    assert raw[:4]==b'BTN4' and hashlib.sha256(raw[48:]).digest()==raw[16:48]
    H,L1,L2=struct.unpack_from('<III',raw,4)
    assert len(rows)==2*44*16*2 and (H,L1,L2)==(768,16,32)
    offset=(6144+1)*H*2
    pay=raw[48:48+offset]+rows+raw[48+offset:]
    return b'BTE0'+raw[4:16]+hashlib.sha256(pay).digest()+pay
def uci(binary,clock_net,verify=False,depth=5):
    q=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
    def send(s): q.stdin.write(s+'\n');q.stdin.flush()
    def until(pred):
        lines=[]
        for l in q.stdout:
            lines.append(l.strip())
            if pred(l): return lines
        raise RuntimeError(f'engine exited: {lines[-8:]}')
    try:
        send('uci'); until(lambda l:l.startswith('uciok'))
        send('setoption name EvalFile value '+str(clock_net))
        send('isready'); lines=until(lambda l:l.startswith('readyok'))
        loaded=any('EvalFile loaded: hidden 768' in l for l in lines)
        if not loaded: return False,lines
        send('setoption name Threads value 1')
        send('setoption name Hash value 64')
        if verify:send('setoption name DiagVerifyAcc value true')
        fens=['8/5k2/8/8/PP6/P7/8/K7 w - - 0 1',
              '8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1',
              '8/5p2/5k2/3P4/8/8/8/K7 w - - 0 1',
              '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2',
              '4k3/P7/8/8/8/8/8/4K3 w - - 0 1',
              'r3k2r/pp3ppp/8/8/3P4/8/PP3PPP/R3K2R w KQkq - 0 1',\n              '8/7k/8/8/8/2BNQ3/8/K7 w - - 0 1',\n              '8/7k/8/8/8/3NN3/1RR5/K7 w - - 0 1']
        import chess
        assert all(chess.Board(fen).is_valid() for fen in fens)
        results=[]
        for fen in fens:
            send('ucinewgame');send('position fen '+fen);send('go depth '+str(depth))
            lines=until(lambda l:l.startswith('bestmove '))
            record=[]
            for l in lines:
                if l.startswith('info depth '):
                    score=re.search(r'score (?:cp|mate) -?\d+(?: (?:upperbound|lowerbound))?',l)
                    nodes=re.search(r'\bnodes (\d+)',l)
                    pv=re.search(r'\bpv (.*)$',l)
                    if score and nodes:record.append((score.group(),nodes.group(1),pv.group(1) if pv else ''))
            assert record, lines
            results.append((record,lines[-1]))
        if verify:
            send('accmismatch'); a=until(lambda l:'info string accmismatch ' in l)
            assert a[-1]=='info string accmismatch 0',a
        return True,results
    finally:
        try:send('quit')
        except BrokenPipeError:pass
        q.wait(timeout=5)

def eval_gate(binary,net):
    import chess
    q=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
    def send(s):q.stdin.write(s+'\n');q.stdin.flush()
    def until(pred):
        lines=[]
        for l in q.stdout:
            lines.append(l.strip())
            if pred(l):return lines
        raise RuntimeError(lines[-8:])
    try:
        send('uci');until(lambda l:l.startswith('uciok'))
        send('setoption name EvalFile value '+str(net));send('isready')
        assert any('EvalFile loaded: hidden 768' in l for l in until(lambda l:l.startswith('readyok')))
        fens=[chess.STARTING_FEN,'8/7k/8/8/8/3NN3/1RR5/K7 w - - 0 1',
              '8/7k/8/8/8/2BNQ3/8/K7 w - - 0 1','8/5k2/8/8/PP6/P7/8/K7 w - - 0 1']
        results=[]
        for fen in fens:
            assert chess.Board(fen).is_valid()
            send('position fen '+fen);send('eval')
            line=until(lambda l:'(side to move, NNUE)' in l)[-1]
            results.append(int(re.search(r'info string eval (-?\d+) ',line).group(1)))
        return results
    finally:
        try:send('quit')
        except BrokenPipeError:pass
        q.wait(timeout=5)

def main():
    a=argparse.ArgumentParser()
    for k in ('old_engine','new_engine','g3','out'):a.add_argument(k,type=pathlib.Path)
    o=a.parse_args();out=o.out.resolve();out.mkdir(exist_ok=False)
    raw=o.g3.read_bytes();assert hashlib.sha256(raw).hexdigest()=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
    rng=random.Random(3700); rows=struct.pack('<%dh'%(2*44*16),*(rng.randint(-512,512) for _ in range(2*44*16)))
    zero=bte0(raw,bytes(2*44*16*2));rand=bte0(raw,rows)
    badpos=bte0(raw,struct.pack('<h',8129)+bytes(2*44*16*2-2))
    badneg=bte0(raw,struct.pack('<h',-8129)+bytes(2*44*16*2-2))
    cases={'el-zero.bnn':zero,'el-random.bnn':rand,'el-badpos.bnn':badpos,
           'el-badneg.bnn':badneg,'el-truncated.bnn':zero[:-1]}
    for n,b in cases.items():(out/n).write_bytes(b)
    ref=uci(o.old_engine.resolve(),o.g3.resolve()); old_on_new=uci(o.new_engine.resolve(),o.g3.resolve())
    z=uci(o.new_engine.resolve(),out/'el-zero.bnn',True)
    assert ref[0] and old_on_new[0] and z[0] and ref[1]==old_on_new[1]==z[1],(ref,old_on_new,z)
    r=uci(o.new_engine.resolve(),out/'el-random.bnn',True); assert r[0]
    a=eval_gate(o.new_engine.resolve(),o.g3.resolve());b=eval_gate(o.new_engine.resolve(),out/'el-random.bnn')
    assert a[:2]==b[:2],(a,b)
    print('static NPM >=16 gate parity, NPM<16 descriptor probe',a,b)
    for n in ('el-badpos.bnn','el-badneg.bnn','el-truncated.bnn'):
        assert not uci(o.new_engine.resolve(),out/n)[0],n
    print('PASS 8 synthetic depth5 node/score/PV equality, random extra cache verification and 3 malformed nets rejected')
if __name__=='__main__':main()
