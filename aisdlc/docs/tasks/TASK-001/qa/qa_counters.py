#!/usr/bin/env python3
"""Checks the counters of the home page.

The check asserts that the four counters of the home page keep their values
and that they follow the sections they name: the years counter points at the
career of the profile page, the skills counter at the toolkit and the systems
counter at the projects.

The notes counter is equal to the number of the posts of the repository, and
the years counter is equal to the years counter of the base build.

The check reads the two builds and the repository. It writes nothing into
any of them.

Usage:
    python qa_counters.py <base-build> <new-build> [<repo-root>]
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The counters of the home page, named by the section they point at.
COUNTERS = (
    ("/about/#experience", "the years counter"),
    ("/about/#skills", "the skills counter"),
    ("/about/#projects", "the systems counter"),
    ("/blog/", "the notes counter"),
)

# The values the counters must read.
SKILLS = "24"
SYSTEMS = "12"

TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>])*?)(/?)>")
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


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


def scan(html):
    """Return every element of the page as (tag, attrs, start, end)."""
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


def text_of(html, node):
    """Return the text of an element, without the tags."""
    inner = blank(html)[node[2]:node[3]]
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", inner)).split())


def counters(html):
    """Return the counters of the home page: the address and the value."""
    out = {}
    for node in scan(html):
        if node[0] != "a":
            continue
        href = node[1].get("href", "")
        value = text_of(html, node)
        if value.isdigit():
            out.setdefault(href, value)
    return out


def labels(html):
    """Return the label of every counter of the home page."""
    out = {}
    for node in scan(html):
        if node[0] != "dt":
            continue
        text = text_of(html, node)
        for anchor in scan(html):
            if anchor[0] == "a" and anchor[1].get("href", "") in counters(html):
                out.setdefault(anchor[1]["href"], text)
    return out


def repo_root(argv):
    """Return the root of the repository."""
    if len(argv) > 2:
        return Path(argv[2]).resolve()
    return Path(__file__).resolve().parents[5]


def check(base, new, root):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    home = new / "index.html"
    if not home.exists():
        return [f"FAIL index.html is missing from the build {new}"], False
    html = home.read_text(encoding="utf-8", errors="replace")
    values = counters(html)
    names = labels(html)

    posts = len(list((root / "src" / "content" / "posts").glob("*.md"))) if (root / "src" / "content" / "posts").is_dir() else 0

    base_html = (base / "index.html").read_text(encoding="utf-8", errors="replace")
    base_values = counters(base_html)
    base_years = ""
    for href, value in base_values.items():
        label = labels(base_html).get(href, "")
        if "year" in label.lower():
            base_years = value
            break
    if not base_years and base_values:
        base_years = list(base_values.values())[0]

    for href, what in COUNTERS:
        value = values.get(href)
        if value is None:
            ok = False
            lines.append(f"FAIL {what} has no link to {href}")
            continue
        lines.append(f"OK {what} points at {href} and reads {value} ({names.get(href, '')})")

    years = values.get("/about/#experience")
    if years is not None and base_years and years != base_years:
        ok = False
        lines.append(f"FAIL the years counter reads {years}, the base build reads {base_years}")
    elif years is not None:
        lines.append(f"OK the years counter reads {years}, as the base build")

    skills = values.get("/about/#skills")
    if skills != SKILLS:
        ok = False
        lines.append(f"FAIL the skills counter reads {skills}, the contract names {SKILLS}")
    else:
        lines.append(f"OK the skills counter reads {skills}")

    systems = values.get("/about/#projects")
    if systems != SYSTEMS:
        ok = False
        lines.append(f"FAIL the systems counter reads {systems}, the contract names {SYSTEMS}")
    else:
        lines.append(f"OK the systems counter reads {systems}")

    notes = values.get("/blog/")
    if notes != str(posts):
        ok = False
        lines.append(f"FAIL the notes counter reads {notes}, the repository holds {posts} posts")
    else:
        lines.append(f"OK the notes counter reads {notes}, the repository holds {posts} posts")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_counters.py <base-build> <new-build> [<repo-root>]", file=sys.stderr)
        return 2

    base = Path(argv[0]).resolve()
    new = Path(argv[1]).resolve()
    for build in (base, new):
        if not build.is_dir():
            print(f"[FAIL] the build {build} is missing")
            return 2

    root = repo_root(argv)
    lines, ok = check(base, new, root)
    print(f"base build: {base}")
    print(f"new build: {new}")
    print(f"repository: {root}")
    print("\n".join(lines))
    print("PASS the counters of the home page hold" if ok else "FAIL a counter of the home page is wrong")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
