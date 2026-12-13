#!/usr/bin/env python3
"""Checks the ASCII portrait and the architecture figure.

The check asserts that the new build holds the portrait and the figure of
the base build: the same text, the same accessible label and, for the
figure, the same column count.

The portrait is a canvas in a window, so its text is the title of the window
and its accessible label is the label of the canvas. The figure is a drawing
of 119 columns, so its column count is the length of its longest line.

The check reads the two builds. It writes nothing into either.

Usage:
    python qa_art.py <base-build> <new-build>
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


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def inside(html, node):
    """Return the elements that lie inside the element."""
    return [el for el in scan(html) if el[2] >= node[2] and el[3] <= node[3]]


def portrait(html):
    """Return the text and the accessible label of the portrait."""
    windows = by_class(html, "tty-ascii")
    if not windows:
        return None, None
    window = windows[0]
    canvases = [el for el in inside(html, window) if el[0] == "canvas"]
    label = canvases[0][1].get("aria-label") if canvases else None
    return text_of(html, window), label


def figure(html):
    """Return the text, the accessible label and the column count of the figure."""
    blocks = by_class(html, "stack")
    if not blocks:
        return None, None, 0
    block = blocks[0]
    art = [el for el in inside(html, block) if el[0] == "pre"]
    text = text_of(html, art[0]) if art else ""
    labels = [
        el[1].get("aria-label", "") for el in inside(html, block) if el[0] == "button"
    ]
    columns = max((len(line) for line in text.split("\n")), default=0)
    return text, " | ".join(labels), columns


def check(base, new):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    base_html = (base / "index.html").read_text(encoding="utf-8", errors="replace")
    new_html = (new / "index.html").read_text(encoding="utf-8", errors="replace")

    base_text, base_label = portrait(base_html)
    new_text, new_label = portrait(new_html)
    if new_text is None:
        ok = False
        lines.append("FAIL the new build holds no portrait")
    else:
        if new_text == base_text:
            lines.append("OK the text of the portrait is equal to the text of the base build")
        else:
            ok = False
            lines.append("FAIL the text of the portrait differs from the text of the base build")
        if new_label == base_label:
            lines.append("OK the accessible label of the portrait is equal to the label of the base build")
        else:
            ok = False
            lines.append("FAIL the accessible label of the portrait differs from the label of the base build")

    base_text, base_label, base_columns = figure(base_html)
    new_text, new_label, new_columns = figure(new_html)
    if new_text is None:
        ok = False
        lines.append("FAIL the new build holds no architecture figure")
    else:
        if new_text == base_text:
            lines.append("OK the text of the figure is equal to the text of the base build")
        else:
            ok = False
            lines.append("FAIL the text of the figure differs from the text of the base build")
        if new_label == base_label:
            lines.append("OK the accessible label of the figure is equal to the label of the base build")
        else:
            ok = False
            lines.append("FAIL the accessible label of the figure differs from the label of the base build")
        if new_columns == base_columns:
            lines.append(f"OK the figure holds {new_columns} columns, as the base build")
        else:
            ok = False
            lines.append(f"FAIL the figure holds {new_columns} columns, the base build holds {base_columns}")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_art.py <base-build> <new-build>", file=sys.stderr)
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
    print("PASS the portrait and the figure stay" if ok else "FAIL the portrait or the figure changed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
