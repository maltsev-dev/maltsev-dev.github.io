#!/usr/bin/env python3
"""Checks the motion of the build.

The check asserts that the stylesheets keep the heading entrance and the
glitch, that the block of the reduced motion turns both of them off and
holds no rule for the layers that are gone, and that the block stays last in
the cascade of the motion layer.

It also asserts that every page holds the `noscript` block that resets the
reveal, so a page that carries `data-reveal` and no script shows its
content.

The check reads the build. It writes nothing into it.

Usage:
    python qa_motion.py <build>
"""
import re
import sys
from pathlib import Path

# The keyframes of the heading entrance and of the glitch.
ENTRANCE = "ch-in"
GLITCH = "pillar-glitch-a"

# The selector of the heading entrance.
ENTRANCE_SELECTOR = re.compile(r"data-anim=['\"]?type")

# The reduced motion.
REDUCED = "prefers-reduced-motion"


def rules(css):
    """Return the rules of the stylesheet as (context, selector, body)."""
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


def tight(text):
    """Return the text without its spaces, so a minified rule reads the same."""
    return text.replace(" ", "").replace("\n", "")


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    sheets = [(path.relative_to(build).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
              for path in sorted(build.rglob("*.css"))]
    # A small stylesheet of a page is inlined into the page, so the blocks
    # of the pages are stylesheets of the build as well.
    for page in sorted(build.rglob("*.html")):
        body = page.read_text(encoding="utf-8", errors="replace")
        for index, block in enumerate(re.findall(r"<style[^>]*>(.*?)</style>", body, re.S)):
            sheets.append((f"{page.relative_to(build).as_posix()} (style {index + 1})", block))
    css = "\n".join(body for _, body in sheets)

    if ENTRANCE in css:
        lines.append(f"OK the stylesheets hold the heading entrance ({ENTRANCE})")
    else:
        ok = False
        lines.append(f"FAIL the stylesheets hold no heading entrance ({ENTRANCE})")

    if GLITCH in css:
        lines.append(f"OK the stylesheets hold the glitch ({GLITCH})")
    else:
        ok = False
        lines.append(f"FAIL the stylesheets hold no glitch ({GLITCH})")

    # The block of the reduced motion.
    reduced = []
    for name, body in sheets:
        for context, selector, rule in rules(body):
            if any(REDUCED in part for part in context):
                reduced.append((name, context, selector, rule))

    if not reduced:
        ok = False
        lines.append("FAIL the stylesheets hold no block of the reduced motion")
    else:
        lines.append(f"OK the stylesheets hold {len(reduced)} rule(s) of the reduced motion")

    entrance_off = [
        (selector, rule) for _, _, selector, rule in reduced
        if ENTRANCE_SELECTOR.search(selector) and "animation:none" in tight(rule)
    ]
    if entrance_off:
        lines.append("OK the block of the reduced motion turns the heading entrance off")
    else:
        ok = False
        lines.append("FAIL the block of the reduced motion does not turn the heading entrance off")

    glitch_off = [
        (selector, rule) for _, _, selector, rule in reduced
        if "pillar" in selector and "animation:none" in tight(rule)
    ]
    if glitch_off:
        lines.append("OK the block of the reduced motion turns the glitch off")
    else:
        ok = False
        lines.append("FAIL the block of the reduced motion does not turn the glitch off")

    for term, what in (("scanline", "the scanline drift"), ("crt", "the CRT layer"), ("boot", "the boot overlay")):
        found = [selector for _, _, selector, _ in reduced if term in selector.lower()]
        if found:
            ok = False
            lines.append(f"FAIL the block of the reduced motion holds a rule for {what}: {', '.join(found[:5])}")
        else:
            lines.append(f"OK the block of the reduced motion holds no rule for {what}")

    # The block stays last in the cascade of the motion layer.
    for name, body in sheets:
        if ENTRANCE not in body:
            continue
        blocks = [m.start() for m in re.finditer(r"@media[^{]*" + REDUCED, body)]
        if not blocks:
            continue
        last = blocks[-1]
        if body.find(ENTRANCE) < last:
            lines.append(f"OK the block of the reduced motion is last in the cascade of {name}")
        else:
            ok = False
            lines.append(f"FAIL the block of the reduced motion is not last in the cascade of {name}")
        break

    # Every page holds the noscript block that resets the reveal.
    missing = []
    for page in sorted(build.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="replace")
        if "<main" not in html:
            # A legacy stub is not a page of the site.
            continue
        blocks = re.findall(r"<noscript[^>]*>(.*?)</noscript>", html, re.S | re.I)
        resets = [block for block in blocks if "data-reveal" in block and "opacity:1" in tight(block)]
        if not resets:
            missing.append(page.relative_to(build).as_posix())
    if missing:
        ok = False
        lines.append(f"FAIL {len(missing)} page(s) hold no noscript block that resets the reveal:")
        for name in missing[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every page holds the noscript block that resets the reveal")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_motion.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the motion of the site holds" if ok else "FAIL the motion of the site is wrong")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
