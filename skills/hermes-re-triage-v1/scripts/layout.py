#!/usr/bin/env python3
"""Measure just the sealed teaching fixture. Reject other bytes before parsing."""
from collections import Counter
import hashlib
import json
import math
import struct
import sys

FIXTURE = "cd078e28f54dd3c527edaa3770fb8157dcf34c391e1fd5e634ed8852a5aedb3e"
SAMPLE = "449f45390407393c5a94e3670904598537b98b86b398d563479083832eea0269"


def describe(raw):
    if hashlib.sha256(raw).hexdigest() != FIXTURE:
        raise ValueError
    fixture = json.loads(raw)
    sample = bytes.fromhex(fixture["input_hex"])
    if not hashlib.sha256(sample).hexdigest() == SAMPLE == fixture["sha256"]:
        raise ValueError
    table, = struct.unpack_from("<I", sample, 32)
    stride, count = struct.unpack_from("<HH", sample, 46)
    if count != 2 or table + count * stride != len(sample):
        raise ValueError
    # The first entry is empty. The second describes the teaching string.
    offset, size = struct.unpack_from("<II", sample, table + stride + 16)
    if not 0 < offset < offset + size <= table:
        raise ValueError
    values = Counter(sample[offset:offset + size])
    entropy = sum((n / size) * math.log2(size / n) for n in values.values())
    return dict(decision="STATIC_ONLY", offset=offset, bytes=size,
                bits_per_byte=round(entropy, 4), sha256=SAMPLE, execution_authorized=False)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 1:
            raise ValueError
        print(json.dumps(describe(sys.stdin.buffer.read(4097))))
    except (OSError, ValueError, struct.error):
        print(json.dumps(dict(decision="HOLD", STOP=1, FIRST_FAIL="FIXTURE")))
        sys.exit(1)
