#!/usr/bin/env python3
"""
simplefs.py (updated)
A minimal educational simulated filesystem (single-file disk image).
Added: fsck command to detect and repair orphaned blocks and bitmap/inode inconsistencies.
"""

import os
import json
import argparse
from typing import Dict, List

BLOCK_SIZE = 4096           # bytes per block (4 KB)
TOTAL_BLOCKS = 1024         # total blocks in disk image (4 MB disk)
DISK_PATH_DEFAULT = "disk.img"

# Helper utilities
def pretty_bytes(n):
    for unit in ["B","KB","MB","GB"]:
        if n < 1024.0:
            return f"{n:.1f}{unit}"
        n /= 1024.0
    return f"{n:.1f}TB"

class Disk:
    """Very small wrapper over a file used as a block device."""
    def __init__(self, path: str, create_if_missing=True):
        self.path = path
        self.size = BLOCK_SIZE * TOTAL_BLOCKS
        if not os.path.exists(path):
            if not create_if_missing:
                raise FileNotFoundError(path)
            with open(path, "wb") as f:
                f.truncate(self.size)
        # Open as rb+ (read/write binary)
        self.f = open(path, "r+b")

    def read_block(self, block_id: int) -> bytes:
        if block_id < 0 or block_id >= TOTAL_BLOCKS:
            raise IndexError("block id out of range")
        self.f.seek(block_id * BLOCK_SIZE)
        return self.f.read(BLOCK_SIZE)

    def write_block(self, block_id: int, data: bytes):
        if block_id < 0 or block_id >= TOTAL_BLOCKS:
            raise IndexError("block id out of range")
        if len(data) > BLOCK_SIZE:
            raise ValueError("data larger than block size")
        self.f.seek(block_id * BLOCK_SIZE)
        # pad to BLOCK_SIZE
        data = data.ljust(BLOCK_SIZE, b'\x00')
        self.f.write(data)
        self.f.flush()
        os.fsync(self.f.fileno())

    def close(self):
        self.f.close()

# Filesystem metadata stored in block 0 as JSON (simple approach)
class SimpleFS:
    def __init__(self, disk: Disk):
        self.disk = disk
        self.meta_block = 0
        self._load_metadata()

    def _load_metadata(self):
        raw = self.disk.read_block(self.meta_block)
        # if block is empty or contains zero bytes, initialize fresh metadata
        if raw.strip(b'\x00') == b'':
            self._init_metadata()
            return
        try:
            meta = json.loads(raw.decode('utf-8').rstrip('\x00'))
        except Exception:
            # If corrupted, reinitialize (educational)
            print("[WARN] Metadata corrupted or unreadable. Reinitializing metadata (this will wipe FS).")
            self._init_metadata()
            return
        self.meta = meta
        # ensure bitmap length = TOTAL_BLOCKS
        if 'bitmap' not in self.meta or len(self.meta['bitmap']) != TOTAL_BLOCKS:
            print("[INFO] Bitmap missing or wrong size, rebuilding.")
            self._init_bitmap()

    def _init_metadata(self):
        # metadata dictionary
        meta = {
            'magic': 'SIMPLEFS1',
            'block_size': BLOCK_SIZE,
            'total_blocks': TOTAL_BLOCKS,
            'bitmap': [0]*TOTAL_BLOCKS,   # 0=free, 1=used
            'inodes': {},                # path -> inode dict
            'next_inode_id': 1
        }
        # reserve block 0 for metadata
        meta['bitmap'][0] = 1
        self.meta = meta
        self._persist_metadata()

    def _init_bitmap(self):
        # rebuild conservative bitmap from inodes
        bmp = [0]*TOTAL_BLOCKS
        bmp[0] = 1
        for path, ino in self.meta.get('inodes', {}).items():
            for b in ino.get('blocks', []):
                if 0 <= b < TOTAL_BLOCKS:
                    bmp[b] = 1
        self.meta['bitmap'] = bmp
        self._persist_metadata()

    def _persist_metadata(self):
        # Write JSON metadata into block 0
        text = json.dumps(self.meta)
        data = text.encode('utf-8')
        if len(data) > BLOCK_SIZE:
            raise RuntimeError("metadata too large for reserved block")
        self.disk.write_block(self.meta_block, data)

    # Allocation: find first free block (simple)
    def allocate_block(self) -> int:
        bmp = self.meta['bitmap']
        for i in range(1, TOTAL_BLOCKS):  # avoid block 0
            if bmp[i] == 0:
                bmp[i] = 1
                self._persist_metadata()
                return i
        raise RuntimeError("no space left")

    def free_block(self, block_id: int):
        if 0 < block_id < TOTAL_BLOCKS:
            self.meta['bitmap'][block_id] = 0
            self._persist_metadata()

    # File operations
    def create_file(self, path: str):
        if path in self.meta['inodes']:
            raise FileExistsError(path)
        inode = {
            'id': self.meta['next_inode_id'],
            'size': 0,
            'blocks': [],   # list of block ids storing file data
        }
        self.meta['next_inode_id'] += 1
        self.meta['inodes'][path] = inode
        self._persist_metadata()
        print(f"Created file {path}")

    def write_file(self, path: str, offset: int, data: bytes):
        if path not in self.meta['inodes']:
            raise FileNotFoundError(path)
        inode = self.meta['inodes'][path]
        end_offset = offset + len(data)
        needed_blocks = (end_offset + BLOCK_SIZE - 1) // BLOCK_SIZE
        # ensure blocks allocated
        while len(inode['blocks']) < needed_blocks:
            b = self.allocate_block()
            inode['blocks'].append(b)
        # write block by block
        data_pos = 0
        for block_index in range((offset)//BLOCK_SIZE, needed_blocks):
            block_id = inode['blocks'][block_index]
            block_offset = 0
            # compute start inside this block
            if block_index == offset // BLOCK_SIZE:
                block_offset = offset % BLOCK_SIZE
            write_len = min(BLOCK_SIZE - block_offset, len(data) - data_pos)
            if write_len <= 0:
                continue
            existing = bytearray(self.disk.read_block(block_id))
            existing[block_offset:block_offset+write_len] = data[data_pos:data_pos+write_len]
            self.disk.write_block(block_id, bytes(existing))
            data_pos += write_len
        inode['size'] = max(inode['size'], end_offset)
        self.meta['inodes'][path] = inode
        self._persist_metadata()
        print(f"Wrote {len(data)} bytes to {path} (offset {offset})")

    def read_file(self, path: str, offset: int, length: int) -> bytes:
        if path not in self.meta['inodes']:
            raise FileNotFoundError(path)
        inode = self.meta['inodes'][path]
        if offset >= inode['size']:
            return b''
        length = min(length, inode['size'] - offset)
        out = bytearray()
        # read block by block
        start_block = offset // BLOCK_SIZE
        end_block = (offset + length - 1) // BLOCK_SIZE
        pos = 0
        for bi in range(start_block, end_block+1):
            if bi >= len(inode['blocks']):
                break
            block_id = inode['blocks'][bi]
            block_data = self.disk.read_block(block_id)
            # compute slice
            block_start = 0
            if bi == start_block:
                block_start = offset % BLOCK_SIZE
            block_end = BLOCK_SIZE
            if bi == end_block:
                block_end = ((offset + length - 1) % BLOCK_SIZE) + 1
            out.extend(block_data[block_start:block_end])
            pos += (block_end - block_start)
        return bytes(out)

    def list_files(self):
        for path, ino in self.meta['inodes'].items():
            print(f"{path}\t{ino['size']} bytes\tblocks:{len(ino['blocks'])}")

    def delete_file(self, path: str):
        if path not in self.meta['inodes']:
            raise FileNotFoundError(path)
        ino = self.meta['inodes'].pop(path)
        for b in ino.get('blocks', []):
            self.free_block(b)
        self._persist_metadata()
        print(f"Deleted {path}")

    def show_bitmap_summary(self):
        used = sum(self.meta['bitmap'])
        free = len(self.meta['bitmap']) - used
        print(f"Disk size: {pretty_bytes(BLOCK_SIZE * TOTAL_BLOCKS)}")
        print(f"Blocks total: {TOTAL_BLOCKS}, Used: {used}, Free: {free}")

    # FSCK: scan and optionally repair inconsistency
    def fsck(self, repair: bool=False):
        print("Starting fsck check...")
        bmp = self.meta.get('bitmap', [0]*TOTAL_BLOCKS)
        inodes = self.meta.get('inodes', {})

        # 1) Gather blocks referenced by inodes
        referenced = set()
        bad_references = []  # (path, block) for references outside range
        for path, ino in inodes.items():
            for b in ino.get('blocks', []):
                if not (0 <= b < TOTAL_BLOCKS):
                    bad_references.append((path, b))
                else:
                    referenced.add(b)

        # 2) Scan all data blocks for non-zero content
        orphaned = []  # blocks that contain data but bitmap says free & no inode references
        for b in range(1, TOTAL_BLOCKS):  # skip block 0 (metadata)
            block_data = self.disk.read_block(b)
            if block_data.strip(b'\x00') != b'':  # some data exists
                # if not referenced by any inode and bitmap says free -> orphan
                if b not in referenced and (bmp[b] == 0):
                    orphaned.append(b)

        # 3) Find mismatches: inode references but bitmap says free
        inode_bitmap_mismatch = []
        for b in referenced:
            if bmp[b] == 0:
                inode_bitmap_mismatch.append(b)

        # Report results
        print("FSCK report:")
        print(f"  Total blocks: {TOTAL_BLOCKS}")
        print(f"  Referenced by inodes: {len(referenced)}")
        print(f"  Orphaned blocks (data present, not in inodes, bitmap free): {len(orphaned)}")
        if orphaned:
            print("   Orphaned block ids:", orphaned[:50])
        if bad_references:
            print("   Invalid inode block refs (out of range):", bad_references[:50])
        if inode_bitmap_mismatch:
            print("   Blocks referenced by inode but marked free in bitmap:", inode_bitmap_mismatch[:50])

        if not repair:
            print("\nRun with --repair to fix common problems (create lost+found entries for orphans and fix bitmap).")
            return

        # Repair actions
        print("\nRepair mode: attempting to fix issues...")
        # 1) Fix invalid inode refs: remove out-of-range refs
        if bad_references:
            for path, badb in bad_references:
                ino = self.meta['inodes'].get(path)
                if ino and 'blocks' in ino:
                    ino['blocks'] = [b for b in ino['blocks'] if 0 <= b < TOTAL_BLOCKS]
                    print(f"  Fixed invalid block refs for {path}.")
            self._persist_metadata()

        # 2) Mark referenced blocks as used in bitmap
        changed = False
        for b in referenced:
            if bmp[b] == 0:
                bmp[b] = 1
                changed = True
        if changed:
            self.meta['bitmap'] = bmp
            self._persist_metadata()
            print("  Updated bitmap for blocks referenced by inodes.")

        # 3) Handle orphaned blocks: create lost+found entries
        if orphaned:
            lf_base = "/lost+found"
            if lf_base not in self.meta['inodes']:
                # create a directory placeholder (simple file to hold no data)
                # In this simple FS we store lost+found as an inode with zero-size (used like a dir)
                self.meta['inodes'][lf_base] = {
                    'id': self.meta['next_inode_id'],
                    'size': 0,
                    'blocks': []
                }
                self.meta['next_inode_id'] += 1
                print("  Created /lost+found entry.")
            # for each orphaned block, create a small recovered file pointing to that block
            count = 0
            for b in orphaned:
                name = f"/lost+found/orphan_{b}"
                # ensure unique name
                if name in self.meta['inodes']:
                    continue
                inode = {
                    'id': self.meta['next_inode_id'],
                    'size': BLOCK_SIZE,  # we assume full block
                    'blocks': [b]
                }
                self.meta['next_inode_id'] += 1
                self.meta['inodes'][name] = inode
                # mark block used in bitmap
                if bmp[b] == 0:
                    bmp[b] = 1
                count += 1
            self.meta['bitmap'] = bmp
            self._persist_metadata()
            print(f"  Recovered {count} orphaned blocks into /lost+found (one file per block).")

        print("Repair complete. Rerun fsck (without --repair) to verify.")

# CLI
def main():
    parser = argparse.ArgumentParser(description="SimpleFS simulator with fsck")
    parser.add_argument("--disk", default=DISK_PATH_DEFAULT, help="path to disk image")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("init", help="create/initialize disk image file")
    sub.add_parser("ls", help="list files")
    p_create = sub.add_parser("create", help="create empty file")
    p_create.add_argument("path")
    p_write = sub.add_parser("write", help="write data to file (creates file if missing)")
    p_write.add_argument("path")
    p_write.add_argument("offset", type=int)
    p_write.add_argument("data")
    p_read = sub.add_parser("read", help="read from file")
    p_read.add_argument("path")
    p_read.add_argument("offset", type=int)
    p_read.add_argument("length", type=int)
    p_delete = sub.add_parser("delete", help="delete file")
    p_delete.add_argument("path")
    sub.add_parser("bitmap", help="show bitmap summary")
    p_fsck = sub.add_parser("fsck", help="check filesystem for inconsistencies")
    p_fsck.add_argument("--repair", action="store_true", help="attempt automatic repairs")

    args = parser.parse_args()
    disk_exists = os.path.exists(args.disk)

    if args.cmd == "init":
        d = Disk(args.disk, create_if_missing=True)
        fs = SimpleFS(d)
        d.close()
        print("Initialized disk image:", args.disk)
        return

    if not disk_exists:
        print("Disk does not exist. Run: simplefs.py --disk disk.img init")
        return

    d = Disk(args.disk, create_if_missing=False)
    fs = SimpleFS(d)

    try:
        if args.cmd == "ls":
            fs.list_files()
        elif args.cmd == "create":
            fs.create_file(args.path)
        elif args.cmd == "write":
            # create file if missing
            if args.path not in fs.meta['inodes']:
                fs.create_file(args.path)
            fs.write_file(args.path, args.offset, args.data.encode('utf-8'))
        elif args.cmd == "read":
            b = fs.read_file(args.path, args.offset, args.length)
            print("READ:", b.decode('utf-8', errors='replace'))
        elif args.cmd == "delete":
            fs.delete_file(args.path)
        elif args.cmd == "bitmap":
            fs.show_bitmap_summary()
        elif args.cmd == "fsck":
            fs.fsck(repair=args.repair)
        else:
            parser.print_help()
    finally:
        d.close()

if __name__ == "__main__":
    main()
