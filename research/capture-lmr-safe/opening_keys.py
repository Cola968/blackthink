"""Network-visible position identity, conservative symmetric equivalence."""
import chess, hashlib, struct
def key(b):
    pieces=sorted(b.piece_map().items())
    nib=bytearray(16)
    for k,(_,p) in enumerate(pieces):
        code=(0 if p.color else 6)+(p.piece_type-1)
        nib[k//2]|=code<<(4*(k%2))
    return struct.pack("<Q",int(b.occupied))+bytes(nib)+bytes([0 if b.turn else 1])
def canonical(b):
    return min(key(b),key(b.transform(chess.flip_horizontal)),key(b.mirror()),key(b.mirror().transform(chess.flip_horizontal)))
def digest(b):return hashlib.sha256(canonical(b)).hexdigest()
