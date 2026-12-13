#!/usr/bin/env python3
"""Checks the legacy addresses of the manifest.

The check asserts that every one of the 137 routes of the manifest has a
file under `static/` whose path matches the route exactly, and that the
content of `static/` is unchanged since the base commit. The case of a path
is read from the Git index, because the local filesystem holds no case: a
route that keeps only a lowercase file is a route that a case-sensitive
filesystem would not serve.

It also resolves every route of the manifest against a build, so the snippet
and the deploy gate read the same list.

The check reads the repository and the build. It writes nothing into either.

Usage:
    python qa_legacy.py <build> [<repo-root>]
"""
import json
import subprocess
import sys
from pathlib import Path

# The commit the base build was made from. The stubs of the legacy site must
# not have changed since it.
BASE_COMMIT = "d1b2059"


def repo_root(argv):
    """Return the root of the repository."""
    if len(argv) > 1:
        return Path(argv[1]).resolve()
    # The snippet lives in aisdlc/docs/tasks/TASK-001/qa/, five levels below
    # the root of the repository.
    return Path(__file__).resolve().parents[5]


def git(root, *args):
    """Run a git command in the repository and return its output."""
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result


def manifest_routes(root):
    """Return the routes of the manifest of the legacy URLs."""
    data = json.loads((root / "_legacy-urls.json").read_text(encoding="utf-8"))
    return data.get("stubs", {})


def resolves(build, route):
    """Return True when the route resolves to a file of the build."""
    path = build / route.lstrip("/")
    if route.endswith("/"):
        return (path / "index.html").exists()
    if path.exists():
        return True
    return path.with_suffix(".html").exists()


def check(build, root):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    routes = manifest_routes(root)
    lines.append(f"build: {build}")
    lines.append(f"repository: {root}")
    lines.append(f"routes in the manifest: {len(routes)}")

    # The case of a path is read from the Git index.
    tracked = set(git(root, "ls-files", "static/").stdout.split("\n"))
    tracked.discard("")
    missing = []
    for route in sorted(routes):
        expected = "static" + (route + "index.html" if route.endswith("/") else route)
        if expected not in tracked:
            missing.append(route)
    if missing:
        ok = False
        lines.append(f"FAIL {len(missing)} route(s) have no file of the same case under static/:")
        for route in missing[:20]:
            lines.append(f"  {route}")
        if len(missing) > 20:
            lines.append(f"  ... and {len(missing) - 20} more")
    else:
        lines.append(f"OK every one of the {len(routes)} routes has a file of the same case under static/")

    # The content of the stubs must not have changed since the base commit.
    diff = git(root, "diff", "--quiet", BASE_COMMIT, "--", "static/")
    if diff.returncode == 0:
        lines.append(f"OK static/ is unchanged since {BASE_COMMIT}")
    else:
        ok = False
        lines.append(f"FAIL static/ has changed since {BASE_COMMIT}")
        for line in git(root, "diff", "--name-only", BASE_COMMIT, "--", "static/").stdout.split("\n"):
            if line.strip():
                lines.append(f"  {line}")

    # Every route must resolve against the build.
    resolved = [route for route in sorted(routes) if resolves(build, route)]
    if len(resolved) == len(routes):
        lines.append(f"OK all {len(resolved)} routes resolve to a file of the build")
    else:
        ok = False
        lines.append(f"FAIL {len(routes) - len(resolved)} route(s) resolve to nothing in the build")
        for route in sorted(routes):
            if route not in resolved:
                lines.append(f"  {route}")

    lines.append(f"resolved routes: {len(resolved)}")
    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_legacy.py <build> [<repo-root>]", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    root = repo_root(argv)
    if not (root / "_legacy-urls.json").is_file():
        print(f"[FAIL] the manifest of the legacy URLs is missing under {root}")
        return 2

    lines, ok = check(build, root)
    print("\n".join(lines))
    print("PASS every legacy route keeps its file" if ok else "FAIL a legacy route lost its file")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
