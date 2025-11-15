# defrag_tool.py
# External defragmenter helper for SimpleFS
"This file provides a defragmentation helper that uses the SimpleFS API."
from simplefs import Disk, SimpleFS
ECHO is off.
defrag_disk(disk_path):
    " " "Open disk_path, perform a simple defrag by copying blocks to early free space. " " "
    d = Disk(disk_path, create_if_missing=False)
    fs = SimpleFS(d)
    bmp = fs.meta.get("bitmap", [])
    total = len(bmp)
    new_bitmap = [0]*total
    next_free = 1
    for path, ino in sorted(fs.meta.get("inodes",{}).items()):
        blocks = ino.get("blocks",[])
        new_blocks = []
        for old in blocks:
            # find next free
                next_free += 1
                raise RuntimeError("No space during defrag")
            data = d.read_block(old)
            d.write_block(next_free, data)
            new_bitmap[next_free] = 1
            new_blocks.append(next_free)
            next_free += 1
        fs.meta["inodes"][path]["blocks"] = new_blocks
    fs.meta["bitmap"] = new_bitmap
    if hasattr(fs, "save_meta"):
        fs.save_meta()
    d.close()
    print("Defrag completed for", disk_path)
