"""Offline integration tests. Every subprocess gets a fresh scratch HOME."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
SKILLS = ROOT / "skills"
PINS = {
    "decepticon-redteam-ops-v1": "546ffded2c29de9be80be06bfa420fe35fac35b5eb281537ee40ed9a1859ecff",
    "hermes-appsec-roe-v1": "fcbeb982a675656a57d65aee1fbb1b29e35adeb95e2cffebb7343669696cb8a8",
    "hermes-re-triage-v1": "9c71dee20486354a146c439b3afbe0cb5543fdc5635ba0805c147de55f84d545",
    "hermes-skill-eval-v1": "c7b483212a0d7752b0563cb755a5d9aaf76888f9258cce0b3ccf0721c722332d",
    "reef-multiagent-memory-v1": "5d67eed02426c96da583b26f861c21190c7b74a415e744362640e577ad00cad7",
    "reverse-skill-binary-audit-v1": "9eb8e8005f982e68761c82097f8800d91dc1444a4b558f8e0221b2cd55f6df25",
}
REVIEW, PREVIEW, LAYOUT, SCORE, RECEIPTS, FILE = PINS
FOLDERS = (".gemini/config/skills", ".claude/skills", ".codex/skills")
ALL = ("--target", "antigravity", "--target", "claude", "--target", "codex")


class Scratch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.home = self.work / "test home"

    def run_cli(self, script, *args, data=b"", status=0):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", script, *args],
                              env={"HOME": str(self.work)}, cwd=self.work, input=data,
                              capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, status, (proc.stdout, proc.stderr))
        self.assertNotIn(b"Traceback", proc.stderr)
        return proc.stdout.decode()


class Installer(Scratch):
    def install(self, *args, root=ROOT, home=None, status=0):
        return self.run_cli(root / "install.py", "--home", home or self.home, *args, status=status)

    def test_list_and_preview_are_read_only(self):
        self.assertEqual(self.install("--list").splitlines(), list(PINS))
        steps = self.install(*ALL).splitlines()
        self.assertEqual(steps, [f"DRY-RUN copy {d}/{n}" for d in FOLDERS for n in PINS])
        self.assertIn("DRY-RUN symlink", self.install("--target", "codex", "--symlink"))
        self.assertFalse(any(self.work.iterdir()))

    def test_copy_all_targets(self):
        self.install(*ALL, "--apply")
        original = {p.relative_to(SKILLS): p.read_bytes() for p in SKILLS.rglob("*") if p.is_file()}
        for folder in FOLDERS:
            base = self.home / folder
            self.assertFalse(any(p.is_symlink() for p in base.rglob("*")))
            self.assertEqual({p.relative_to(base): p.read_bytes()
                              for p in base.rglob("*") if p.is_file()}, original)
        self.assertFalse((self.work / ".codex").exists())
        self.install(*ALL, "--apply", status=1)

    def test_symlinks_all_targets(self):
        self.install(*ALL, "--symlink", "--apply")
        for folder in FOLDERS:
            base = self.home / folder
            self.assertEqual({p.name for p in base.iterdir()}, set(PINS))
            for name in PINS:
                link = base / name
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.resolve(strict=True), SKILLS / name)
        self.assertFalse((self.work / ".gemini").exists())

    def test_symlink_subset_and_duplicate_options(self):
        self.install("--target", "claude", "--target", "claude", "--skills", REVIEW, FILE, FILE,
                     "--apply", "--symlink")
        folder = self.home / FOLDERS[1]
        self.assertEqual({p.name for p in folder.iterdir()}, {REVIEW, FILE})
        for item in folder.iterdir():
            self.assertTrue(item.is_symlink())
            self.assertEqual(item.resolve(), SKILLS / item.name)

    def test_late_conflict_does_not_create_earlier_targets(self):
        last = self.home / FOLDERS[-1] / FILE
        last.parent.mkdir(parents=True)
        last.write_bytes(b"keep")
        self.install(*ALL, "--copy", "--apply", status=1)
        self.assertEqual(last.read_bytes(), b"keep")
        self.assertEqual(list(self.home.iterdir()), [self.home / ".codex"])
        self.assertEqual(list(last.parent.iterdir()), [last])

    def test_broken_link_and_redirected_parent(self):
        target = self.home / FOLDERS[1] / FILE
        target.parent.mkdir(parents=True)
        target.symlink_to(self.work / "missing")
        self.install("--target", "claude", "--symlink", "--apply", status=1)
        self.assertTrue(target.is_symlink())
        outside = self.work / "outside"
        outside.mkdir()
        (self.home / ".codex").symlink_to(outside)
        self.install("--target", "codex", "--apply", status=1)
        self.install("--target", "codex", "--apply", home=self.home / ".codex", status=1)
        self.assertFalse(any(outside.iterdir()))

    def test_traversal_and_ambiguous_intent(self):
        for args in (("--skills", "../escape"), ("--skills", "/escape"),
                     ("--skills", FILE, "unknown"), ("--target", "../other"),
                     ("--list",), ("--copy", "--symlink")):
            with self.subTest(args=args):
                self.install(*ALL, "--apply", *args, status=2)
        for home in (self.home / ".." / "escape", "relative"):
            self.install(*ALL, "--apply", home=home, status=2)
        self.install(*ALL, home="/", status=2)
        self.install("--apply", status=2)
        self.install(*ALL, "--app", status=2)
        self.assertFalse(any(self.work.iterdir()))

    def test_modified_source_rejected_before_writes(self):
        for kind in ("bytes", "extra", "link", "manifest"):
            with self.subTest(kind=kind):
                root = self.work / kind
                shutil.copytree(SKILLS, root / "skills")
                for f in ("install.py", "SHA256SUMS"):
                    shutil.copyfile(ROOT / f, root / f)
                skill = root / "skills" / REVIEW
                if kind == "bytes":
                    (skill / "SKILL.md").write_bytes(b"changed")
                elif kind == "extra":
                    (skill / "unexpected.txt").touch()
                elif kind == "link":
                    (skill / "scripts").rename(root / "saved")
                    (skill / "scripts").symlink_to(SKILLS / REVIEW / "scripts")
                else:
                    (root / "SHA256SUMS").write_bytes(b"")
                self.install(*ALL, "--symlink", "--apply", root=root, status=1)
                self.assertFalse(self.home.exists())


class Helpers(Scratch):
    def demo(self, name, filename, *args, data=b"", fail=None):
        path = SKILLS / name / "scripts" / filename
        self.assertEqual(path.suffix, ".py")
        self.assertTrue(os.access(path, os.X_OK))
        result = json.loads(self.run_cli(path, *args, data=data, status=int(fail is not None)))
        if fail:
            self.assertEqual((result["decision"], result["STOP"], result["FIRST_FAIL"]),
                             ("HOLD", 1, fail))
        return result

    def example(self, name):
        doc = (SKILLS / name / "SKILL.md").read_text()
        return json.loads(doc.split("```json")[1].split("```")[0])

    def test_written_grant(self):
        example = self.example(REVIEW)

        def review(fail=None):
            return self.demo(REVIEW, "review_roe.py", data=json.dumps(example).encode(), fail=fail)

        self.assertEqual(review()["decision"], "CONSISTENT_FOR_REVIEW")
        example["request"]["as_of_utc"] = example["grant"]["end_utc"]
        review("WINDOW")
        example["request"]["redacted"] = 1
        review("GRANT_OR_REDACTION")
        self.demo(REVIEW, "review_roe.py", data=b'{"grant":1,"grant":2}', fail="INVALID_INPUT")

    def test_synthetic_policy(self):
        start = "2026-12-15T10:00:00Z"
        result = self.demo(PREVIEW, "preview.py", start)
        self.assertEqual(result["decision"], "PREVIEW_ONLY")
        self.assertIs(result["execution_authorized"], False)
        self.demo(PREVIEW, "preview.py", "2026-12-15T11:00:00Z", fail="WINDOW")
        self.demo(PREVIEW, "preview.py", start, "other", fail="SCOPE")

    def test_sealed_layout(self):
        raw = (SKILLS / LAYOUT / "fixture.json").read_bytes()
        result = self.demo(LAYOUT, "layout.py", data=raw)
        self.assertEqual((result["decision"], result["offset"], result["bytes"],
                          result["bits_per_byte"]), ("STATIC_ONLY", 52, 8, 2.5))
        self.demo(LAYOUT, "layout.py", data=raw + b" ", fail="FIXTURE")

    def test_held_score(self):
        raw = (SKILLS / SCORE / "fixture.json").read_bytes()
        result = self.demo(SCORE, "score.py", data=raw)
        self.assertEqual((result["decision"], result["clean"], result["runs"],
                          result["basis_points"], result["holds_retained"]), ("HOLD", 1, 4, 2500, 19))
        self.assertIs(result["repeated_defect"], True)
        self.assertIs(result["release_authorized"], False)
        self.demo(SCORE, "score.py", data=raw[:-1], fail="FIXTURE")

    def test_receipt_conflicts(self):
        a, b = self.example(RECEIPTS)

        def merge(rows, fail=None):
            return self.demo(RECEIPTS, "provenance.py", data=json.dumps(rows).encode(), fail=fail)

        result = merge([b, a, b])
        self.assertEqual(result["decision"], "LOCAL_PROVENANCE_ONLY")
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual(result["records_sha256"], merge([a, b])["records_sha256"])
        c = dict(b, outcome="fail")
        self.assertEqual(len(merge([a, c], "OUTCOME_CONFLICT")["records"]), 2)
        merge([b, c], "RUN_CONFLICT")
        merge([dict(a, run=True)], "INVALID_INPUT")

    def test_file_identity(self):
        copy = self.work / "evidence-000017.bin"
        copy.write_bytes(b"abc")
        result = self.demo(FILE, "file_receipt.py", copy.name, sha256(b"abc").hexdigest())
        self.assertEqual((result["decision"], result["bytes"]), ("METADATA_ONLY", 3))
        self.assertIs(result["expected_match"], True)
        self.demo(FILE, "file_receipt.py", copy.name, "0" * 64, fail="DIGEST_MISMATCH")
        self.demo(FILE, "file_receipt.py", "../" + copy.name, fail="COPY_NAME")
        link = self.work / "evidence-000018.bin"
        link.symlink_to(copy)
        self.demo(FILE, "file_receipt.py", link.name, fail="COPY_TYPE_OR_SIZE")


class Integrity(unittest.TestCase):
    def test_provenance(self):
        self.assertEqual({p.name for p in SKILLS.iterdir()}, set(PINS))
        for name, pin in PINS.items():
            self.assertEqual(sha256((SKILLS / name / "SKILL.md").read_bytes()).hexdigest(), pin)
        self.assertEqual(len(list(SKILLS.rglob("*.py"))), 6)
        listings = list(SKILLS.rglob("*.py.txt"))
        self.assertEqual(len(listings), 9)
        for path in listings:
            self.assertFalse(os.access(path, os.X_OK))

    def test_inactive_governance(self):
        policies = [json.loads(p.read_bytes()) for p in SKILLS.glob("*/governance.json")]
        self.assertEqual(len(policies), 3)
        for doc in policies:
            self.assertIsNone(doc["entrypoint"])
            self.assertEqual(doc["holds"], policies[0]["holds"])
            self.assertEqual(len(doc["holds"]), 19)
            self.assertEqual(set(doc["holds"].values()), {"HELD"})
            self.assertEqual((doc["released_holds"], doc["DELETE_AUTHORIZED"]), ([], 0))
            for key in ("active", "auto_promote", "network_allowed", "provider_calls_authorized",
                        "release_authorized"):
                self.assertIs(doc[key], False)


class Privacy(unittest.TestCase):
    # Scan file names and bytes without printing a potential secret in CI.
    forbidden = re.compile(
        rb"(?i)/(?:users|home|private/var/folders)/|[a-z0-9]+cchg|[a-z0-9]+[-_]operator"
        rb"|[a-z0-9_.+-]+@(?!example\.invalid\b)[a-z0-9.-]+\.[a-z]{2,}\b"
        rb"|(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)|fd7a[:]115c:a1e0:|\.ts\.net\b"
        rb"|-{5}BEGIN [^\n]*PRIVATE KEY|(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-)[\w-]{12,}"
        rb"|(?:AKIA|ASIA)[A-Z0-9]{16}|Bearer\s+[a-z0-9._-]{12,}"
        rb"|(?:password|token|secret|api[_-]?key)[\"']?\s*[:=]\s*[\"']?[a-z0-9_+/.-]{12,}"
    )

    def test_worktree(self):
        stack = [ROOT]
        count = 0
        while stack:
            for path in stack.pop().iterdir():
                if path == ROOT / ".git":
                    continue
                self.assertFalse(path.is_symlink(), "unexpected link in repository")
                if path.is_dir():
                    stack.append(path)
                    continue
                self.assertTrue(path.is_file(), "expected regular file")
                name = os.fsencode(path.relative_to(ROOT))
                self.assertFalse(self.forbidden.search(name), "private file name")
                if self.forbidden.search(path.read_bytes()):
                    self.fail(f"potential private data in {path.relative_to(ROOT)}")
                count += 1
        self.assertGreaterEqual(count, 27)

    def test_scanner_controls(self):
        for sample in (b"/" + b"Users/person", b"100." + b"64.0.1",
                       b"fd7a" + b":115c:a1e0::1", b"-" * 5 + b"BEGIN PRIVATE KEY",
                       b"demo-" + b"operator", b"person" + b"@example.org", b"ghp_" + b"x" * 24):
            self.assertTrue(self.forbidden.search(sample))
        self.assertIsNone(self.forbidden.search(b"demo@example.invalid"))


if __name__ == "__main__":
    unittest.main()
