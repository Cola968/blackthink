import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from windows_runtime import stage, pe_imports
from n4_boost_execute import resource_window

def pe(path, names=(), machine=0x8664):
    b=bytearray(0x800)
    def put(fmt, off, *v): struct.pack_into("<"+fmt,b,off,*v)
    b[:2]=b"MZ";put("I",60,128);b[128:132]=b"PE\0\0"
    put("HH",132,machine,1);put("H",148,240)
    opt=152;put("H",opt,0x20b);put("Q",opt+24,0x140000000)
    put("I",opt+60,0x200);put("I",opt+108,16)
    if names:put("II",opt+120,0x1000,20*(len(names)+1))
    put("IIII",opt+240+8,0x600,0x1000,0x600,0x200)
    for i,name in enumerate(names):
        start=0x400+i*64
        put("I",0x200+i*20+12,0x1000+start-0x200)
        b[start:start+len(name)]=name.encode()
    path.write_bytes(b)

class Runtime(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        root=Path(self.t.name)
        self.app=root/"app"; self.compiler=root/"bin"; self.system=root/"system"
        for p in (self.app,self.compiler,self.system):p.mkdir()
        self.exe=self.app/"blackthink.exe"
        pe(self.exe,["libc++.dll","api-ms-win-core-test.dll"])
        pe(self.compiler/"libc++.dll",["libunwind.dll"])
        pe(self.compiler/"libunwind.dll",["KERNEL32.dll"])
        pe(self.system/"kernel32.dll")
    def test_recursive(self):
        stage(self.exe,[self.compiler],self.system)
        self.assertEqual((self.app/"libunwind.dll").read_bytes(),(self.compiler/"libunwind.dll").read_bytes())
        self.assertFalse((self.app/"kernel32.dll").exists())
        stage(self.exe,[self.compiler],self.system,True)
    def test_missing_no_partial_copy(self):
        (self.compiler/"libunwind.dll").unlink()
        with self.assertRaisesRegex(ValueError,"libunwind"):stage(self.exe,[self.compiler],self.system)
        self.assertFalse((self.app/"libc++.dll").exists())
    def test_conflict(self):
        pe(self.app/"libc++.dll")
        with self.assertRaisesRegex(ValueError,"conflicting"):stage(self.exe,[self.compiler],self.system)
    def test_wrong_machine(self):
        pe(self.compiler/"libunwind.dll",machine=0xaa64)
        with self.assertRaisesRegex(ValueError,"libunwind"):stage(self.exe,[self.compiler],self.system)
    def test_verify_only(self):
        with self.assertRaisesRegex(ValueError,"missing"):stage(self.exe,[self.compiler],self.system,True)
    def test_gpu_window(self):
        self.assertTrue(resource_window("train",False,True))
        for phase in ("nps","screen","confirm","bridge"):
            self.assertFalse(resource_window(phase,False,True))
            self.assertTrue(resource_window(phase,True,False))

if __name__=="__main__":unittest.main()
