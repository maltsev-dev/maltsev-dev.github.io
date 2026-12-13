#!/usr/bin/env python3
"""Checks that every page holds its content in the HTML.

The check asserts that the writing index holds the titles of all 69 posts,
that the profile page holds the four channels, the 12 projects, the 6 stops
and the 24 skills, that the home page holds the counters, the three
pillars, the portrait and the architecture figure, and that every page route
holds a `main` element with text.

A visitor without JavaScript must read the whole site, so the content must
be in the HTML and not behind a script.

The check reads the build. It writes nothing into it.

Usage:
    python qa_nojs.py <build>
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

# The page routes of the route map.
ROUTES = (
    "index.html",
    "about/index.html",
    "blog/index.html",
    "projects/index.html",
    "experience/index.html",
    "contact/index.html",
    "404.html",
)

CHANNELS = 4
PROJECTS = 12
STOPS = 6
SKILLS = 24
PILLARS = 3
COUNTERS = 4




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


def page_text(html):
    """Return the text of the page, without the tags and without the code."""
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", blank(html))).split())


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def by_id(html, name):
    """Return the elements whose id is the name."""
    return [el for el in scan(html) if el[1].get("id") == name]


def inside(html, node):
    """Return the elements that lie inside the element."""
    return [el for el in scan(html) if el[2] >= node[2] and el[3] <= node[3]]


def channel_links(html, node):
    """Return the links of a block that lead to a channel."""
    out = []
    for el in inside(html, node):
        if el[0] != "a":
            continue
        href = el[1].get("href", "")
        if href.startswith("https://") or href.startswith("mailto:"):
            out.append(href)
    return out


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    # Every page route holds a main element with text.
    for route in ROUTES:
        path = build / route
        if not path.exists():
            ok = False
            lines.append(f"FAIL {route} is missing from the build")
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        mains = [el for el in scan(html) if el[0] == "main"]
        if "<html" not in html:
            lines.append(f"OK {route} is a redirect document and holds no page")
        elif mains and text_of(html, mains[0]):
            lines.append(f"OK {route} holds a main element with text")
        else:
            ok = False
            lines.append(f"FAIL {route} holds no main element with text")

    # The writing index holds the titles of all the posts.
    index = build / "blog" / "index.html"
    posts = sorted((build / "blog").glob("*/index.html"))
    if index.exists():
        text = page_text(index.read_text(encoding="utf-8", errors="replace"))
        missing = []
        for post in posts:
            html = post.read_text(encoding="utf-8", errors="replace")
            heads = [el for el in scan(html) if el[0] == "h1"]
            if not heads:
                missing.append(post.parent.name)
                continue
            title = text_of(html, heads[0])
            if title and title not in text:
                missing.append(title)
        if missing:
            ok = False
            lines.append(f"FAIL {len(missing)} title(s) of the posts are missing from the writing index:")
            for name in missing[:10]:
                lines.append(f"  {name}")
        else:
            lines.append(f"OK the writing index holds the titles of all {len(posts)} posts")
    else:
        ok = False
        lines.append("FAIL blog/index.html is missing from the build")

    # The profile page holds the channels, the projects, the stops and the skills.
    about = build / "about" / "index.html"
    if about.exists():
        html = about.read_text(encoding="utf-8", errors="replace")
        contact = by_id(html, "contact")
        if contact:
            links = channel_links(html, contact[0])
            if len(links) == CHANNELS:
                lines.append(f"OK the contact block holds {len(links)} channel links")
            else:
                ok = False
                lines.append(f"FAIL the contact block holds {len(links)} channel links, the contract names {CHANNELS}")
        else:
            ok = False
            lines.append("FAIL the profile page holds no contact block")

        for anchor, want, what in (("projects", PROJECTS, "projects"), ("experience", STOPS, "stops")):
            blocks = by_id(html, anchor)
            if not blocks:
                ok = False
                lines.append(f"FAIL the profile page holds no {what} block")
                continue
            details = [el for el in inside(html, blocks[0]) if el[0] == "details"]
            if len(details) == want:
                lines.append(f"OK the {what} block holds {len(details)} records")
            else:
                ok = False
                lines.append(f"FAIL the {what} block holds {len(details)} records, the contract names {want}")

        skills = by_id(html, "skills")
        if skills:
            names = by_class(html, "skill-name")
            if len(names) == SKILLS:
                lines.append(f"OK the toolkit holds {len(names)} skills")
            else:
                ok = False
                lines.append(f"FAIL the toolkit holds {len(names)} skills, the contract names {SKILLS}")
        else:
            ok = False
            lines.append("FAIL the profile page holds no toolkit block")
    else:
        ok = False
        lines.append("FAIL about/index.html is missing from the build")

    # The home page holds the counters, the pillars, the portrait and the figure.
    home = build / "index.html"
    if home.exists():
        html = home.read_text(encoding="utf-8", errors="replace")
        stats = by_class(html, "stat")
        if len(stats) == COUNTERS:
            lines.append(f"OK the home page holds {len(stats)} counters")
        else:
            ok = False
            lines.append(f"FAIL the home page holds {len(stats)} counters, the contract names {COUNTERS}")

        pillars = by_class(html, "pillar")
        if len(pillars) == PILLARS:
            lines.append(f"OK the home page holds {len(pillars)} pillars")
        else:
            ok = False
            lines.append(f"FAIL the home page holds {len(pillars)} pillars, the contract names {PILLARS}")

        if by_class(html, "portrait") or by_class(html, "tty-ascii"):
            lines.append("OK the home page holds the portrait")
        else:
            ok = False
            lines.append("FAIL the home page holds no portrait")

        if by_class(html, "stack"):
            lines.append("OK the home page holds the architecture figure")
        else:
            ok = False
            lines.append("FAIL the home page holds no architecture figure")
    else:
        ok = False
        lines.append("FAIL index.html is missing from the build")

    # A page that hides its content behind the reveal must be a page that
    # loads the script that un-hides it. The error page ships no site script,
    # so a `data-reveal` there leaves the whole page at opacity zero for every
    # visitor with JavaScript on.
    #
    # The site script reaches the page as a bundled module, so the marker is
    # the module of the layout, not the name of the file.
    #
    # The attribute is looked for in the markup and not in the text: the
    # `noscript` block of the head names the selector to reset it, and every
    # page holds that name.
    REVEAL = re.compile(r"<[a-zA-Z][^>]*\sdata-reveal")
    hidden = []
    for path in sorted(build.rglob("*.html")):
        html = path.read_text(encoding="utf-8", errors="replace")
        if not REVEAL.search(html):
            continue
        if "Base.astro_astro_type_script" in html:
            continue
        hidden.append(path.relative_to(build).as_posix())
    if hidden:
        ok = False
        lines.append(f"FAIL {len(hidden)} page(s) hide their content and load no script:")
        for name in hidden[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every page that hides its content loads the script that shows it")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_nojs.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS every page holds its content in the HTML" if ok else "FAIL a page hides its content")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
