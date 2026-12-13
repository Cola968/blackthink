"""Bounded-memory BTDATA1 reader for experimental N6 training.
Shuffle chunks and rows within chunks; not a global shuffle. Reconstructs
any batch directly from (seed, epoch, batch index), including after resume.
"""
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import numpy as np

class MMapSplit:
    def __init__(self, pack, split, limit=0):
        pack = Path(pack)
        manifest = json.loads((pack/'manifest.json').read_text())
        if manifest.get('format') != 'BTDATA1' or manifest.get('record_bytes') != 32:
            raise ValueError('not an approved-format BTDATA1 pack')
        self.parts, self.ends = [], []
        n=0
        for f in [f for f in manifest['files'] if f['split']==split][:limit or None]:
            path=pack/f['file']; rows=int(f['rows'])
            if rows < 0 or path.stat().st_size != rows*32:
                raise ValueError('shard size mismatch: '+str(path))
            with path.open('rb') as src:
                if hashlib.file_digest(src,'sha256').hexdigest() != f['sha256']:
                    raise ValueError('shard hash mismatch: '+str(path))
            if rows:
                self.parts.append(np.memmap(path,mode='r',dtype=np.uint8,shape=(rows,32)))
                n+=rows; self.ends.append(n)
        if not n: raise ValueError('empty split '+split)
        self.shape=(n,32)

    def read(self, begin, end):
        if not 0 <= begin <= end <= self.shape[0]: raise IndexError('slice')
        out=np.empty((end-begin,32),dtype=np.uint8); offset=0
        while begin<end:
            i=bisect_right(self.ends,begin); start=self.ends[i-1] if i else 0
            stop=min(end,self.ends[i]); count=stop-begin
            out[offset:offset+count]=self.parts[i][begin-start:stop-start]
            begin=stop; offset+=count
        return out

class ChunkShuffle:
    def __init__(self, data, batch, chunk_rows, seed):
        if batch <= 0 or chunk_rows < batch or chunk_rows % batch or seed < 0:
            raise ValueError('chunk rows must be a positive multiple of batch; seed nonnegative')
        self.data,self.batch,self.chunk_batches,self.seed=data,batch,chunk_rows//batch,seed
        self.total_batches=data.shape[0]//batch
        if not self.total_batches: raise ValueError('not enough data')
        self.epoch=-1; self.chunk=-1; self.buffer_key=None

    def _locate(self, epoch, k):
        if epoch<0 or not 0<=k<self.total_batches: raise IndexError('batch')
        if epoch!=self.epoch:
            count=(self.total_batches+self.chunk_batches-1)//self.chunk_batches
            rng=np.random.default_rng(np.random.SeedSequence([self.seed,epoch,0]))
            self.order=rng.permutation(count)
            self.ends=np.cumsum([min(self.chunk_batches,self.total_batches-int(c)*self.chunk_batches) for c in self.order])
            # Rotate excluded remainder over the dataset across epochs.
            self.offset=int(rng.integers(self.data.shape[0]))
            self.epoch=epoch; self.chunk=-1
        i=bisect_right(self.ends,k); c=int(self.order[i]); local=k-(int(self.ends[i-1]) if i else 0)
        if c!=self.chunk:
            first=c*self.chunk_batches*self.batch; size=min(self.chunk_batches,self.total_batches-c*self.chunk_batches)*self.batch
            begin=(first+self.offset)%self.data.shape[0]; end=begin+size
            self.begin,self.size=begin,size
            self.perm=np.random.default_rng(np.random.SeedSequence([self.seed,epoch,c,1])).permutation(size)
            self.chunk=c
        return self.perm[local*self.batch:(local+1)*self.batch]

    def indices_at(self, epoch, k):
        """Absolute row IDs, exactly matching batch_at, without loading records."""
        local=self._locate(epoch,k)
        return (local+self.begin)%self.data.shape[0]

    def batch_at(self, epoch, k):
        local=self._locate(epoch,k)
        key=(self.epoch,self.chunk)
        if self.buffer_key!=key:
            begin,end=self.begin,self.begin+self.size
            if end<=self.data.shape[0]: self.buffer=self.data.read(begin,end)
            else: self.buffer=np.concatenate((self.data.read(begin,self.data.shape[0]),self.data.read(0,end-self.data.shape[0])))
            self.buffer_key=key
        return self.buffer[local]

