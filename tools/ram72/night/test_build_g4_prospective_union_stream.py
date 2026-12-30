"""Pure synthetic streaming union tests, no filesystem writes or real data."""
import hashlib,io,struct,numpy as np
import build_g4_prospective_union_stream as u
def reject(fn):
 try:fn()
 except (ValueError,AssertionError):return
 raise AssertionError('unsafe input accepted')
def run():
 a=np.array([0,2,4,8,11,2**64-1],dtype='<u8');b=np.array([1,2,3,4,7,8,10,2**64-1],dtype='<u8');c=np.array([0,3,6,8,9,10],dtype='<u8')
 expected=np.unique(np.concatenate([a,b,c]));h=hashlib.sha256(expected.tobytes()).hexdigest()
 for size in (1,2,3,4,17):
  z=list(u.chunks([a,b,c],size));assert np.array_equal(np.concatenate(z),expected)
  f=io.BytesIO();assert u.stream([a,b,c],size,f)==(len(expected),h)and f.getvalue()==expected.tobytes()
 assert u.ordered(a,len(a))is a;reject(lambda:u.ordered(a,len(a)-1));reject(lambda:u.ordered(np.array([1,1],dtype='<u8'),2));reject(lambda:u.ordered(np.array([2,1],dtype='<u8'),2));reject(lambda:u.ordered(np.array([1],dtype='>u8'),1));reject(lambda:u.pin('a'*64,'b'*64));u.pin('a'*64,'a'*64)
 u.member(expected,a);reject(lambda:u.member(expected,np.array([5],dtype='<u8')))
 def k(sq):
  return u.canonical25(struct.pack('<Q16sB',(1<<0)|(1<<sq),bytes([0xb5])+bytes(15),0))
 keys=sorted([k(63),k(62)]);assert keys[0]!=keys[1]
 lines=[x.hex()+'\n'for x in keys];d=u.hex_digest_lines(lines,2);assert len(d)==2
 reject(lambda:u.hex_digest_lines(lines[::-1],2));reject(lambda:u.hex_digest_lines([lines[0],lines[0]],2));reject(lambda:u.hex_digest_lines(lines,1));reject(lambda:u.hex_digest_lines(['00'*25],1));reject(lambda:u.hex_digest_lines(['zz'*25],1))
 print('PASS exact sorted LE streaming union, chunk-boundary duplicates and uint64 max, byte hash, wrong count/order/width/hash, inherited membership, canonical hex order/duplicate/count rejection')
if __name__=='__main__':run()
