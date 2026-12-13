#!/usr/bin/env python3
"""Checks the theme mechanism and the palette of the build.

The check asserts that the theme mechanism is gone: no page carries the
attribute `data-theme`, no page reads a stored theme before the paint, no
stylesheet carries a selector of the attribute, and no script touches a
stored theme key.

It also asserts that the site ships one palette: the new build holds one
block of `:root`, it holds no rule of `prefers-color-scheme`, the ramps of
the base build hold no counterpart in it, and the values of the green ramp of
the base build are its base values.

The check reads the two builds. It writes nothing into either.

Usage:
    python qa_theme.py <base-build> <new-build>
"""
import re
import sys
from pathlib import Path

# The keys the base build stores a theme under.
THEME_KEY = re.compile(r"localStorage\.(?:getItem|setItem|removeItem)\(\s*['\"]([^'\"]+)['\"]")

# The colour of a value of a custom property.
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")

# The two ramps of the base build.
GREEN = "acidule"
AMBER = "phosphore"


def rules(css):
    """Return the rules of the stylesheet as (context, selector, body).

    The context holds the at-rules that hold the rule, so a rule inside a
    media query is told apart from a rule at the top level.
    """
    out = []

    def scan(text, context):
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
                scan(body, context + (head,))
            else:
                out.append((context, head, body))
            i = j

    scan(css, ())
    return out


def selectors(selector):
    """Return the selectors of a selector list, without their quotes."""
    return [part.strip().replace("'", "").replace('"', "") for part in selector.split(",")]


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


def stylesheets(build):
    """Return the stylesheets of the build."""
    return [path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.css"))]


def inline_scripts(build):
    """Return the inline scripts of the build, with the page they sit in."""
    out = []
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, re.S):
            if "src=" not in attrs:
                out.append((page.relative_to(build).as_posix(), body))
    return out


def scripts(build):
    """Return the scripts of the build: the files and the inline ones."""
    out = [(path.relative_to(build).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
           for path in sorted(build.rglob("*.js"))]
    out.extend(inline_scripts(build))
    return out


def root_rules(all_rules):
    """Return the rules whose selector list holds a `:root` selector."""
    out = []
    for context, selector, body in all_rules:
        parts = selectors(selector)
        if any(part == ":root" or part.startswith(":root[") for part in parts):
            out.append((context, parts, declarations(body)))
    return out


def ramp(all_rules, ramp_id):
    """Return the block of the ramp, with its values.

    The block of a ramp is the rule that names that ramp alone. The rule
    that names two ramps at once holds the values of the second one, and it
    is not the block of the first.
    """
    exact = {}
    shared = {}
    for context, parts, props in root_rules(all_rules):
        if parts == [f":root[data-theme={ramp_id}]"]:
            exact.update(props)
        elif f":root[data-theme={ramp_id}]" in parts:
            shared.update(props)
    return exact or shared


def check(base, new):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    base_scripts = scripts(base)
    theme_keys = set()
    for _, body in base_scripts:
        theme_keys.update(THEME_KEY.findall(body))
    lines.append(f"the keys the base build stores a theme under: {', '.join(sorted(theme_keys)) or 'none'}")

    # No page carries the attribute.
    holders = []
    for page in sorted(new.rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="replace")
        if "data-theme" in text:
            holders.append(page.relative_to(new).as_posix())
    if holders:
        ok = False
        lines.append(f"FAIL {len(holders)} page(s) carry the attribute data-theme:")
        for name in holders[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no page carries the attribute data-theme")

    # No page reads a stored theme before the paint.
    readers = [name for name, body in inline_scripts(new) if "localStorage" in body]
    if readers:
        ok = False
        lines.append(f"FAIL {len(readers)} inline script(s) read the storage:")
        for name in readers[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no inline script reads the storage")

    # No stylesheet carries a selector of the attribute.
    new_css = "\n".join(stylesheets(new))
    if "[data-theme" in new_css.replace("'", "").replace('"', ""):
        ok = False
        lines.append("FAIL a stylesheet carries a selector of the attribute data-theme")
    else:
        lines.append("OK no stylesheet carries a selector of the attribute data-theme")

    # No script touches a stored theme key.
    touched = []
    for name, body in scripts(new):
        for key in theme_keys:
            if re.search(r"localStorage\.\w+\(\s*['\"]" + re.escape(key) + r"['\"]", body):
                touched.append(f"{name} ({key})")
    if touched:
        ok = False
        lines.append(f"FAIL {len(touched)} script(s) touch a stored theme key:")
        for name in touched[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no script touches a stored theme key")

    # The palette.
    new_rules = rules(new_css)
    base_rules = rules("\n".join(stylesheets(base)))
    green = ramp(base_rules, GREEN)
    amber = ramp(base_rules, AMBER)
    lines.append(f"the green ramp of the base build holds {len(green)} values")
    lines.append(f"the amber ramp of the base build holds {len(amber)} values")

    plain_rules = [
        props for context, parts, props in root_rules(new_rules)
        if parts == [":root"] and not context
    ]
    plain = {}
    for props in plain_rules:
        plain.update(props)
    if len(plain_rules) == 1:
        lines.append("OK the new build holds one block of :root")
    else:
        ok = False
        lines.append(f"FAIL the new build holds {len(plain_rules)} blocks of :root, the contract names one")

    if "prefers-color-scheme" in new_css:
        ok = False
        lines.append("FAIL the new build holds a rule of prefers-color-scheme")
    else:
        lines.append("OK the new build holds no rule of prefers-color-scheme")

    # The values of the green ramp are the base values of the new build.
    values = plain
    changed = [name for name, value in green.items() if values.get(name) != value]
    if changed:
        ok = False
        lines.append(f"FAIL {len(changed)} value(s) of the green ramp are not the base values of the new build:")
        for name in changed[:20]:
            lines.append(f"  {name}: {green[name]} -> {values.get(name, 'missing')}")
    else:
        lines.append(f"OK the {len(green)} values of the green ramp are the base values of the new build")

    # The ramps of the base build hold no counterpart in the new block.
    green_hex = set()
    for value in green.values():
        green_hex.update(HEX.findall(value))
    stale = set()
    for name, value in amber.items():
        for colour in HEX.findall(value):
            if colour not in green_hex:
                stale.add(colour)
    found = sorted(colour for colour in stale if colour in "\n".join(values.values()))
    if found:
        ok = False
        lines.append(f"FAIL the new block holds {len(found)} colour(s) of the ramps of the base build:")
        for colour in found[:20]:
            lines.append(f"  {colour}")
    else:
        lines.append(f"OK the new block holds none of the {len(stale)} colours of the ramps of the base build")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_theme.py <base-build> <new-build>", file=sys.stderr)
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
    print("PASS the site ships one dark palette" if ok else "FAIL the theme mechanism or the palette is wrong")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
