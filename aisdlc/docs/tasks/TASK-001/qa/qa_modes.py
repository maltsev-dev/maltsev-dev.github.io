#!/usr/bin/env python3
"""Checks the two page modes of the build.

The check asserts that the home page and the posts keep the terminal motif,
and that the profile page, the writing index, the tag pages and the error
page are plain documents.

An ASCII art block is a `pre` element whose text holds more than 200
characters. The error page keeps the inline script that prints the address
the visitor asked for, and the check reads it.

The check reads the build. It writes nothing into it.

Usage:
    python qa_modes.py <build>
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

# The size of the ASCII art block, in characters.
ART = 200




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
    return unescape(re.sub(r"<[^>]*>", " ", inner))


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def art_blocks(html):
    """Return the ASCII art blocks of the page."""
    out = []
    for el in scan(html):
        if el[0] != "pre":
            continue
        if len(text_of(html, el).strip()) > ART:
            out.append(el)
    return out


def terminal(html):
    """Return the number of the windows of the terminal motif."""
    return len(by_class(html, "tty"))


def check_terminal(path, build, lines):
    """Return the lines of the report and the verdict of the check."""
    ok = True
    name = path.relative_to(build).as_posix()
    html = path.read_text(encoding="utf-8", errors="replace")

    if terminal(html) >= 1:
        lines.append(f"OK {name} holds {terminal(html)} windows of the terminal motif")
    else:
        ok = False
        lines.append(f"FAIL {name} holds no window of the terminal motif")

    if by_class(html, "tty-bar"):
        lines.append(f"OK {name} holds the window frames")
    else:
        ok = False
        lines.append(f"FAIL {name} holds no window frame")

    if by_class(html, "ls-row"):
        lines.append(f"OK {name} holds the listing rows")
    else:
        ok = False
        lines.append(f"FAIL {name} holds no listing row")

    if art_blocks(html):
        lines.append(f"OK {name} holds {len(art_blocks(html))} ASCII art block(s)")
    else:
        ok = False
        lines.append(f"FAIL {name} holds no ASCII art block")

    return ok


def check_document(path, build, lines):
    """Return the lines of the report and the verdict of the check."""
    ok = True
    name = path.relative_to(build).as_posix()
    html = path.read_text(encoding="utf-8", errors="replace")

    if terminal(html) == 0:
        lines.append(f"OK {name} holds no window of the terminal motif")
    else:
        ok = False
        lines.append(f"FAIL {name} holds {terminal(html)} windows of the terminal motif")

    if not art_blocks(html):
        lines.append(f"OK {name} holds no ASCII art block")
    else:
        ok = False
        lines.append(f"FAIL {name} holds {len(art_blocks(html))} ASCII art block(s)")

    return ok


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    home = build / "index.html"
    if home.exists():
        ok = check_terminal(home, build, lines) and ok
    else:
        ok = False
        lines.append("FAIL index.html is missing from the build")

    posts = sorted((build / "blog").glob("*/index.html"))
    thin = []
    for post in posts:
        html = post.read_text(encoding="utf-8", errors="replace")
        if terminal(html) < 2:
            thin.append(post.relative_to(build).as_posix())
    if thin:
        ok = False
        lines.append(f"FAIL {len(thin)} post(s) hold fewer than two windows:")
        for name in thin[:10]:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK every one of the {len(posts)} posts holds at least two windows")

    documents = [build / "about" / "index.html", build / "blog" / "index.html"]
    documents.extend(sorted((build / "tags").glob("*/index.html")))
    for path in documents:
        if not path.exists():
            ok = False
            lines.append(f"FAIL {path.relative_to(build).as_posix()} is missing from the build")
            continue
        ok = check_document(path, build, lines) and ok

    # The error page is emitted as `404.html`, the file GitHub Pages serves
    # for every missing address. The build also writes a directory of the
    # same name when the route asks for one, so both are read.
    error = build / "404" / "index.html"
    if not error.exists():
        error = build / "404.html"
    if not error.exists():
        ok = False
        lines.append("FAIL the error page is missing from the build")
    else:
        ok = check_document(error, build, lines) and ok
        html = error.read_text(encoding="utf-8", errors="replace")
        scripts = [
            body for attrs, body in re.findall(
                r"<script([^>]*)>(.*?)</script>", html, re.S
            )
        ]
        prints = [body for body in scripts if "pathname" in body and "data-path" in body]
        if prints:
            lines.append("OK the error page holds the inline script that prints the path")
        else:
            ok = False
            lines.append("FAIL the error page holds no inline script that prints the path")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_modes.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the two page modes hold" if ok else "FAIL the two page modes do not hold")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
