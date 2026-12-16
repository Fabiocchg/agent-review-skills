# Agent Review Skills

**Six offline checks for Antigravity, Claude Code, and Codex.** Compare a file with its expected hash, spot a disagreement between reviewers, or see why a test run needs another look. Each skill pairs a short guide with a Python script you can run yourself.

## Try it in 10 seconds

A review is scheduled from 10:00 to 11:00 UTC. What happens at each end of that hour?

Run this fictional example from the repository root with Python 3.11+ on macOS or Linux. You can leave your agent closed.

```sh
python3 -I -B -S skills/hermes-appsec-roe-v1/scripts/preview.py 2026-12-15T10:00:00Z
```

```json
{"decision": "PREVIEW_ONLY", "synthetic": true, "execution_authorized": false, "STOP": 0, "FIRST_FAIL": "NONE"}
```

**10:00 is inside the window.** The script exits with code `0`. Change `10:00:00Z` to `11:00:00Z` and you get `HOLD` with exit code `1`. The window has closed. Both runs are previews and neither grants permission to act.

## Pick a review

| What do you want to know? | Skill guide | What you get |
| --- | --- | --- |
| Did the file change? | [File check](skills/reverse-skill-binary-audit-v1/SKILL.md) | Compare one local copy with an expected SHA-256 hash. See its size and modification time without running it. |
| Did two agents disagree? | [Review handoff](skills/reef-multiagent-memory-v1/SKILL.md) | Remove duplicate results and see who reported different outcomes for the same evidence. |
| How often did the skill pass? | [Test results](skills/hermes-skill-eval-v1/SKILL.md) | Count every run in the four-run sample. One passes cleanly, two miss planted bugs and one fails a code style check. |
| Does the request match the written permission? | [Permission check](skills/decepticon-redteam-ops-v1/SKILL.md) | Compare the reviewer, time and file hash with the written terms for a redacted example. |
| Is the review window open? | [Time check](skills/hermes-appsec-roe-v1/SKILL.md) | See how a change of time or scope changes the decision in the example above. |
| Where is the data in this sample? | [File layout](skills/hermes-re-triage-v1/SKILL.md) | Find the eight bytes at offset 52 in a synthetic file and measure how varied they are. |

The layout and scoring scripts accept only their bundled samples. The guide links use the original skill IDs so you can match them to the output of `python3 -I -B -S install.py --list`.

## Preview first

Try one skill for Codex. This command checks the package and shows where the files would go. It writes nothing.

```sh
python3 -I -B -S install.py --target codex --skills reef-multiagent-memory-v1
```

```text
DRY-RUN copy .codex/skills/reef-multiagent-memory-v1
```

| Agent | Target flag | Destination under your home directory |
| --- | --- | --- |
| Antigravity | `--target antigravity` | `.gemini/config/skills/` |
| Claude Code | `--target claude` | `.claude/skills/` |
| Codex | `--target codex` | `.codex/skills/` |

Change the target to choose another agent, repeat `--target` for several, or omit `--skills` for all six. To keep copies separate from your agents, pass `--home` with an absolute path to a fresh folder in both the preview and the copy command.

**Ready to copy?** Add `--apply` only after checking the preview. The command below copies one skill into your Codex folder, where Codex may discover it.

```sh
python3 -I -B -S install.py --target codex --skills reef-multiagent-memory-v1 --apply
```

The installer never starts an agent. It checks for conflicts before writing and refuses to overwrite an existing skill. If a copy is interrupted, inspect the destination for partial files before trying again. The optional `--symlink` mode points directly at this checkout, so later edits take effect there too.

## Verify the files

[SHA256SUMS](SHA256SUMS) covers all 27 files in [skills/](skills/). The installer checks that list and every package file before making a plan. The six scripts ending in `.py` run offline. The nine `.py.txt` files are reference listings.

Run the tests with Python's standard library. They use temporary folders for copy and link checks, run all six examples and check for private data.

```sh
python3 -I -B -S test_install.py -v
```

[MIT License](LICENSE)
