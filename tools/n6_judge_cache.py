"""Per-run exact reference-query memoization; no persistent or cross-teacher cache."""
class JudgeCache:
    def __init__(self):
        self.values = {}
        self.hits = self.misses = 0

    def get(self, fen, nodes, root, evaluate):
        key = (fen, nodes, root)
        if key in self.values:
            self.hits += 1
            return self.values[key]
        value = evaluate()
        self.values[key] = value
        self.misses += 1
        return value

    def stats(self):
        return {"hits":self.hits,"misses":self.misses,"unique":len(self.values)}

def adjudicate(choices, evaluate):
    """Same reference thresholds and final max as original judge; evaluate(nodes, move)."""
    best = evaluate(100000,None)
    initial = {m:evaluate(100000,m) for m in choices}
    if max(best,*initial.values())-min(initial.values()) >= 120:
        best = evaluate(500000,None)
        values = {m:evaluate(500000,m) for m in choices}
    else:
        values = initial
    return max(best,*values.values()), values
