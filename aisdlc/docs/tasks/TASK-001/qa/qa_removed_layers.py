#!/usr/bin/env python3
"""Checks that the six removed layers are gone.

The check asserts that no emitted HTML file holds an element of one of the
six layers, no emitted stylesheet holds a selector or a custom property of
one of them, and no emitted script holds the code that draws them.

The names come from the base build: the class selectors, the custom
properties and the identifiers of the layers are read from it, so the check
follows the layers and not a list written here.

The check reads the two builds. It writes nothing into either.

Usage:
    python qa_removed_layers.py <base-build> <new-build>
"""
import re
import sys
from pathlib import Path

# The terms the six layers carry: the boot overlay, the scroll progress rail,
# the background grid, the background glow, the CRT layer and the scanline
# drift.
TERMS = ("boot", "progress-rail", "bg-grid", "bg-glow", "tube-flicker", "crt", "scanline")

# The terms the emitted markup must not carry, in the markup of the
# attributes and not in the text of the pages.
LITERALS = (
    "scanline", "crt", "boot", "scroll-progress", "progress-rail",
    "bg-grid", "background-grid", "bg-glow", "background-glow",
)

# The attributes of an element that name it.
NAMED = ("class", "id", "name", "data-stage", "data-reveal")

ATTR = re.compile(r"([\w:.-]+)\s*=\s*\"([^\"]*)\"")
CLASS = re.compile(r"\.([A-Za-z_][\w-]*)")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")
PROPERTY = re.compile(r"(--[\w-]+)\s*:")


def matches(term, name):
    """Return True when the name carries the term."""
    return term in name.lower()


def attributes(html):
    """Return the names of the attributes of the page, with their values."""
    out = []
    for match in ATTR.finditer(html):
        out.append((match.group(1), match.group(2)))
    return out


def stylesheets(build):
    """Return the stylesheets of the build."""
    return [path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.css"))]


def scripts(build):
    """Return the scripts of the build."""
    return [path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.js"))]


def base_layers(base):
    """Return the class names, the properties and the identifiers of the layers."""
    classes = set()
    properties = set()
    identifiers = set()

    for css in stylesheets(base):
        for name in CLASS.findall(css):
            if any(matches(term, name) for term in TERMS):
                classes.add(name)
        for name in PROPERTY.findall(css):
            if any(matches(term, name) for term in TERMS):
                properties.add(name)

    for js in scripts(base):
        for name in IDENT.findall(js):
            if any(matches(term, name) for term in TERMS):
                identifiers.add(name)

    return classes, properties, identifiers


def check(base, new):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    classes, properties, identifiers = base_layers(base)
    lines.append(f"the class selectors of the layers in the base build: {', '.join(sorted(classes)) or 'none'}")
    lines.append(f"the custom properties of the layers in the base build: {', '.join(sorted(properties)) or 'none'}")
    lines.append(f"the identifiers of the layers in the base build: {', '.join(sorted(identifiers)) or 'none'}")

    # No page holds an element of one of the layers.
    holders = []
    literals = []
    for page in sorted(new.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        name = page.relative_to(new).as_posix()
        for attribute, value in attributes(html):
            if attribute not in NAMED:
                continue
            for token in re.split(r"[\s]+", value):
                if token in classes:
                    holders.append(f"{name} ({attribute}={token})")
            for literal in LITERALS:
                if literal in value.lower():
                    literals.append(f"{name} ({attribute}={value})")
    if holders:
        ok = False
        lines.append(f"FAIL {len(holders)} element(s) of the markup hold a class of a layer:")
        for name in holders[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no element of the markup holds a class of a layer")

    if literals:
        ok = False
        lines.append(f"FAIL {len(literals)} attribute(s) of the markup hold a term of a layer:")
        for name in literals[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no attribute of the markup holds a term of a layer")

    # No stylesheet holds a selector or a custom property of a layer.
    new_css = "\n".join(stylesheets(new))
    found = [name for name in sorted(classes) if re.search(r"\." + re.escape(name) + r"\b", new_css)]
    if found:
        ok = False
        lines.append(f"FAIL the stylesheets hold {len(found)} class selector(s) of a layer:")
        for name in found:
            lines.append(f"  .{name}")
    else:
        lines.append("OK the stylesheets hold no class selector of a layer")

    found = [name for name in sorted(properties) if re.search(re.escape(name) + r"\s*:", new_css)]
    if found:
        ok = False
        lines.append(f"FAIL the stylesheets hold {len(found)} custom property(s) of a layer:")
        for name in found:
            lines.append(f"  {name}")
    else:
        lines.append("OK the stylesheets hold no custom property of a layer")

    # No script holds the code that draws a layer.
    new_js = "\n".join(scripts(new))
    found = []
    for name in sorted(identifiers):
        if re.search(r"\b" + re.escape(name) + r"\b", new_js):
            found.append(name)
    if found:
        ok = False
        lines.append(f"FAIL the scripts hold {len(found)} identifier(s) of a layer:")
        for name in found[:20]:
            lines.append(f"  {name}")
    else:
        lines.append("OK the scripts hold no identifier of a layer")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_removed_layers.py <base-build> <new-build>", file=sys.stderr)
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
    print("PASS the six layers are gone" if ok else "FAIL a layer of the base build is still there")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
