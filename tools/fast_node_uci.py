"""Opt-in fixed-node Blackthink UCI transport. Not a clock-match runner."""
import queue
import re
import subprocess
import threading
import time
from types import SimpleNamespace
import chess

class FastNodeEngine:
    def __init__(self, path, timeout=30):
        self.timeout=timeout
        self.game=None
        self.lines=queue.Queue()
        self.process=subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1)
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()
        try:
            self._send("uci")
            lines=self._until("uciok")
            if not any(x.startswith("id name Blackthink") for x in lines):
                raise ValueError("fast transport supports Blackthink only")
            self.options={}
            for line in lines:
                m=re.match(r"option name (.+?) type (\w+)(.*)$",line)
                if m:self.options[m[1].lower()]=(m[1],m[2],m[3])
        except BaseException:
            self.quit()
            raise

    def _read(self):
        try:
            for line in self.process.stdout:
                line=line.strip()
                # Search info is not consumed by the ordinary INFO_NONE runner.
                if not line.startswith("info ") or line.startswith("info string "):
                    self.lines.put(line)
        finally:
            self.lines.put(None)

    def _send(self, text):
        if "\r" in text or "\n" in text:raise ValueError("newline in UCI command")
        self.process.stdin.write(text+"\n")
        self.process.stdin.flush()

    def _until(self, token):
        deadline=time.monotonic()+self.timeout
        data=[]
        while True:
            left=deadline-time.monotonic()
            if left<=0:raise TimeoutError("UCI timeout: "+token)
            try:line=self.lines.get(timeout=left)
            except queue.Empty:raise TimeoutError("UCI timeout: "+token) from None
            if line is None:raise RuntimeError("engine exited before "+token)
            data.append(line)
            if line.split(None,1)[0:1]==[token]:return data

    def configure(self, opts):
        opts={k.lower():v for k,v in opts.items()}
        for name,value in (("ponder",False),("ownbook",False),("syzygypath",""),("threads",1)):
            if name in opts and opts[name]!=value:
                raise ValueError(f"{name} must be {value!r} for fast fixed-node matches")
            if name in self.options:opts[name]=value
        if "evalfile" not in opts or not opts["evalfile"]:
            raise ValueError("an explicit own EvalFile is required")
        for low,v in opts.items():
            if low not in self.options:raise ValueError("unknown UCI option: "+low)
            name,kind,tail=self.options[low]
            if kind=="spin":
                if type(v) is not int:raise ValueError("spin requires integer")
                m=re.search(r" min (-?\d+) max (-?\d+)",tail)
                if not m or not int(m[1])<=v<=int(m[2]):raise ValueError("spin out of range")
            elif kind=="check":
                if type(v) is not bool:raise ValueError("check requires bool")
            elif kind=="combo":
                if str(v) not in re.findall(r" var ([^ ]+)",tail):raise ValueError("invalid combo")
            elif kind!="string":raise ValueError("unsupported fast UCI option "+name)
            self._send("setoption name "+name+" value "+(str(v).lower() if isinstance(v,bool) else str(v)))
        self._send("isready")
        info=self._until("readyok")
        if not any(x.startswith("info string EvalFile loaded:") for x in info):
            raise ValueError("engine did not confirm own network load")

    def play(self,board,limit,game):
        if (type(board) is not chess.Board or board.chess960 or
            not limit.nodes or any(getattr(limit,k,None) is not None for k in
                ("white_clock","black_clock","time","depth","mate"))):
            raise ValueError("only standard fixed-node games supported")
        if game is not self.game:
            if board.root().fen()!=chess.STARTING_FEN:raise ValueError("requires startpos")
            self._send("ucinewgame")
            self._send("isready")
            self._until("readyok")
            self.game=game
        history=" ".join(m.uci() for m in board.move_stack)
        self._send("position startpos"+(" moves "+history if history else ""))
        self._send(f"go nodes {limit.nodes}")
        tokens=self._until("bestmove")[-1].split()
        if len(tokens)<2:raise ValueError("missing bestmove")
        return SimpleNamespace(move=board.parse_uci(tokens[1]))

    def quit(self):
        try:
            if self.process.poll() is None:
                self._send("quit")
                self.process.wait(timeout=2)
        except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
            if self.process.poll() is None:self.process.kill()
            self.process.wait()
        finally:
            if self.process.stdin:self.process.stdin.close()
            if self.process.stdout:self.process.stdout.close()
            self.reader.join(timeout=2)
