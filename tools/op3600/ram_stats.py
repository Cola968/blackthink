import glob,sys,zipfile,numpy as np
from pathlib import Path
C=Path(__file__).resolve().parent; n=0
for f in sorted(glob.glob(str(C/'ram-g4/*.btd'))):
    a=np.fromfile(f,np.uint8).reshape(-1,32); n+=len(a); pc=np.unpackbits(a[:,:8],axis=1).sum(1); s=a[:,24:26].copy().view('<i2')[:,0].astype(int); w=np.bincount(a[:,26],minlength=3)/len(a)
    e=np.where(a[:,26]==1,.5,a[:,26]/2); print(Path(f).name[7:-4].replace('20261230-QUARANTINE-',''),len(a),'men %.1f'%pc.mean(),'|s|<100 %.2f >600 %.2f max %d'%((abs(s)<100).mean(),(abs(s)>600).mean(),abs(s).max()),'wdl',np.round(w[:3],2),'corr %.2f'%np.corrcoef(np.tanh(s/400),e)[0,1],'stm',np.bincount(a[:,27])[:3])
print('rows',n)
for z in sorted(glob.glob(str(C/'ram-g4/*.zip'))): print(Path(z).name); [print('   ',i.filename[-90:],i.file_size) for i in zipfile.ZipFile(z).infolist()[:14]]
