---
name: reef-multiagent-memory-v1
description: Reconcile sanitized run receipts across local agents, keep provenance and flag disagreement. Use for an offline handoff summary.
---

# Reconcile local receipts

Draft · `PROPOSED_ONLY_PUBLISH=HELD`. Use only existing, reviewed and sanitized receipt references. Keep prompts, transcripts, paths, personal data and free text out of the input. Verify the digest refers to the same sanitized receipt across reviewers. A digest-shaped string alone cannot prove this.

From this draft directory run `python3 -I -B scripts/provenance.py`. Supply a JSON array on standard input, with 1–64 records and at most 16384 UTF-8 bytes. Each record has exactly the four fields below.

```json
[
  {"agent":"claude","run":4,"receipt_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","outcome":"pass"},
  {"agent":"codex","run":7,"receipt_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","outcome":"pass"}
]
```

- Use `antigravity`, `claude`, `codex` or `hermes` and an integer run number from 1 to 999999, unique per agent within the batch. Outcomes are `pass`, `fail` and `unknown`. Supply lowercase SHA-256.
- Expect `LOCAL_PROVENANCE_ONLY`, two records and zero duplicates for the example. Exact repeats collapse. Distinct reviewers remain attributed. The digest covers the sorted, deduplicated record array with sorted keys and compact JSON.
- Stop on a nonzero exit or missing result. A reused run with different data gives `RUN_CONFLICT`. Disagreement on the same receipt gives `OUTCOME_CONFLICT` and retains both observations for human review. Never resolve a conflict by majority vote.

Success describes the reconciliation only. Preserve failed and unknown outcomes. The helper emits local JSON to standard output. It does not retrieve records, call agents, persist memory, update policy, or approve publication.
