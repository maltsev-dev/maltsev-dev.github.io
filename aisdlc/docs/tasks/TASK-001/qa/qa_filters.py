#!/usr/bin/env python3
"""Checks the filter contract of the writing index.

The check asserts that the writing index holds every hook of the filter
contract, that the bar stays hidden without JavaScript, and that the script
of the filter is unchanged, so the counter and the empty state keep their
behaviour.

The hooks are read from the markup of the page: `data-filters` on the bar,
`data-grid` on the list, `data-card` on every row with `data-topic`,
`data-tags` and `data-text`, `data-search` on the field, `data-topic` on
the topic chips, `data-tag` on the tag chips, `data-count` on the counter
and `data-empty` on the empty state.

The check reads the build and the base build. It writes nothing into either.

Usage:
    python qa_filters.py <build> [<base-build>]
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The number of the hooks the contract names.
CARDS = 69
TOPICS = 5

# The attributes of a card.
CARD = ("data-topic", "data-tags", "data-text")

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


def holding(html, name):
    """Return the elements that carry the attribute."""
    return [el for el in scan(html) if name in el[1]]


def scripts_of(html):
    """Return the bodies of the scripts of the page."""
    return [body for _, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, re.S)]


def filter_module(build):
    """Return the module that holds the filter code, with the place it sits in."""
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, re.S):
            if "data-filters" in body:
                return f"{page.relative_to(build).as_posix()} (inline)", body
    for path in sorted(build.rglob("*.js")):
        body = path.read_text(encoding="utf-8", errors="replace")
        if "data-filters" in body:
            return path.relative_to(build).as_posix(), body
    return None, None


def check(build, base):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    index = build / "blog" / "index.html"
    if not index.exists():
        return [f"FAIL blog/index.html is missing from the build"], False
    html = index.read_text(encoding="utf-8", errors="replace")

    for name, want in (("data-filters", 1), ("data-grid", 1), ("data-search", 1), ("data-count", 1), ("data-empty", 1)):
        found = holding(html, name)
        if len(found) == want:
            lines.append(f"OK the writing index holds {want} element with {name}")
        else:
            ok = False
            lines.append(f"FAIL the writing index holds {len(found)} elements with {name}, the contract names {want}")

    cards = holding(html, "data-card")
    if len(cards) == CARDS:
        lines.append(f"OK the writing index holds {len(cards)} cards")
    else:
        ok = False
        lines.append(f"FAIL the writing index holds {len(cards)} cards, the contract names {CARDS}")

    broken = [
        card[1].get("data-topic", "") for card in cards
        if any(name not in card[1] for name in CARD)
    ]
    if broken:
        ok = False
        lines.append(f"FAIL {len(broken)} card(s) hold no {', '.join(CARD)}")
    else:
        lines.append(f"OK every one of the {len(cards)} cards holds {', '.join(CARD)}")

    chips = [el for el in holding(html, "data-topic") if el[0] == "button" and el[1].get("data-topic")]
    reset = [el for el in holding(html, "data-topic") if el[0] == "button" and not el[1].get("data-topic")]
    if len(chips) == TOPICS:
        lines.append(f"OK the writing index holds {len(chips)} topic chips")
    else:
        ok = False
        lines.append(f"FAIL the writing index holds {len(chips)} topic chips, the contract names {TOPICS}")
    lines.append(f"the reset chip of the topics: {len(reset)}")

    tags = [el for el in holding(html, "data-tag") if el[0] == "button"]
    if tags:
        lines.append(f"OK the writing index holds {len(tags)} tag chips")
    else:
        ok = False
        lines.append("FAIL the writing index holds no tag chip")

    # The bar stays hidden until the script runs.
    css = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.css")))
    # A small stylesheet of a page is inlined into the page.
    css += "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    hidden = re.search(r"\.?filters[^{,]*\{[^}]*display:none", css.replace(" ", ""))
    if hidden:
        lines.append("OK the stylesheet hides the bar by default")
    else:
        ok = False
        lines.append("FAIL the stylesheet does not hide the bar by default")

    if any("js-filters" in body for body in scripts_of(html)):
        lines.append("OK the inline script of the page shows the bar")
    else:
        ok = False
        lines.append("FAIL the inline script of the page does not show the bar")

    # The script of the filter does not change.
    if base is not None:
        new_place, new_body = filter_module(build)
        old_place, old_body = filter_module(base)
        if new_body is None or old_body is None:
            ok = False
            lines.append("FAIL the module that holds the filter code was not found")
        elif new_body == old_body:
            lines.append(f"OK the module of the filter is unchanged ({new_place})")
        else:
            ok = False
            lines.append(f"FAIL the module of the filter has changed ({old_place} -> {new_place})")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_filters.py <build> [<base-build>]", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    base = None
    if len(argv) > 1:
        base = Path(argv[1]).resolve()
        if not base.is_dir():
            print(f"[FAIL] the base build {base} is missing")
            return 2

    lines, ok = check(build, base)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the filter contract holds" if ok else "FAIL the filter contract does not hold")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
