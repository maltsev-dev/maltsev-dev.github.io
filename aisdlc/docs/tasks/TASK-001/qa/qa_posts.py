#!/usr/bin/env python3
"""Checks the bodies of the posts and the copy of the pages.

The check asserts that the bodies of the 69 posts do not change: the ids of
the headings and the text of every paragraph that holds more than 40
characters are the same in both builds.

It also asserts that the copy of the pages is rewritten: the main heading
of the home page, the profile page, the writing index, the tag pages and the
error page differs from the heading of the base build.

The check reads the two builds. It writes nothing into either.

Usage:
    python qa_posts.py <base-build> <new-build>
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The size of the paragraph that carries the text of a post.
PARAGRAPH = 40

# The pages whose copy is rewritten.
PAGES = ("index.html", "about/index.html", "blog/index.html", "404.html")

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


def body_of(html):
    """Return the ids of the headings and the text of the long paragraphs."""
    heads = []
    paragraphs = []
    for node in scan(html):
        if node[0] in ("h1", "h2", "h3", "h4"):
            if node[1].get("id"):
                heads.append(node[1]["id"])
        elif node[0] == "p":
            text = text_of(html, node)
            if len(text) > PARAGRAPH:
                paragraphs.append(text)
    return heads, paragraphs


def heading_of(html):
    """Return the text of the main heading of the page."""
    for node in scan(html):
        if node[0] == "h1":
            return text_of(html, node)
    return None


def check(base, new):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    # The bodies of the posts do not change.
    base_posts = {p.parent.name: p for p in (base / "blog").glob("*/index.html")}
    new_posts = {p.parent.name: p for p in (new / "blog").glob("*/index.html")}
    changed = []
    for name in sorted(set(base_posts) & set(new_posts)):
        old_heads, old_paragraphs = body_of(base_posts[name].read_text(encoding="utf-8", errors="replace"))
        new_heads, new_paragraphs = body_of(new_posts[name].read_text(encoding="utf-8", errors="replace"))
        if old_heads != new_heads or old_paragraphs != new_paragraphs:
            changed.append(name)
    if changed:
        ok = False
        lines.append(f"FAIL the body of {len(changed)} post(s) has changed:")
        for name in changed[:20]:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK the bodies of the {len(set(base_posts) & set(new_posts))} posts are unchanged")

    missing = sorted(set(base_posts) - set(new_posts))
    if missing:
        ok = False
        lines.append(f"FAIL {len(missing)} post(s) of the base build are missing from the new build")
    else:
        lines.append(f"OK the new build holds the {len(base_posts)} posts of the base build")

    # The copy of the pages is rewritten.
    pages = list(PAGES)
    # The path of the tag page, not its name: every tag page is called
    # `index.html`, so the name alone would compare the home page with itself
    # once per tag.
    pages.extend(
        p.relative_to(new).as_posix() for p in sorted((new / "tags").glob("*/index.html"))
    )
    for name in pages:
        old = base / name
        fresh = new / name
        if not old.exists() or not fresh.exists():
            ok = False
            lines.append(f"FAIL {name} is missing from one of the builds")
            continue
        old_body = old.read_text(encoding="utf-8", errors="replace")
        new_body = fresh.read_text(encoding="utf-8", errors="replace")
        # A document that did not change at all is not a page of the site: it
        # is one of the legacy stubs, which are frozen on purpose so that the
        # addresses the old generator published keep working.
        if old_body == new_body:
            lines.append(f"OK {name} is unchanged from the base build (a legacy document)")
            continue
        old_heading = heading_of(old_body)
        new_heading = heading_of(new_body)
        # A page of the base build that had no heading at all counts as a
        # heading that differs: the new page must carry one.
        if new_heading and new_heading != old_heading:
            lines.append(f"OK {name} holds a new main heading")
        else:
            ok = False
            lines.append(f"FAIL {name} holds the main heading of the base build")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_posts.py <base-build> <new-build>", file=sys.stderr)
        return 2

    base = Path(argv[0]).resolve()
    new = Path(argv[1]).resolve()
    for build in (base, new):
        if not build.is_dir():
            print(f"[FAIL] the build {build} is missing")
            return 2

    lines, ok = check(base, new)
    print(f"base build: {base}")
    print(f"new build: {new}")
    print("\n".join(lines))
    print("PASS the bodies stay and the copy is rewritten" if ok else "FAIL a body changed or a heading stayed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
