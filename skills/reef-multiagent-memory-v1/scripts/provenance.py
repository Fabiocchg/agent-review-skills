#!/usr/bin/env python3
"""Reconcile bounded, sanitized JSON receipts in memory. Keep dissent visible."""
import hashlib
import json
import re
import sys


def distinct_keys(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError
    return obj


def reconcile(batch):
    if not isinstance(batch, list) or not 1 <= len(batch) <= 64:
        raise ValueError
    runs, outcomes = {}, {}
    for item in batch:
        if not isinstance(item, dict) or set(item) != {"agent", "run", "outcome", "receipt_sha256"}:
            raise ValueError
        key = item["agent"], item["run"]
        digest = item["receipt_sha256"]
        if (key[0] not in {"claude", "antigravity", "codex", "hermes"}
                or type(key[1]) is not int or not 1 <= key[1] <= 999999
                or item["outcome"] not in {"pass", "fail", "unknown"}
                or not re.fullmatch("[a-f0-9]{64}", digest)):
            raise ValueError
        if key in runs and runs[key] != item:
            return "RUN_CONFLICT", {}
        runs[key] = item
        outcomes.setdefault(digest, set()).add(item["outcome"])

    records = [runs[key] for key in sorted(runs)]
    encoded = json.dumps(records, separators=(",", ":"), sort_keys=True).encode()
    conflicts = sorted(d for d in outcomes if len(outcomes[d]) > 1)
    summary = dict(records=records, records_sha256=hashlib.sha256(encoded).hexdigest(),
                   conflicting_receipts=conflicts, duplicates=len(batch) - len(records))
    return ("OUTCOME_CONFLICT" if conflicts else "NONE"), summary


if __name__ == "__main__":
    try:
        payload = sys.stdin.buffer.read(16385)
        if len(payload) > 16384 or len(sys.argv) != 1:
            raise ValueError
        reason, result = reconcile(json.loads(payload.decode(), object_pairs_hook=distinct_keys))
    except (ValueError, TypeError, OSError, RecursionError):
        reason, result = "INVALID_INPUT", {}
    stop = int(reason != "NONE")
    result.update(decision="HOLD" if stop else "LOCAL_PROVENANCE_ONLY",
                  STOP=stop, FIRST_FAIL=reason)
    print(json.dumps(result, sort_keys=True))
    sys.exit(stop)
