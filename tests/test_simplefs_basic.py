# tests/test_simplefs_basic.py
import os
from simplefs import Disk, SimpleFS
ECHO is off.
def test_create_write_read(tmp_path):
    p = tmp_path / "t.img"
    d = Disk(str(p), create_if_missing=True)
    fs = SimpleFS(d)
    fs.create_file("/utest.txt")
    fs.write_file("/utest.txt", 0, b"hello pytest")
    data = fs.read_file("/utest.txt", 0, 11)
    assert data == b"hello pytest"
    d.close()
