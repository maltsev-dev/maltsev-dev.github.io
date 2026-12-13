#!/usr/bin/env python3
"""Checks the language of the build.

The check asserts that no emitted HTML file holds a character of the Cyrillic
range and that the `lang` attribute of every page is `en`.

The check reads the build. It writes nothing into it.

Usage:
    python qa_language.py <build>
"""
import re
import sys
from pathlib import Path

# The Cyrillic range of Unicode.
CYRILLIC = re.compile(r"[Ѐ-ӿ]")

# The attribute of the `html` element that names the language of the page.
LANG = re.compile(r"<html\b[^>]*\blang=\"([^\"]*)\"")


def check(build):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True
    pages = sorted(build.rglob("*.html"))

    bad = []
    wrong_lang = []
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="replace")
        if CYRILLIC.search(text):
            bad.append(page.relative_to(build).as_posix())
        match = LANG.search(text)
        if "<html" in text and (not match or match.group(1) != "en"):
            wrong_lang.append(page.relative_to(build).as_posix())

    if bad:
        ok = False
        lines.append(f"FAIL {len(bad)} file(s) hold a character of the Cyrillic range:")
        for name in bad[:20]:
            lines.append(f"  {name}")
        if len(bad) > 20:
            lines.append(f"  ... and {len(bad) - 20} more")
    else:
        lines.append(f"OK none of the {len(pages)} files holds a character of the Cyrillic range")

    if wrong_lang:
        ok = False
        lines.append(f"FAIL {len(wrong_lang)} file(s) do not name the language 'en':")
        for name in wrong_lang[:20]:
            lines.append(f"  {name}")
        if len(wrong_lang) > 20:
            lines.append(f"  ... and {len(wrong_lang) - 20} more")
    else:
        lines.append(f"OK the lang attribute is 'en' on all {len(pages)} pages")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_language.py <build>", file=sys.stderr)
        return 2

    build = Path(argv[0]).resolve()
    if not build.is_dir():
        print(f"[FAIL] the build {build} is missing")
        return 2

    lines, ok = check(build)
    print(f"build: {build}")
    print("\n".join(lines))
    print("PASS the site is in English" if ok else "FAIL the site is not in English")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
