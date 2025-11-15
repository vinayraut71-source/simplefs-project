# cli.py
import argparse
from simplefs import Disk, SimpleFS
ECHO is off.
def main():
    parser = argparse.ArgumentParser(prog="simplefs-cli")
    parser.add_argument("--disk", default="disk.img")
    parser.add_argument("cmd", choices=["fsck","fsck-repair","defrag","list"])
    args = parser.parse_args()
    d = Disk(args.disk, create_if_missing=False)
    fs = SimpleFS(d)
    if args.cmd == "list":
        fs.list_files()
    elif args.cmd == "fsck":
        fs.fsck(repair=False)
    elif args.cmd == "fsck-repair":
        fs.fsck(repair=True)
    elif args.cmd == "defrag":
        # Try to call defrag_tool if present
        try:
            from defrag_tool import defrag_disk
            defrag_disk(args.disk)
        except Exception as e:
            print("Defrag tool not available:", e)
    d.close()
ECHO is off.
if __name__ == "__main__":
    main()
