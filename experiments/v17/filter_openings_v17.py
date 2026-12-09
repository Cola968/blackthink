from pathlib import Path
import sys
old={tuple(x.split()[:4]) for x in Path(sys.argv[1]).read_text().splitlines()}
seen=set(old);new=[]
for f in Path(sys.argv[2]).read_text().splitlines():
 k=tuple(f.split()[:4])
 if k in seen:continue
 seen.add(k);new.append(f)
Path(sys.argv[3]).write_text('\n'.join(new)+'\n')
print(len(new))
