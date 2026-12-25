# profile/measure run: fixed depth on committed openings with the MAX-A2 options; prints "nodes seconds"
import sys, time, chess, chess.engine
engine, net, book, n, depth, skip = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
opts = dict(PawnHist=1, ContHist=1, CaptHist=1, BadCaptOrder=2, IIR=1, TTEval=2, Razor=1, LmrAdapt=1, LmrHist=1, HistPrune=1, FutLmr=1, EvalFile=net, Hash=64)
e = chess.engine.SimpleEngine.popen_uci(engine); e.configure(opts)
lines = [l for l in open(book).read().split('\n') if l and l[0] != '#'][skip:skip + n]
nodes, start = 0, time.time()
for line in lines:
    b = chess.Board()
    for m in line.split():
        b.push_uci(m)
    nodes += e.analyse(b, chess.engine.Limit(depth=depth), game=object())['nodes']
print(nodes, round(time.time() - start, 3)); e.quit()
