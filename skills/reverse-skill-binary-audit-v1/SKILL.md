---
name: reverse-skill-binary-audit-v1
description: Compute size, modification time and SHA-256 for one approved local file copy. Use for passive identity checks only.
---

# Compare one evidence copy

Draft · `PROPOSED_ONLY_PUBLISH=HELD`. Use an existing approved, non-sensitive working copy in a dedicated local directory. Leave the original alone. Never execute, inspect the format, unpack, or upload the copy.

1. Verify the copy's provenance and the permission to hash it. The helper accepts only a basename like `evidence-000017.bin` with exactly six ASCII digits, a regular file with one link, and at most 64 MiB. Stop if the approved copy does not fit. Do not rename or move the original.
2. From the copy's directory invoke [file_receipt.py](scripts/file_receipt.py) with its absolute path. Supply the optional independent lowercase SHA-256 as the second argument. Omit it only for inventory.
3. Retain the copy reference, byte count, `mtime_ns`, digest and `expected_match`. A null match means no comparison took place. A mismatch or any read failure returns `HOLD` and exits nonzero. Record the discrepancy and stop.

Synthetic example for an already provided three-byte copy containing `abc` without a newline. Substitute the absolute helper path.

```text
python3 -I -B /path/to/scripts/file_receipt.py evidence-000017.bin ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

Expect `METADATA_ONLY`, `bytes=3` and `expected_match=true`. The file timestamps come from the local filesystem. Matching bytes alone establish neither origin nor safety.
