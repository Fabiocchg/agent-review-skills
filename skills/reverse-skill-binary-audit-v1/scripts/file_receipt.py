#!/usr/bin/env python3
"""Hash one explicitly named, approved local copy without interpreting its contents."""
import hashlib
import json
import os
import re
import stat
import sys


def snapshot(s):
    return s.st_dev, s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size, s.st_mode, s.st_nlink


def measure(args):
    if len(args) not in (1, 2) or not re.fullmatch(r"evidence-[0-9]{6}\.bin", args[0]):
        return "COPY_NAME", {}
    name = args[0]
    expected = args[1] if len(args) == 2 else None
    if expected is not None and not re.fullmatch("[0-9a-f]{64}", expected):
        return "EXPECTED_DIGEST", {}

    info = os.lstat(name)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 64 * 1024**2:
        return "COPY_TYPE_OR_SIZE", {}
    digest = hashlib.sha256()
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if snapshot(os.fstat(fd)) != snapshot(info):
            return "COPY_CHANGED", {}
        left = info.st_size
        while left > 0:
            chunk = os.read(fd, min(left, 65536))
            if not chunk:
                return "COPY_CHANGED", {}
            digest.update(chunk)
            left -= len(chunk)
        if os.read(fd, 1) or not snapshot(os.fstat(fd)) == snapshot(info) == snapshot(os.lstat(name)):
            return "COPY_CHANGED", {}
    finally:
        os.close(fd)
    match = None if expected is None else digest.hexdigest() == expected
    return ("DIGEST_MISMATCH" if match is False else "NONE"), dict(
        copy=name, bytes=info.st_size, mtime_ns=info.st_mtime_ns,
        sha256=digest.hexdigest(), expected_match=match)


if __name__ == "__main__":
    try:
        reason, result = measure(sys.argv[1:])
    except OSError:
        reason, result = "COPY_UNAVAILABLE", {}
    stop = int(reason != "NONE")
    result.update(decision="HOLD" if stop else "METADATA_ONLY", STOP=stop, FIRST_FAIL=reason)
    print(json.dumps(result))
    sys.exit(stop)
