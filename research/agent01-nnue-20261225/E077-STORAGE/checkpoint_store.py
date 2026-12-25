"""E077 prospective checkpoint storage guard; deliberately not installed into any project trainer.
Linux local filesystem only. All cooperating writers must share one coordinator lock.
"""
import os,stat,shutil,tempfile,fcntl
from pathlib import Path
from contextlib import contextmanager

GIB=1024**3
class StorageError(RuntimeError):pass

class CappedWriter:
    """Sequential serializer only: never allow writing more than declared cap."""
    def __init__(self,f,cap):self.f=f;self.cap=cap;self.n=0
    def write(self,b):
        if self.n+len(b)>self.cap:raise StorageError("serializer exceeded declared worst-case cap")
        n=self.f.write(b)
        if n!=len(b):raise StorageError("short write")
        self.n+=n;return n
    def flush(self):return self.f.flush()
    def tell(self):return self.n

class Store:
    CURRENT="checkpoint.pt";PREV="checkpoint.prev.pt";PENDING=".checkpoint.prev.pending"
    def __init__(self,dir,lock,cap,milestone_steps=(),best=False,dataforge_active=None,free_bytes=None,export_cap=0,other_reserved_bytes=0):
        self.dir=Path(dir).resolve(strict=True);self.lock=Path(lock).resolve();self.cap=int(cap)
        if self.cap<=0:raise ValueError("positive bounded byte cap required")
        self.export_cap=int(export_cap);self.other_reserved=int(other_reserved_bytes)
        if min(self.export_cap,self.other_reserved)<0:raise ValueError("invalid auxiliary reserve")
        self.milestones=tuple(sorted(set(milestone_steps)))
        if any(type(s)!=int or s<=0 for s in self.milestones):raise ValueError("invalid milestone")
        self.slots={self.CURRENT,self.PREV}|{f"milestone-{s}.pt"for s in self.milestones}|({"best.pt"}if best else set())
        # Unknown DataForge status defaults to conservative floor.
        self.floor=3*GIB//2 if dataforge_active is False else 2*GIB
        self.free_bytes=free_bytes or (lambda p:shutil.disk_usage(p).free)
        if self.lock.parent.stat().st_dev!=self.dir.stat().st_dev:raise StorageError("lock and run must be on same storage volume")
    def regular(self,p):
        try:s=p.lstat()
        except FileNotFoundError:return None
        if not stat.S_ISREG(s.st_mode):raise StorageError("unsafe nonregular file: "+p.name)
        return s
    def syncdir(self):
        fd=os.open(self.dir,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    @contextmanager
    def locked(self):
        fd=os.open(self.lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):raise StorageError("invalid coordinator lock")
            fcntl.flock(fd,fcntl.LOCK_EX);yield
        finally:os.close(fd)
    def recover_pending(self):
        pend=self.dir/self.PENDING;st=self.regular(pend)
        if st is None:return
        cur=self.regular(self.dir/self.CURRENT)
        if cur is None:raise StorageError("pending transaction without current; preserve for manual recovery")
        if (st.st_dev,st.st_ino)==(cur.st_dev,cur.st_ino):
            pend.unlink() # aborted before replacing current, safe redundant hardlink
        else:
            os.replace(pend,self.dir/self.PREV) # old current durable after committed rotation
        self.syncdir()
    def footprint(self):
        unexpected={p.name for p in self.dir.glob("*.pt")}-self.slots
        if unexpected:raise StorageError("unplanned checkpoint(s): "+str(sorted(unexpected)))
        sizes={}
        for name in sorted(self.slots):
            s=self.regular(self.dir/name);sizes[name]=0 if s is None else s.st_size
            if sizes[name]>self.cap:raise StorageError("existing file exceeds cap")
        return sizes
    def preflight(self):
        # Account even sparse/hardlinked named slots conservatively, without assuming free from retiring old files.
        sizes=self.footprint()
        block=os.statvfs(self.dir).f_frsize
        round_up=lambda n:((n+block-1)//block)*block
        # Future slot growth + one full worst-case temp. Extra block guard for metadata.
        artifact=self.regular(self.dir/"final-research.bnn")
        if artifact is not None and (not self.export_cap or artifact.st_size>self.export_cap):raise StorageError("unplanned export or size exceeds cap")
        export_remaining=round_up(self.export_cap)-round_up(artifact.st_size if artifact else 0)
        required=self.floor+sum(round_up(self.cap)-round_up(n) for n in sizes.values())+round_up(self.cap)+export_remaining+round_up(self.other_reserved)+16*block
        free=self.free_bytes(self.dir)
        if free<required:raise StorageError(f"insufficient free storage: {free} < {required} bytes")
        return {"free":free,"required":required,"floor":self.floor,"slot_sizes":sizes,"max_temp_bytes":self.cap,"reserved_export_bytes":export_remaining,"other_reserved_bytes":self.other_reserved}
    def save(self,name,writer,validator,old_validator):
        """writer(fileobj), validator(path) exact new step, old_validator(path) valid config/optimizer.
        Never change main/prev when serializer, validation, preflight or precommit replacement fails.
        If postcommit rotation is interrupted, pending hardlink survives for next recovery.
        """
        if name not in self.slots or name==self.PREV:raise StorageError("unplanned target")
        dest=self.dir/name
        with self.locked():
            self.recover_pending();receipt=self.preflight()
            if self.regular(self.dir/"final-research.bnn") is not None:raise StorageError("fixed final artifact published; checkpoint writes closed")
            old=self.regular(dest)
            if name.startswith("milestone-") and old is not None:raise StorageError("immutable milestone already exists")
            if old is not None:old_validator(dest)
            fd,tmp=tempfile.mkstemp(prefix=".e077-tmp-",suffix=".part",dir=self.dir);tmp=Path(tmp)
            staged=False;committed=False
            try:
                with os.fdopen(fd,"wb")as f:
                    limited=CappedWriter(f,self.cap);writer(limited);f.flush();os.fsync(f.fileno())
                if not tmp.stat().st_size or tmp.stat().st_size!=limited.n:raise StorageError("invalid temporary size")
                validator(tmp)
                # Re-evaluate free space after actual serialized and validated bytes.
                if self.free_bytes(self.dir)<self.floor:raise StorageError("emergency floor would be breached")
                if name==self.CURRENT and old is not None:
                    os.link(dest,self.dir/self.PENDING);staged=True;self.syncdir()
                os.replace(tmp,dest);committed=True;self.syncdir()
                if staged:
                    os.replace(self.dir/self.PENDING,self.dir/self.PREV);self.syncdir()
                receipt.update({"name":name,"actual_bytes":limited.n,"free_after":self.free_bytes(self.dir)})
                return receipt
            finally:
                # only paths created by this call, never arbitrary user files
                if tmp.exists():tmp.unlink()
                if staged and not committed:
                    p=self.dir/self.PENDING;s=self.regular(p)
                    if s is not None:p.unlink();self.syncdir()
    def publish_final(self,writer_from_checkpoint,checkpoint_validator,artifact_validator):
        """One immutable final artifact (e.g. exact integer BNN), derived only from fixed current full-state checkpoint.
        Writer gets (checkpoint_path, bounded_stream); external exporter must adapt to stream without extra raw temp files.
        Caller supplies full final-step/recipe and Q3/engine-parity validation before publication.
        """
        if self.export_cap<=0:raise StorageError("no planned export cap")
        with self.locked():
            self.recover_pending();receipt=self.preflight()
            src=self.dir/self.CURRENT;dest=self.dir/"final-research.bnn"
            if self.regular(src) is None:raise StorageError("final checkpoint missing")
            if self.regular(dest) is not None:raise StorageError("final artifact immutable")
            checkpoint_validator(src)
            fd,tmp=tempfile.mkstemp(prefix=".e077-export-",suffix=".part",dir=self.dir);tmp=Path(tmp)
            try:
                with os.fdopen(fd,"wb")as f:
                    limited=CappedWriter(f,self.export_cap);writer_from_checkpoint(src,limited);f.flush();os.fsync(f.fileno())
                if not tmp.stat().st_size or tmp.stat().st_size!=limited.n:raise StorageError("invalid export size")
                artifact_validator(tmp)
                if self.free_bytes(self.dir)<self.floor:raise StorageError("export would breach emergency floor")
                os.replace(tmp,dest);self.syncdir()
                receipt.update({"name":dest.name,"actual_bytes":limited.n,"free_after":self.free_bytes(self.dir)})
                return receipt
            finally:
                if tmp.exists():tmp.unlink()

    def resume(self,validator):
        """Choose current, otherwise prior valid complete state; don't silently replace corrupted files."""
        with self.locked():
            self.recover_pending();errors=[]
            for name in (self.CURRENT,self.PREV):
                p=self.dir/name
                if self.regular(p) is None:continue
                try:return p,validator(p)
                except Exception as e:errors.append(f"{name}: {type(e).__name__}")
            raise StorageError("no valid resume state: "+"; ".join(errors))
