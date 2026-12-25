from pathlib import Path
import hashlib
p=Path(__file__).parent
d=(p/'table.bin').read_bytes()
assert len(d)==2*64*64*48 and set(d)=={0,1,2}
assert hashlib.sha256(d).hexdigest()=="fbfefcfc97cef31eef95c331ddcadc54a9bc163173842482344946348ae0efe2"
b=bytearray(len(d)//8)
for i,x in enumerate(d):
    if x==0: b[i//8]|=1<<(i%8)
assert sum(x.bit_count() for x in b)==108788
(p.parent.parent/'src/kpk_draw_bits.inc').write_text(',\n'.join(','.join(f'0x{x:02x}' for x in b[i:i+32]) for i in range(0,len(b),32))+'\n')
print(hashlib.sha256(b).hexdigest(),len(b))
