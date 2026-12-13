#!/usr/bin/env python3
"""Checks the two redirects and the address of the contact page.

The check asserts that `/projects/`, `/experience/` and `/contact` hold a
redirect document: a meta refresh to the target, a canonical that names the
target and a visible link to it.

The target of a redirect is read in the form `/about/#projects`, so the
canonical of the site and the address of the link are read the same way.

The check reads the build. It writes nothing into it.

Usage:
    python qa_redirects.py <build>
"""
import re
import sys
from pathlib import Path

# The three addresses that became redirects, and where they lead.
REDIRECTS = (
    ("projects", "/about/#projects"),
    ("experience", "/about/#experience"),
    ("contact", "/about/#contact"),
)

REFRESH = re.compile(r"<meta[^>]+http-equiv=\"refresh\"[^>]+content=\"([^\"]*)\"")
CANONICAL = re.compile(r"<link[^>]+rel=\"canonical\"[^>]+href=\"([^\"]*)\"")
LINK = re.compile(r"<a[^>]+href=\"([^\"]*)\"")


def target_of(url):
    """Return the address of a URL in the form `/page/#fragment`.

    The site names its pages with a trailing slash and its fragments with a
    slash before them, so the canonical of the site and the address of a
    link are read the same way. The host comes off too: the canonical of a
    page is an absolute address, and the address of a link is a path.
    """
    url = url.split("#", 1)
    path = url[0].rstrip("/")
    if "://" in path:
        path = path.split("://", 1)[1]
        path = "/" + path.split("/", 1)[1] if "/" in path else "/"
    fragment = url[1] if len(url) > 1 else ""
    if fragment:
        return f"{path}/#{fragment}"
    return f"{path}/" if path else "/"


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    for name, want in REDIRECTS:
        path = build / name / "index.html"
        if not path.exists():
            ok = False
            lines.append(f"FAIL the address {name}/ is missing from the build")
            continue
        html = path.read_text(encoding="utf-8", errors="replace")

        refresh = REFRESH.search(html)
        if refresh and target_of(refresh.group(1).split(";")[-1].split("=")[-1].strip()) == want:
            lines.append(f"OK {name}/ holds a meta refresh to {want}")
        else:
            ok = False
            lines.append(f"FAIL {name}/ holds no meta refresh to {want}")

        canonical = CANONICAL.search(html)
        if canonical and target_of(canonical.group(1)) == want:
            lines.append(f"OK {name}/ holds a canonical that names {want}")
        else:
            ok = False
            lines.append(f"FAIL {name}/ holds no canonical that names {want}")

        links = [target_of(href) for href in LINK.findall(html)]
        if want in links:
            lines.append(f"OK {name}/ holds a visible link to {want}")
        else:
            ok = False
            lines.append(f"FAIL {name}/ holds no visible link to {want}")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_redirects.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the three addresses hold a redirect document" if ok else "FAIL an address holds no redirect document")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
