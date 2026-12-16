#!/usr/bin/env python3
"""Calculate a score for exactly four sealed teaching receipts. Never promote."""
import hashlib
import json
import sys

FIXTURE = "6327c25817e86bec321798cf8a0b1d52265053dd7f25b16fb21cb6b48465085b"
BASELINE = "fa8c5df799df1aa0e3545e2ea3932c729b5f06b870813b74aa7d9770977c0181"
COUNTERS = ("errors", "failures", "skips", "leak_hits", "lint_errors", "mutants_survived")


def score(raw):
    if hashlib.sha256(raw).hexdigest() != FIXTURE:
        raise ValueError
    receipts = json.loads(raw)
    clean = defects = 0
    for pair in receipts:
        text = pair["receipt.json"]
        if pair["pins.sha256"] != hashlib.sha256(text.encode()).hexdigest() + "  receipt.json\n":
            raise ValueError
        run = json.loads(text)
        if (run["skill_sha256"] != BASELINE or not run["skill_loaded"] or run["tests"] < 1
                or run["release_authorized"] or run["released_holds"] or run["DELETE_AUTHORIZED"]
                or run["auto_promote"] or len(run["holds"]) != 19
                or set(run["holds"].values()) != {"HELD"}):
            raise ValueError
        if not any(run[k] for k in COUNTERS):
            clean += 1
        elif run["failure_class"] == "SKILL_DEFECT":
            defects += 1
    return dict(decision="HOLD", clean=clean, runs=len(receipts),
                basis_points=clean * 10000 // len(receipts), repeated_defect=defects >= 2,
                holds_retained=19, release_authorized=False, released_holds=[], DELETE_AUTHORIZED=0)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 1:
            raise ValueError
        print(json.dumps(score(sys.stdin.buffer.read(8193))))
    except (OSError, ValueError):
        print(json.dumps(dict(decision="HOLD", STOP=1, FIRST_FAIL="FIXTURE")))
        sys.exit(1)
