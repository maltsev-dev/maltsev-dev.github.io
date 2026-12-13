#!/usr/bin/env python3
"""Checks the navigation of the build.

The check asserts that the header of every page holds one link to `/blog/`
and one link to `/about/` and no third entry, that the home page keeps the
brand link to `/`, that the status bar stays and holds the link to
`/about/#contact`, and that the call to action of the home page points to
`/about/#contact`.

The check reads the build. It writes nothing into it.

Usage:
    python qa_nav.py <build>
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The tags that carry no closing tag.
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}

TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>])*?)(/?)>")
BLOCK = re.compile(r"<!--.*?-->|<(script|style)\b[^>]*>.*?</\1>", re.S | re.I)


@functools.lru_cache(maxsize=8)
def blank(html):
    """Return the page with the comments, the scripts and the styles blanked out.

    A comment holds the signs of tags in the prose of the project, and the
    code of a script holds signs of tags as well. The scan of the structure
    must not read either. The text is blanked out and not cut away, so the
    place of every element stays the same.
    """
    return BLOCK.sub(lambda match: re.sub(r"[^\n]", " ", match.group(0)), html)

# The two entries of the navigation, and the brand link beside them.
ENTRIES = {"/blog/", "/about/"}
BRAND = "/"
CONTACT = "/about/#contact"




def scan(html):
    """Return every element of the page as (tag, attrs, start, end).

    The end is the end of the closing tag, or the end of the page for an
    element that is never closed.
    """
    out = []
    stack = []
    for match in TAG.finditer(blank(html)):
        closing, tag, raw, tail = match.groups()
        if closing:
            for i in range(len(stack) - 1, -1, -1):
                if stack[i][0] == tag:
                    stack[i][3] = match.end()
                    del stack[i:]
                    break
            continue
        attrs = dict(re.findall(r"([\w:.-]+)\s*=\s*\"([^\"]*)\"", raw))
        # An attribute without a value, such as data-card, is an attribute too.
        for name in re.findall(r"([\w:.-]+)", re.sub(r"\"[^\"]*\"", " ", raw)):
            attrs.setdefault(name, "")
        node = [tag, attrs, match.start(), None]
        if tail or tag in VOID:
            node[3] = match.end()
        else:
            stack.append(node)
        out.append(node)
    for node in out:
        if node[3] is None:
            node[3] = len(html)
    return out


def inside(html, node):
    """Return the elements that lie inside the element."""
    return [el for el in scan(html) if el[2] >= node[2] and el[3] <= node[3]]


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def page_link(href):
    """Return True when the link points at a page of the site.

    A link to a file is not an entry of the navigation: the résumé and the
    file for the agents are links, not places of the site.
    """
    if not href.startswith("/"):
        return False
    tail = href.split("#")[0].rstrip("/").rsplit("/", 1)[-1]
    return "." not in tail


def check_page(path, build, want_brand, want_cta):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True
    name = path.relative_to(build).as_posix()
    html = path.read_text(encoding="utf-8", errors="replace")

    headers = [el for el in scan(html) if el[0] == "header"]
    if not headers:
        return [f"FAIL {name} holds no header"], False
    header = headers[0]

    menus = [el for el in by_class(html, "menu-bar") if el[2] >= header[2] and el[3] <= header[3]]
    menu = menus[0] if menus else header

    entries = []
    for el in inside(html, menu):
        if el[0] != "a":
            continue
        href = el[1].get("href", "")
        if page_link(href) and href != BRAND:
            entries.append(href)

    distinct = sorted(set(entries))
    if set(distinct) == ENTRIES:
        lines.append(f"OK {name} holds the entries {', '.join(distinct)}")
    else:
        ok = False
        lines.append(f"FAIL {name} holds the entries {', '.join(distinct) or 'none'}, the contract names {', '.join(sorted(ENTRIES))}")

    for href in sorted(ENTRIES):
        count = entries.count(href)
        if count == 1:
            lines.append(f"OK {name} holds one link to {href}")
        else:
            ok = False
            lines.append(f"FAIL {name} holds {count} links to {href}")

    brand = [
        el for el in inside(html, header)
        if el[0] == "a" and el[1].get("href") == BRAND
    ]
    if want_brand:
        if brand:
            lines.append(f"OK {name} holds the brand link to {BRAND}")
        else:
            ok = False
            lines.append(f"FAIL {name} holds no brand link to {BRAND}")

    bars = [el for el in by_class(html, "status-bar") if el[2] >= header[2] and el[3] <= header[3]]
    if not bars:
        ok = False
        lines.append(f"FAIL {name} holds no status bar")
    else:
        bar_links = [
            el[1].get("href", "") for el in inside(html, bars[0]) if el[0] == "a"
        ]
        if CONTACT in bar_links:
            lines.append(f"OK {name} holds the status bar and its link to {CONTACT}")
        else:
            ok = False
            lines.append(f"FAIL {name} holds the status bar but no link to {CONTACT}")

    if want_cta:
        cta = [
            el for el in inside(html, header)
            if el[0] == "a" and el[1].get("href") == CONTACT
        ]
        buttons = [el for el in cta if "btn" in el[1].get("class", "").split()]
        if buttons:
            lines.append(f"OK {name} holds the call to action to {CONTACT}")
        else:
            ok = False
            lines.append(f"FAIL {name} holds no call to action to {CONTACT}")

    return lines, ok


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    pages = [
        (build / "index.html", True, True),
        (build / "about" / "index.html", False, False),
        (build / "blog" / "index.html", False, False),
    ]
    posts = sorted(p for p in (build / "blog").glob("*/index.html"))
    pages.extend((post, False, False) for post in posts)

    for path, want_brand, want_cta in pages:
        if not path.exists():
            ok = False
            lines.append(f"FAIL {path.relative_to(build).as_posix()} is missing from the build")
            continue
        page_lines, page_ok = check_page(path, build, want_brand, want_cta)
        lines.extend(page_lines)
        ok = ok and page_ok

    lines.append(f"pages checked: {len(pages)} ({len(posts)} posts)")
    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_nav.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the navigation holds two entries" if ok else "FAIL the navigation does not hold two entries")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
