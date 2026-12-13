#!/usr/bin/env python3
"""Checks the route files of a build.

The check asserts that the build holds a file for every route of the route
map, that the 69 posts and the 53 tag pages are there, and that the two
addresses which became redirects hold a redirect document and not the page
they used to be.

The check reads the build. It writes nothing into it.

Usage:
    python qa_route_files.py <build>
"""
import sys
from pathlib import Path

# The page routes of the route map.
PAGES = (
    "index.html",
    "about/index.html",
    "blog/index.html",
    "projects/index.html",
    "experience/index.html",
    "contact/index.html",
    "404.html",
)

# The generated addresses of the route map.
GENERATED = ("rss.xml", "sitemap.xml", "llms.txt", "llm.txt")

# The two page files that left the menu. Their addresses stay and hold a
# redirect document.
REDIRECTS = ("projects", "experience")

POSTS = 69
TAGS = 53


def is_redirect(text):
    """Return True when the document is a redirect document."""
    return 'http-equiv="refresh"' in text


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    for name in PAGES + GENERATED:
        path = build / name
        if path.exists():
            lines.append(f"OK {name} is in the build")
        else:
            ok = False
            lines.append(f"FAIL {name} is missing from the build")

    posts = [p for p in (build / "blog").rglob("index.html") if p.parent != build / "blog"]
    if len(posts) == POSTS:
        lines.append(f"OK {len(posts)} post files are under blog/")
    else:
        ok = False
        lines.append(f"FAIL {len(posts)} post files are under blog/, the contract names {POSTS}")

    tags = sorted(p for p in (build / "tags").iterdir() if p.is_dir()) if (build / "tags").is_dir() else []
    pages = []
    legacy = []
    for tag in tags:
        path = tag / "index.html"
        if not path.exists():
            ok = False
            lines.append(f"FAIL the tag page {tag.name}/ has no file")
            continue
        if is_redirect(path.read_text(encoding="utf-8")):
            legacy.append(tag.name)
        else:
            pages.append(tag.name)
    if len(pages) == TAGS:
        lines.append(f"OK {len(pages)} tag pages are under tags/")
    else:
        ok = False
        lines.append(f"FAIL {len(pages)} tag pages are under tags/, the contract names {TAGS}")
    lines.append(f"the legacy tag stubs under tags/: {', '.join(legacy) or 'none'}")

    for name in REDIRECTS:
        path = build / name / "index.html"
        if not path.exists():
            ok = False
            lines.append(f"FAIL the address {name}/ is missing from the build")
            continue
        text = path.read_text(encoding="utf-8")
        if is_redirect(text):
            lines.append(f"OK {name}/ holds a redirect document and not the old page")
        else:
            ok = False
            lines.append(f"FAIL {name}/ holds the old page and not a redirect document")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_route_files.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the build holds every route of the route map" if ok else "FAIL the build misses a route")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
