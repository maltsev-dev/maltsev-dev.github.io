#!/usr/bin/env python3
"""Checks the contrast of the palette of the build.

The check asserts that no pair of the new palette reaches a lower contrast
than the same pair of the base build, that every text pair reaches 4.5, and
that the focus ring reaches 3.

The pairs are the text of the site on the ground it sits on. The base build
ships two ramps and the site boots on the green one, so the base of the
comparison is the green ramp.

The check reads the two builds. It writes nothing into either.

Usage:
    python qa_contrast.py <base-build> <new-build>
"""
import re
import sys
from pathlib import Path

# The text token of a pair and the ground it sits on.
PAIRS = (
    ("--encre", "--papier"),
    ("--encre", "--rouille"),
    ("--fort", "--papier"),
    ("--fort", "--rouille"),
    ("--creme", "--papier"),
    ("--faible", "--papier"),
    ("--braise", "--papier"),
    ("--braise", "--rouille"),
    ("--braise-txt", "--papier"),
    ("--erreur", "--papier"),
)

# The focus ring, and the ratio it has to reach.
RING = ("--focus-ring", "--papier")
RING_MINIMUM = 3.0
TEXT_MINIMUM = 4.5

# The ramp the base build boots on.
BASE_RAMP = "acidule"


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
    try:
        return int(colour[0:2], 16), int(colour[2:4], 16), int(colour[4:6], 16)
    except ValueError:
        return None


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
    """Return the contrast ratio of two colours, or None."""
    one, two = luminance(first), luminance(second)
    if one is None or two is None:
        return None
    high, low = max(one, two), min(one, two)
    return (high + 0.05) / (low + 0.05)


def stylesheets(build):
    """Return the stylesheets of the build."""
    return "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted(build.rglob("*.css")))


def check(base, new):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    base_props = palette(stylesheets(base), BASE_RAMP)
    new_props = palette(stylesheets(new), None)
    lines.append(f"the tokens of the base build: {len(base_props)}")
    lines.append(f"the tokens of the new build: {len(new_props)}")

    for text_token, ground in list(PAIRS) + [RING]:
        old_text = resolve(base_props.get(text_token, ""), base_props)
        old_ground = resolve(base_props.get(ground, ""), base_props)
        new_text = resolve(new_props.get(text_token, ""), new_props)
        new_ground = resolve(new_props.get(ground, ""), new_props)

        old_ratio = contrast(old_text, old_ground)
        new_ratio = contrast(new_text, new_ground)
        if old_ratio is None or new_ratio is None:
            ok = False
            lines.append(f"FAIL the pair {text_token} on {ground} has no colour to compare")
            continue

        if new_ratio < old_ratio:
            ok = False
            lines.append(f"FAIL {text_token} on {ground} reaches {new_ratio:.2f}, the base build reaches {old_ratio:.2f}")
        else:
            lines.append(f"OK {text_token} on {ground} reaches {new_ratio:.2f}, the base build reaches {old_ratio:.2f}")

        if text_token == RING[0]:
            if new_ratio < RING_MINIMUM:
                ok = False
                lines.append(f"FAIL the focus ring reaches {new_ratio:.2f}, it has to reach {RING_MINIMUM}")
            else:
                lines.append(f"OK the focus ring reaches {new_ratio:.2f}")
        elif new_ratio < TEXT_MINIMUM:
            ok = False
            lines.append(f"FAIL {text_token} on {ground} reaches {new_ratio:.2f}, it has to reach {TEXT_MINIMUM}")
        else:
            lines.append(f"OK {text_token} on {ground} reaches {new_ratio:.2f}")

    return lines, ok


def main(argv):
    """Run the check over the two builds named on the command line."""
    if len(argv) < 2:
        print("usage: python qa_contrast.py <base-build> <new-build>", file=sys.stderr)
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
    print("PASS the contrast of the palette holds" if ok else "FAIL the contrast of the palette is lower")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
