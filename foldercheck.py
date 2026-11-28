#!/usr/bin/env python3
"""Verify the contents of two directory trees."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys


def inventory(root):
    def raise_error(error):
        raise error

    if not root.is_dir():
        raise OSError(f"无法读取目录 {str(root)!r}")

    files = {}
    for directory, subdirs, names in os.walk(root, onerror=raise_error):
        parent = Path(directory)
        symlink_dirs = [name for name in subdirs if (parent / name).is_symlink()]
        subdirs[:] = [name for name in subdirs if name not in symlink_dirs]
        for name in names + symlink_dirs:
            path = parent / name
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                fingerprint = ("link", os.readlink(path))
            elif stat.S_ISREG(mode):
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                fingerprint = ("file", digest.hexdigest())
            else:
                raise OSError(f"不支持的文件类型 {str(path)!r}")
            files[path.relative_to(root)] = fingerprint
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="原目录")
    parser.add_argument("destination", type=Path, help="目标目录")
    args = parser.parse_args()
    try:
        source = inventory(args.source)
        destination = inventory(args.destination)
    except OSError as error:
        print(f"校验失败：{error}", file=sys.stderr)
        return 2

    missing = source.keys() - destination.keys()
    extra = destination.keys() - source.keys()
    changed = {
        path for path in source.keys() & destination.keys()
        if source[path] != destination[path]
    }
    for label, paths in [("缺失", missing), ("多出", extra), ("不同", changed)]:
        for path in sorted(paths):
            print(f"{label}\t{str(path)!r}")

    matched = len(source) - len(missing) - len(changed)
    print(f"一致 {matched}，缺失 {len(missing)}，多出 {len(extra)}，不同 {len(changed)}")
    return int(bool(missing or extra or changed))


if __name__ == "__main__":
    sys.exit(main())
