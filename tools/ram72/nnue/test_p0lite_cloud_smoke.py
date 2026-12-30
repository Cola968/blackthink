"""EVAL_ONLY P0-Lite legal zero/nonzero and malformed payload technical smoke."""
import pathlib,hashlib,struct,random,sys
from test_p0_g3_legal import uci
p=pathlib.Path(__file__).parent.resolve()
r=p.parent/'night/handover-g3';base=r/'g3-e04.bnn';raw=base.read_bytes();assert hashlib.sha256(raw).hexdigest()=='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
H,L1,L2=struct.unpack_from('<III',raw,4);assert (H,L1,L2)==(768,16,32);off=(6144+1)*H*2
def btpl(extra):
 assert len(extra)==21504
 payload=raw[48:48+off]+extra+raw[48+off:];return b'BTPL'+raw[4:16]+hashlib.sha256(payload).digest()+payload
d=p/'p0lite-smoke-20261230';d.mkdir(exist_ok=False)
rng=random.Random(3700);zero=btpl(bytes(21504));rnd=btpl(struct.pack('<10752h',*(rng.randint(-80,80) for i in range(10752))))
bad=btpl(struct.pack('<h',8129)+bytes(21502));corrupt=bytearray(zero);corrupt[-1]^=1
for n,b in [('zero.bnn',zero),('random.bnn',rnd),('bad.bnn',bad),('truncated.bnn',zero[:-1]),('corrupt.bnn',corrupt)]: (d/n).write_bytes(b)
exe=p/'p0lite-build/blackthink'
a=uci(r/'build/blackthink-original',base);b=uci(exe,base);z=uci(exe,d/'zero.bnn',True)
assert a[0] and b[0] and z[0] and a[1]==b[1]==z[1]
rr=uci(exe,d/'random.bnn',True);assert rr[0]
for n in ('bad.bnn','truncated.bnn','corrupt.bnn'):assert not uci(exe,d/n)[0]
print('PASS 6 legal zero exact nodes/score/PV, bounded nonzero cache vs recomputation, 3 malformed nets rejected')
