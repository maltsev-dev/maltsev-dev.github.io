#!/usr/bin/env python3
"""Checks that the keyboard shortcuts and the copy action are gone.

The check asserts that no emitted script binds the keys `1` to `4` and that
no emitted page advertises a shortcut. It also asserts that no emitted
script writes to the clipboard and that no emitted page holds a copy
control.

The check reads the build. It writes nothing into it.

Usage:
    python qa_shortcuts.py <build>
"""
import re
import sys
from pathlib import Path

# A key listener that compares the key of the event with a digit.
BY_KEY = re.compile(r"\.key\s*[!=]==?\s*['\"][1-4]['\"]")

# A key listener that names the code of the key.
BY_CODE = re.compile(r"['\"]Digit[1-4]['\"]")

# A key listener that compares the number of the key.
BY_NUMBER = re.compile(r"\.keyCode\s*[!=]==?\s*(49|50|51|52)\b")

# The writes to the clipboard.
CLIPBOARD = (
    re.compile(r"clipboard\s*\.\s*writeText"),
    re.compile(r"navigator\s*\.\s*clipboard"),
    re.compile(r"execCommand\s*\(\s*['\"]copy['\"]"),
)

# The attribute of the element that advertises a shortcut.
SHORTCUT = "data-goto"

# The attribute of the element that copies.
COPY = "data-copy"


def scripts(build):
    """Return the scripts of the build."""
    return [(path.relative_to(build).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
            for path in sorted(build.rglob("*.js"))]


def pages(build):
    """Return the pages of the build."""
    return [(path.relative_to(build).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
            for path in sorted(build.rglob("*.html"))]


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    bound = []
    for name, body in scripts(build):
        for pattern, what in ((BY_KEY, "the key"), (BY_CODE, "the code"), (BY_NUMBER, "the number")):
            for match in pattern.finditer(body):
                bound.append(f"{name}: {what} {match.group(0).strip()}")
    if bound:
        ok = False
        lines.append(f"FAIL {len(bound)} script(s) bind the keys 1 to 4:")
        for name in bound[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no script binds the keys 1 to 4")

    advertised = []
    for name, body in pages(build):
        if SHORTCUT in body:
            advertised.append(name)
    if advertised:
        ok = False
        lines.append(f"FAIL {len(advertised)} page(s) advertise a shortcut:")
        for name in advertised[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no page advertises a shortcut")

    writes = []
    for name, body in scripts(build):
        for pattern in CLIPBOARD:
            for match in pattern.finditer(body):
                writes.append(f"{name}: {match.group(0)}")
    if writes:
        ok = False
        lines.append(f"FAIL {len(writes)} script(s) write to the clipboard:")
        for name in writes[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no script writes to the clipboard")

    controls = []
    for name, body in pages(build):
        if COPY in body or "clipboard" in body.lower():
            controls.append(name)
    if controls:
        ok = False
        lines.append(f"FAIL {len(controls)} page(s) hold a copy control:")
        for name in controls[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no page holds a copy control")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_shortcuts.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the shortcuts and the copy action are gone" if ok else "FAIL a shortcut or a copy action is still there")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
