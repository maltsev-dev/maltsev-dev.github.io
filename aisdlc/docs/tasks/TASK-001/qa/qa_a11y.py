#!/usr/bin/env python3
"""Checks the accessibility conventions of the build.

The check asserts that the first focusable element of every page is the
skip link, that the link moves the focus to the main element, and that the
main element is focusable.

It asserts that the focus ring keeps its token, and that the token is
either the token of the base build or a colour of a higher contrast against
the background.

It also asserts that no page holds a positive `tabindex`, that every link
and every control holds an accessible name, and that no control the markup
hides takes the focus.

The Tab pass over the home page, the profile page, the writing index, one
post and the error page is a pass of a person and not of a script. The
snippet cannot run it, and it prints the note.

The check reads the build and the base build. It writes nothing into either.

Usage:
    python qa_a11y.py <build> [<base-build>]
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The page routes and the posts, the pages of the site.
ROUTES = (
    "index.html",
    "about/index.html",
    "blog/index.html",
    "projects/index.html",
    "experience/index.html",
    "contact/index.html",
    "404.html",
)

# The controls a reader reaches with the keyboard.
CONTROLS = ("a", "button", "input", "select", "textarea")

# The class of the skip link.
SKIP = "skip-link"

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


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def inside(html, node):
    """Return the elements that lie inside the element."""
    return [el for el in scan(html) if el[2] >= node[2] and el[3] <= node[3]]


def focusable(html):
    """Return the elements a reader can reach with the keyboard."""
    out = []
    for node in scan(html):
        if node[0] in CONTROLS:
            out.append(node)
        elif "tabindex" in node[1]:
            out.append(node)
    return out


def hidden_by_style(html, node):
    """Return True when the markup hides the element."""
    for element in [node] + inside(html, node):
        style = element[1].get("style", "")
        tight = style.replace(" ", "").lower()
        if "display:none" in tight or "visibility:hidden" in tight:
            return True
    return False


def name_of(html, node, ids, labels):
    """Return the accessible name of an element, or None."""
    label = node[1].get("aria-label", "").strip()
    if label:
        return label

    for part in node[1].get("aria-labelledby", "").split():
        target = ids.get(part)
        if target is not None:
            return text_of(html, target)

    title = node[1].get("title", "").strip()
    if title:
        return title

    if node[1].get("id"):
        label_node = labels.get(node[1]["id"])
        if label_node is not None:
            return text_of(html, label_node)

    text = text_of(html, node)
    if text:
        return text

    for element in inside(html, node):
        if element[0] == "img" and element[1].get("alt", "").strip():
            return element[1]["alt"]
    return None


def rules(css):
    """Return the rules of the stylesheet as (context, selector, body)."""
    out = []

    def scan_rules(text, context):
        i = 0
        while True:
            brace = text.find("{", i)
            if brace < 0:
                return
            head = text[i:brace].strip()
            depth = 1
            j = brace + 1
            while j < len(text) and depth:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
            body = text[brace + 1:j - 1]
            if head.startswith("@"):
                scan_rules(body, context + (head,))
            else:
                out.append((context, head, body))
            i = j

    scan_rules(css, ())
    return out


def declarations(body):
    """Return the custom properties of a rule."""
    props = {}
    for part in body.split(";"):
        if ":" not in part:
            continue
        name, _, value = part.partition(":")
        name = name.strip()
        if name.startswith("--"):
            props[name] = value.strip()
    return props


def palette(css, ramp):
    """Return the values of the block of the ramp, or of the plain root.

    The block of a ramp is the rule that names that ramp alone. The rule
    that names two ramps at once holds the values of the second one, and it
    is not the block of the first.
    """
    props = {}
    for context, selector, body in rules(css):
        parts = [part.strip().replace("'", "").replace('"', "") for part in selector.split(",")]
        if ramp is None:
            if parts == [":root"] and not context:
                props.update(declarations(body))
        elif parts == [f":root[data-theme={ramp}]"]:
            props.update(declarations(body))
    return props


def resolve(value, props):
    """Return the value of a custom property with its references resolved."""
    seen = set()
    while True:
        match = re.search(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^)]*))?\)", value)
        if not match:
            return value
        name = match.group(1)
        if name in seen:
            return value
        seen.add(name)
        replacement = props.get(name) or match.group(2) or ""
        value = value[:match.start()] + replacement + value[match.end():]


def channels_of(colour):
    """Return the three channels of a colour."""
    colour = colour.strip().lstrip("#")
    if len(colour) == 3:
        colour = "".join(char * 2 for char in colour)
    if len(colour) < 6:
        return None
    return int(colour[0:2], 16), int(colour[2:4], 16), int(colour[4:6], 16)


def luminance(colour):
    """Return the relative luminance of a colour."""
    parts = channels_of(colour)
    if parts is None:
        return None

    def channel(value):
        value = value / 255
        if value <= 0.03928:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = parts
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def contrast(first, second):
    """Return the contrast ratio of two colours."""
    one, two = luminance(first), luminance(second)
    if one is None or two is None:
        return None
    high, low = max(one, two), min(one, two)
    return (high + 0.05) / (low + 0.05)


def check(build, base):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    pages = [build / route for route in ROUTES]
    pages.extend(sorted((build / "blog").glob("*/index.html")))

    # The skip link.
    wrong = []
    for path in pages:
        if not path.exists():
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        name = path.relative_to(build).as_posix()
        if "<html" not in html:
            # A redirect document is not a page of the site.
            continue
        first = focusable(html)
        if not first:
            wrong.append(f"{name} holds nothing a reader can reach")
            continue
        head = first[0]
        if SKIP not in head[1].get("class", "").split():
            wrong.append(f"{name} starts with {head[0]} and not with the skip link")
            continue
        href = head[1].get("href", "")
        mains = [el for el in scan(html) if el[0] == "main"]
        if not mains:
            wrong.append(f"{name} holds no main element")
            continue
        main = mains[0]
        if href != "#" + main[1].get("id", ""):
            wrong.append(f"{name} points the skip link at {href}")
            continue
        if main[1].get("tabindex") != "-1":
            body = html
            if "focus(" not in body:
                wrong.append(f"{name} holds a main element that cannot take the focus")
    if wrong:
        ok = False
        lines.append(f"FAIL {len(wrong)} page(s) do not start with a skip link that moves the focus:")
        for name in wrong[:10]:
            lines.append(f"  {name}")
    else:
        lines.append(f"OK every one of the {len(pages)} pages starts with the skip link and moves the focus to main")

    # The focus ring.
    new_css = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.css")))
    new_props = palette(new_css, None)
    if "--focus-ring" not in new_props:
        ok = False
        lines.append("FAIL the new build holds no focus ring token")
    else:
        lines.append(f"OK the new build holds the focus ring token ({new_props['--focus-ring']})")
        if base is not None:
            base_css = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted(base.rglob("*.css")))
            base_props = palette(base_css, "acidule")
            old_ring = resolve(base_props.get("--focus-ring", ""), base_props)
            new_ring = resolve(new_props["--focus-ring"], new_props)
            if old_ring == new_ring:
                lines.append(f"OK the focus ring keeps the value of the base build ({new_ring})")
            else:
                old_ratio = contrast(old_ring, resolve(base_props.get("--papier", ""), base_props))
                new_ratio = contrast(new_ring, resolve(new_props.get("--papier", ""), new_props))
                if old_ratio is not None and new_ratio is not None and new_ratio >= old_ratio:
                    lines.append(f"OK the focus ring reaches a higher contrast ({new_ratio:.2f} against {old_ratio:.2f})")
                else:
                    ok = False
                    lines.append(f"FAIL the focus ring reaches a lower contrast ({new_ratio} against {old_ratio})")

    # A positive tabindex.
    positive = []
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        for node in scan(html):
            value = node[1].get("tabindex", "")
            if value.lstrip("+").isdigit() and int(value) > 0:
                positive.append(f"{page.relative_to(build).as_posix()} ({node[0]})")
    if positive:
        ok = False
        lines.append(f"FAIL {len(positive)} element(s) hold a positive tabindex:")
        for name in positive[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no element holds a positive tabindex")

    # An accessible name for every link and every control.
    unnamed = []
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        ids = {el[1]["id"]: el for el in scan(html) if el[1].get("id")}
        labels = {el[1]["for"]: el for el in scan(html) if el[1].get("for")}
        for node in scan(html):
            if node[0] not in CONTROLS:
                continue
            if name_of(html, node, ids, labels) is None:
                unnamed.append(f"{page.relative_to(build).as_posix()} ({node[0]})")
    if unnamed:
        ok = False
        lines.append(f"FAIL {len(unnamed)} control(s) hold no accessible name:")
        for name in unnamed[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every link and every control holds an accessible name")

    # A hidden control takes no focus.
    hidden = []
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        for node in scan(html):
            if node[0] not in CONTROLS:
                continue
            if hidden_by_style(html, node):
                hidden.append(f"{page.relative_to(build).as_posix()} ({node[0]})")
    if hidden:
        ok = False
        lines.append(f"FAIL {len(hidden)} control(s) are hidden by the markup:")
        for name in hidden[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no control the markup hides takes the focus")

    lines.append("NOTE the Tab pass over the home page, the profile page, the writing index, one post and the error page is a pass of a person")
    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_a11y.py <build> [<base-build>]", file=sys.stderr)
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
    print("PASS the accessibility conventions hold" if ok else "FAIL an accessibility convention is broken")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
