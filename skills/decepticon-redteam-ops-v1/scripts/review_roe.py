#!/usr/bin/env python3
"""Compare two redacted records offline. A match grants no authority."""
import json
import re
import sys
from datetime import datetime


def fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def instant(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", text):
        raise ValueError("expected UTC seconds")
    return datetime.fromisoformat(text)


def compare(data):
    if not isinstance(data, dict) or set(data) != {"grant", "request"}:
        return "SCHEMA"
    grant, request = data["grant"], data["request"]
    common = {"case", "reviewer", "action", "evidence_sha256"}
    if (not isinstance(grant, dict) or not isinstance(request, dict)
            or set(grant) != common | {"status", "start_utc", "end_utc"}
            or set(request) != common | {"redacted", "as_of_utc"}):
        return "SCHEMA"
    if grant["status"] != "granted" or request["redacted"] is not True:
        return "GRANT_OR_REDACTION"
    if grant["action"] != "review_redacted_evidence" or any(
            request[key] != grant[key] for key in common):
        return "SCOPE"
    for key, pattern in (("case", "CASE-[0-9]{6}"), ("reviewer", "R-[0-9]{4}"),
                         ("evidence_sha256", "[a-f0-9]{64}")):
        if not re.fullmatch(pattern, request[key]):
            return "IDENTITY"
    when = instant(request["as_of_utc"])
    if not instant(grant["start_utc"]) <= when < instant(grant["end_utc"]):
        return "WINDOW"
    return "NONE"


if __name__ == "__main__":
    try:
        payload = sys.stdin.buffer.read(4097)
        if len(payload) > 4096 or len(sys.argv) != 1:
            raise ValueError
        failure = compare(json.loads(payload.decode(), object_pairs_hook=fields))
    except (OSError, ValueError, TypeError, RecursionError):
        failure = "INVALID_INPUT"
    stop = int(failure != "NONE")
    print(json.dumps(dict(decision="HOLD" if stop else "CONSISTENT_FOR_REVIEW",
                          execution_authorized=False, STOP=stop, FIRST_FAIL=failure)))
    sys.exit(stop)
