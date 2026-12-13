#!/usr/bin/env python3
"""Counts the HTML files of a build and names the four merged directories.

The check asserts that the build holds the number of HTML files the build
contract names, and that the four addresses the local filesystem merges hold
the page of the site and not the legacy document.

The local build holds 261 files and the Linux build holds 265. The four stubs
`/ABOUT/`, `/BLOG/`, `/EXPERIENCE/` and `/PROJECTS/` share a name with a
page, so a case-insensitive filesystem merges them and the build holds four
files less. The number therefore follows the filesystem, not the platform.

The check reads the build. It writes nothing into it.

Usage:
    python qa_count_files.py <build> [<build> ...]
"""
import os
import sys
import tempfile
from pathlib import Path

# The four addresses the local filesystem merges, the stub first.
MERGED = (
    ("ABOUT", "about"),
    ("BLOG", "blog"),
    ("EXPERIENCE", "experience"),
    ("PROJECTS", "projects"),
)

# The number of HTML files the build contract names, keyed by the case of the
# filesystem: 261 where the names merge, 265 where they do not.
EXPECTED = {False: 261, True: 265}


def case_sensitive(build):
    """Return True when the filesystem of the build keeps the case of a name.

    The four stubs share a name with a page, so a filesystem that keeps the
    case holds both files and a filesystem that does not holds one. The build
    is the witness, and nothing is written into it.
    """
    upper = build / "ABOUT" / "index.html"
    lower = build / "about" / "index.html"
    if upper.exists() and lower.exists():
        return not os.path.samefile(upper, lower)

    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "QaCaseProbe"
        probe.write_text("x", encoding="utf-8")
        return not (Path(tmp) / "qacasprobe").exists()


def is_legacy_stub(text):
    """Return True when the document is one of the legacy stubs.

    The stubs of the retired generator redirect with a script that replaces
    the page. The redirect documents of the build itself are plain meta
    refreshes, and a page of the site is not a redirect at all.
    """
    return 'window.location.replace' in text


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    pages = sorted(build.rglob("*.html"))
    count = len(pages)
    sensitive = case_sensitive(build)
    expected = EXPECTED[sensitive]
    kind = "case-sensitive" if sensitive else "case-insensitive"

    lines.append(f"build: {build}")
    lines.append(f"html files: {count} (the contract names {expected} on a {kind} filesystem)")
    if count == expected:
        lines.append(f"OK the build holds {count} HTML files")
    else:
        ok = False
        lines.append(f"FAIL the build holds {count} HTML files, the contract names {expected}")

    for upper, lower in MERGED:
        upper_file = build / upper / "index.html"
        lower_file = build / lower / "index.html"
        if not upper_file.exists() or not lower_file.exists():
            ok = False
            lines.append(f"FAIL {upper}/ and {lower}/ are not both in the build")
            continue
        if sensitive:
            # Two files: the stub keeps its name and its document.
            stub = is_legacy_stub(upper_file.read_text(encoding="utf-8"))
            page = is_legacy_stub(lower_file.read_text(encoding="utf-8"))
            if not stub or page:
                ok = False
                lines.append(f"FAIL {upper}/ holds the legacy document and {lower}/ holds the page")
            else:
                lines.append(f"OK {upper}/ holds the legacy document and {lower}/ holds the page")
        else:
            # One file: the page of the site won the name.
            #
            # The page of a section is a redirect document now, so a refresh
            # says nothing about who won the name. The legacy stub is the
            # document that replaces itself with a script, and the page of
            # the site never does.
            if is_legacy_stub(lower_file.read_text(encoding="utf-8")):
                ok = False
                lines.append(f"FAIL {upper}/ and {lower}/ hold the legacy document and not the page")
            else:
                lines.append(f"OK {upper}/ and {lower}/ are merged and hold the page")

    lines.append("the four merged directories: " + ", ".join(f"{u}/ and {l}/" for u, l in MERGED))
    return lines, ok


def main(argv):
    """Run the check over every build named on the command line."""
    if not argv:
        print("usage: python qa_count_files.py <build> [<build> ...]", file=sys.stderr)
        return 2

    failed = []
    for arg in argv:
        build = Path(arg).resolve()
        if not build.is_dir():
            print(f"[FAIL] the build {build} is missing")
            failed.append(arg)
            continue
        lines, ok = check(build)
        print("\n".join(lines))
        if not ok:
            failed.append(arg)

    if failed:
        print(f"FAIL {len(failed)} build(s) do not match the build contract")
        return 1
    print("PASS the file count of every build matches the build contract")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
