#!/usr/bin/env python3
"""Checks the dependencies of the project and the scripts of the build.

The check asserts that the project keeps its three dependencies and that the
lock file holds no new package, and that the emitted scripts hold no import
of a framework and no import of a module the project does not emit.

The dependencies of the base commit are read from Git, so the check does not
rest on a list written here.

The check reads the repository and the build. It writes nothing into either.

Usage:
    python qa_deps.py <build> [<repo-root>]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# The commit the base build was made from.
BASE_COMMIT = "d1b2059"

# The dependencies the project keeps.
DEPENDENCIES = {"astro", "@astrojs/mdx", "@astrojs/rss"}

# The specifier of an import.
SPECIFIER = re.compile(r"(?:from|import)\s*\(?\s*[\"']([^\"']+)[\"']")


def repo_root(argv):
    """Return the root of the repository."""
    if len(argv) > 1:
        return Path(argv[1]).resolve()
    return Path(__file__).resolve().parents[5]


def git(root, *args):
    """Run a git command in the repository and return its result."""
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def packages(lock):
    """Return the packages of a lock file."""
    data = json.loads(lock)
    return set((data.get("packages") or {}).keys())


def check(build, root):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    # The dependencies.
    current = json.loads((root / "package.json").read_text(encoding="utf-8"))
    base = json.loads(git(root, "show", f"{BASE_COMMIT}:package.json").stdout)
    names = set((current.get("dependencies") or {}).keys())
    if names == DEPENDENCIES:
        lines.append(f"OK the project keeps the dependencies {', '.join(sorted(names))}")
    else:
        ok = False
        lines.append(f"FAIL the project holds the dependencies {', '.join(sorted(names))}")

    changed = []
    for name in sorted(set(names) | set(base.get("dependencies") or {})):
        new_value = (current.get("dependencies") or {}).get(name)
        old_value = (base.get("dependencies") or {}).get(name)
        if new_value != old_value:
            changed.append(f"{name}: {old_value} -> {new_value}")
    if changed:
        ok = False
        lines.append(f"FAIL {len(changed)} dependency(ies) changed since {BASE_COMMIT}:")
        for name in changed:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK the dependencies are unchanged since {BASE_COMMIT}")

    # The lock file.
    old_lock = git(root, "show", f"{BASE_COMMIT}:package-lock.json").stdout
    new_lock = (root / "package-lock.json").read_text(encoding="utf-8")
    added = sorted(packages(new_lock) - packages(old_lock))
    if added:
        ok = False
        lines.append(f"FAIL the lock file holds {len(added)} new package(s):")
        for name in added[:20]:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK the lock file holds no new package ({len(packages(new_lock))} packages)")

    # The scripts of the build.
    emitted = sorted(build.rglob("*.js"))
    framework = []
    foreign = []
    for path in emitted:
        body = path.read_text(encoding="utf-8", errors="replace")
        for specifier in SPECIFIER.findall(body):
            if specifier.startswith(".") or specifier.startswith("/"):
                target = (path.parent / specifier).resolve()
                if not target.exists():
                    foreign.append(f"{path.relative_to(build).as_posix()} -> {specifier}")
            else:
                framework.append(f"{path.relative_to(build).as_posix()} -> {specifier}")
    if framework:
        ok = False
        lines.append(f"FAIL {len(framework)} script(s) hold an import of a framework:")
        for name in framework[:10]:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK none of the {len(emitted)} emitted scripts holds an import of a framework")

    if foreign:
        ok = False
        lines.append(f"FAIL {len(foreign)} script(s) hold an import of a module the project does not emit:")
        for name in foreign[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every import of an emitted script leads to a file of the build")

    # The scripts of the project live in one place.
    stray = []
    for path in sorted(root.rglob("*.js")):
        parts = path.relative_to(root).parts
        if parts[0].startswith(".") or parts[0] == "node_modules" or parts[0] == "dist":
            continue
        if parts[0] == "aisdlc":
            # The artifacts of the task framework, and the worktree of the
            # base commit that the research names. Neither is a part of the
            # site.
            continue
        if parts[:2] == ("src", "pages"):
            # A page module is the route of a page and not a script.
            continue
        if parts[:2] != ("src", "scripts"):
            stray.append(path.relative_to(root).as_posix())
    if stray:
        ok = False
        lines.append(f"FAIL {len(stray)} script(s) of the project live outside src/scripts/:")
        for name in stray[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every script of the project lives in src/scripts/")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_deps.py <build> [<repo-root>]", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    root = repo_root(argv)
    lines, ok = check(build, root)
    print(f"build: {build}")
    print(f"repository: {root}")
    print("\n".join(lines))
    print("PASS the stack holds no new dependency" if ok else "FAIL the stack changed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
