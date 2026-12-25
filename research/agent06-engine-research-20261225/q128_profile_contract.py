"""Original proposed QB128 R1 strict metadata/parser proof. No engine integration,
no project BNN generation. The tests synthesize images in process memory only.

Version 4 is provisional in this isolated experiment, not an allocated production format.
R1 accepts only explicit opt-in and exact file digest + supplied provenance.
"""
from pathlib import Path
import struct,hashlib,json,sys
import numpy as np
assert sys.byteorder=='little'
HEADER=128; H=512; NF=6144; NB=8
VERSION=4; ARCH=2; FEATURE=2; QA=255; QB=128; SCALE=400; SCHEME=1; ACT=1
PAYLOAD=(2*NF+34)*H+32
FIELDS=(b'BTNN',VERSION,ARCH,FEATURE,NF,H,NB,ACT,QA,QB,SCALE,SCHEME,PAYLOAD)
FMT='<4sIIIIIIIiiiIQ'
L0_B=2*NF*H; L1_W=L0_B+2*H; L1_B=L1_W+2*NB*2*H
assert L1_B+4*NB==PAYLOAD
INT32_MAX=2**31-1
DENSE_LANE=(H//8)*QA*QA*256
COMBINED_BOUND=2*H*QA*QA*256+INT32_MAX
assert DENSE_LANE<=INT32_MAX and COMBINED_BOUND*SCALE<2**63-1
def digest(b):return hashlib.sha256(b).digest()
def checksum(b):return digest(b[:56]+b[88:120]+b[HEADER:])
def validate(image,*,research_opt_in=False,expected_sha256=None,expected_provenance=None):
    if research_opt_in is not True:raise ValueError('opt-in absent')
    if not isinstance(expected_sha256,str) or len(expected_sha256)!=64:
        raise ValueError('exact manifest SHA required')
    if not isinstance(expected_provenance,bytes) or len(expected_provenance)!=32:
        raise ValueError('manifest provenance required')
    if len(image)!=HEADER+PAYLOAD:raise ValueError('exact length mismatch')
    if struct.unpack_from(FMT,image,0)!=FIELDS:raise ValueError('unsupported exact R1 profile')
    if bytes(image[120:128])!=bytes(8):raise ValueError('nonzero reserved bytes')
    if bytes(image[88:120])!=expected_provenance:raise ValueError('provenance mismatch')
    if digest(image).hex()!=expected_sha256:raise ValueError('file SHA mismatch')
    if bytes(image[56:88])!=checksum(image):raise ValueError('checksum mismatch')
    l0w=np.frombuffer(image,dtype='<i2',count=NF*H,offset=HEADER).reshape(NF,H).astype(np.int32)
    l0b=np.frombuffer(image,dtype='<i2',count=H,offset=HEADER+L0_B).astype(np.int32)
    if np.any(np.abs(l0b)+40*np.max(np.abs(l0w),axis=0)>32767):raise ValueError('int16 accumulator bound')
    l1w=np.frombuffer(image,dtype='<i2',count=NB*2*H,offset=HEADER+L1_W).astype(np.int32)
    if np.any(np.abs(l1w)>256):raise ValueError('int16 output bound')
    l1b=np.frombuffer(image,dtype='<i4',count=NB,offset=HEADER+L1_B).astype(np.int64)
    if np.any(np.abs(l1b)>INT32_MAX):raise ValueError('signed bias bound')
    return dict(status='PASS',version=VERSION,qb=QB,arch=ARCH,H=H,provenance=expected_provenance.hex(),file_sha256=expected_sha256)
def synth():
    b=bytearray(HEADER+PAYLOAD)
    struct.pack_into(FMT,b,0,*FIELDS)
    b[88:120]=digest(b'synthetic Q128-R1 proof (not a project BNN)')
    # Accumulator exact limit: 40*819+7 = 32767.
    struct.pack_into('<h',b,HEADER,819);struct.pack_into('<h',b,HEADER+L0_B,7)
    struct.pack_into('<hh',b,HEADER+L1_W,256,-256)
    struct.pack_into('<ii',b,HEADER+L1_B,INT32_MAX,-INT32_MAX)
    b[56:88]=checksum(b)
    return b
def test():
    b=synth();p=bytes(b[88:120]);file_sha=digest(b).hex()
    assert validate(b,research_opt_in=True,expected_sha256=file_sha,expected_provenance=p)['status']=='PASS'
    def expect_failure(name,image,**kw):
        opts=dict(research_opt_in=True,expected_sha256=digest(image).hex(),expected_provenance=p)
        opts.update(kw)
        try:validate(image,**opts)
        except ValueError as ex:return {'case':name,'rejected':True,'reason':str(ex)}
        raise AssertionError(f'accepted invalid case {name}')
    bad=[]
    bad.append(expect_failure('disabled',b,research_opt_in=False))
    bad.append(expect_failure('missing_manifest_sha',b,expected_sha256=None))
    bad.append(expect_failure('wrong_manifest_sha',b,expected_sha256='0'*64))
    bad.append(expect_failure('wrong_provenance',b,expected_provenance=bytes(32)))
    bad.append(expect_failure('truncation',b[:-1]))
    bad.append(expect_failure('trailing_data',b+b'\x00'))
    for name,offset,value,fmt in [
        ('legacy_v2_with_new_grid',4,2,'<I'),('wrong_arch',8,3,'<I'),('wrong_feature_set',12,3,'<I'),
        ('wrong_feature_count',16,768,'<I'),('unsupported_H768',20,768,'<I'),('wrong_buckets',24,7,'<I'),
        ('wrong_activation',28,2,'<I'),('wrong_QA',32,1020,'<i'),('legacy_QB64',36,64,'<i'),
        ('unsupported_QB256',36,256,'<i'),('wrong_scale',40,300,'<i'),('wrong_scheme',44,0,'<I'),
        ('wrong_payload_length',48,PAYLOAD+1,'<Q'),('reserved_nonzero',120,1,'<B'),
        ('accumulator_one_over',HEADER+L0_B,8,'<h'),('accumulator_min_i16',HEADER,-32768,'<h'),
        ('output_weight_one_over',HEADER+L1_W,257,'<h'),('output_weight_negative_over',HEADER+L1_W,-257,'<h'),
        ('output_bias_min_i32',HEADER+L1_B,-2**31,'<i')]:
        altered=bytearray(b);struct.pack_into(fmt,altered,offset,value);altered[56:88]=checksum(altered)
        bad.append(expect_failure(name,altered))
    corrupted=bytearray(b);corrupted[HEADER+100]^=1
    bad.append(expect_failure('payload_checksum_mismatch_with_new_file_manifest_sha',corrupted))
    result={'scope':'synthetic parser/reference contract only, never a project BNN or production format','status':'PASS','valid_accepts':1,'invalid_rejects':len(bad),'negative_cases':bad,'dense_lane_bound':DENSE_LANE,'T_bound':COMBINED_BOUND,'T_times_scale_bound':COMBINED_BOUND*SCALE,'disk_model_bytes_written':0}
    out=Path(__file__).parent/'Q128-PROFILE-CONTRACT-RECEIPT.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':test()
