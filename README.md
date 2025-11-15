# SimpleFS — File System Simulator, Recovery & GUI

## What this is
A compact educational file-system simulator and recovery tool:
- Bitmap free-space allocator, inode-based directory entries
- File read/write, create, delete
- `fsck` checker and automatic `--repair` (creates `/lost+found` for orphan blocks)
- Crash simulation (raw block writes) and recovery
- PyQt6 GUI (beautiful, animated) for visualization and demo

## Requirements (Windows)
- Python 3.10+ (tested on Python 3.14)
- PyQt6
- matplotlib (for fragmentation chart)

Install dependencies:
```bat
python -m pip install PyQt6 matplotlib
