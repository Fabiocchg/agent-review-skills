#!/usr/bin/env python3
"""Toy desk-review window. No hosts, network actions or real grants."""
import json
import re
import sys
from datetime import datetime, timezone


def check(args):
    if len(args) not in (1, 2):
        return "INPUT"
    if len(args) == 2 and args[1] != "api-controls":
        return "SCOPE"
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", args[0]):
        return "INPUT"
    try:
        when = datetime.fromisoformat(args[0])
    except ValueError:
        return "INPUT"
    start = datetime(2026, 12, 15, 10, tzinfo=timezone.utc)
    return "NONE" if start <= when < start.replace(hour=11) else "WINDOW"


if __name__ == "__main__":
    reason = check(sys.argv[1:])
    stop = int(reason != "NONE")
    print(json.dumps(dict(decision="HOLD" if stop else "PREVIEW_ONLY", synthetic=True,
                          execution_authorized=False, STOP=stop, FIRST_FAIL=reason)))
    sys.exit(stop)
