import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import windows_error_mode as mode

class ErrorMode(unittest.TestCase):
    def test_non_windows(self):
        with patch.object(mode.os,"name","posix"):
            mode.suppress_modal_error_dialogs()
    def test_preserves_flags(self):
        kernel=SimpleNamespace(GetErrorMode=lambda:4,SetErrorMode=Mock())
        fake=SimpleNamespace(windll=SimpleNamespace(kernel32=kernel))
        with patch.object(mode.os,"name","nt"),patch.dict(sys.modules,{"ctypes":fake}):
            mode.suppress_modal_error_dialogs()
        kernel.SetErrorMode.assert_called_once_with(0x8007)
if __name__=="__main__":unittest.main()
