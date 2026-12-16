#!/usr/bin/env python3
"""Preview or place verified offline skill packages. Python 3.11+, POSIX."""
import argparse
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "7c35c8f09248b37943e9031266c42dd9294344391ab41cc128852c617fe0b21f"
TARGETS = {
    "antigravity": ".gemini/config/skills",
    "claude": ".claude/skills",
    "codex": ".codex/skills",
}


def read_file(path, digest):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 131072:
        raise ValueError("unexpected source type, link or size")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        data = stream.read(131073)
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"integrity check failed for {path.name}")
    return data


def packages():
    """Only trust names from the pinned manifest. Copy the very bytes checked."""
    manifest = read_file(ROOT / "SHA256SUMS", MANIFEST_SHA256).decode("ascii")
    entries = [line.split("  ", 1) for line in manifest.splitlines()]
    files = {Path(path): digest for digest, path in entries}
    folders = {d for p in files for d in p.parents if d != Path(".")}
    allowed = folders | files.keys()
    for folder in sorted(folders):
        base = ROOT / folder
        if not stat.S_ISDIR(base.lstat().st_mode):
            raise ValueError("expected a real source directory")
        if any(child.relative_to(ROOT) not in allowed for child in base.iterdir()):
            raise ValueError("unexpected content under skills")
    result = {}
    for path, digest in files.items():
        name = path.parts[1]
        relative = path.relative_to(Path("skills") / name)
        result.setdefault(name, {})[relative] = read_file(ROOT / path, digest)
    return result


@contextmanager
def directory(path, *, create=False, parent=None):
    """Walk by descriptor. Refuse symlinks on every destination component."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        for part in path.parts:
            try:
                child = os.open(part, flags, dir_fd=parent)
            except FileNotFoundError:
                if not create:
                    yield None
                    return
                os.mkdir(part, 0o700, dir_fd=parent)
                child = os.open(part, flags, dir_fd=parent)
            stack.callback(os.close, child)
            parent = child
        yield parent


def copy_package(parent, name, files):
    os.mkdir(name, 0o700, dir_fd=parent)
    with directory(Path(name), parent=parent) as root:
        if root is None:
            raise ValueError("destination disappeared")
        # Make the entry document visible last, after its supporting files.
        for path in sorted(files, key=lambda p: p == Path("SKILL.md")):
            with directory(path.parent, create=True, parent=root) as folder:
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                mode = 0o700 if path.suffix == ".py" else 0o600
                with os.fdopen(os.open(path.name, flags, mode, dir_fd=folder), "wb") as stream:
                    stream.write(files[path])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--list", action="store_true", help="list verified skills and exit")
    parser.add_argument("--target", choices=TARGETS, action="append", help="repeat for multiple agents")
    parser.add_argument("--skills", nargs="+", action="extend", metavar="NAME", help="default: all six")
    parser.add_argument("--home", type=Path, help="absolute home directory (default: current user's home)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--symlink", action="store_true", help="link each skill to this checkout")
    mode.add_argument("--copy", action="store_true", help="copy verified files (default)")
    parser.add_argument("--apply", action="store_true", help="write the plan (default: preview only)")
    args = parser.parse_args()
    if args.list and args.apply:
        parser.error("--list cannot apply changes")
    verified = packages()
    if args.list:
        print(*verified, sep="\n")
        return
    if not args.target:
        parser.error("select at least one --target or use --list")
    names = dict.fromkeys(args.skills or verified)
    if not names.keys() <= verified.keys():
        parser.error("unknown skill, use --list for exact names")
    home = args.home or Path.home()
    if not home.is_absolute() or ".." in home.parts or home == home.parent:
        parser.error("--home must be an absolute non-root path without traversal")
    # Standard macOS aliases used by temporary homes.
    if sys.platform == "darwin" and home.parts[1] in ("tmp", "var"):
        home = Path("/private").joinpath(*home.parts[1:])
    if home.is_relative_to(ROOT / "skills"):
        parser.error("refusing to install inside the source skills")

    plan = [(TARGETS[target], name) for target in dict.fromkeys(args.target) for name in names]
    for folder, name in plan:
        with directory(home / folder) as parent:
            if parent is not None:
                try:
                    os.stat(name, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                raise ValueError(f"conflict at {folder}/{name}")

    for folder, name in plan:
        if args.apply:
            with directory(home / folder, create=True) as parent:
                if args.symlink:
                    os.symlink(ROOT / "skills" / name, name, dir_fd=parent)
                else:
                    copy_package(parent, name, verified[name])
        print("APPLIED" if args.apply else "DRY-RUN", "symlink" if args.symlink else "copy",
              f"{folder}/{name}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"STOP=1 FIRST_FAIL={exc.strerror if isinstance(exc, OSError) else exc}")
