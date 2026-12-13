#!/usr/bin/env python3
"""Checks the profile page of the build.

The check asserts that the profile page holds the three anchors and the
three blocks of the contract, that its contact block holds the four
channels and the résumé as a link list and no dialog, that the letter modal
is gone, and that the header, the contact block and the structured data of
the page hold the same four channels.

It also asserts that the profile page carries the records of the two pages
that left the menu: the 12 projects, the 6 stops and the 24 skills, and
that no record of the base build is lost.

The check reads the build and the base build. It writes nothing into
either.

Usage:
    python qa_profile.py <build> [<base-build>]
"""
import functools
import re
import sys
from html import unescape
from pathlib import Path

# The anchors and the blocks the contract names.
IDS = ("contact", "projects", "experience", "now", "method", "skills")

# The counts the contract names.
CHANNELS = 4
PROJECTS = 12
STOPS = 6
SKILLS = 24
TIERS = 5

# The classes of the letter dialog and the identifier it carries.
LETTER_ID = "letterModal"
LETTER_CLASSES = ("letter-box", "letter-channel", "letter-channels", "letter-head", "letter-backdrop")

# The identifiers of the letter dialog, read from the base build.
LETTER = "letter"

TAG = re.compile(r"<(/?)([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>])*?)(/?)>")
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
IDENT = re.compile(r"[A-Za-z_$][\w$]*")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
JSON_LD = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.S)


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


def page_text(html):
    """Return the text of the page, without the tags."""
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def by_class(html, name):
    """Return the elements whose class list holds the name."""
    return [el for el in scan(html) if name in el[1].get("class", "").split()]


def by_id(html, name):
    """Return the elements whose id is the name."""
    return [el for el in scan(html) if el[1].get("id") == name]


def inside(html, node):
    """Return the elements that lie inside the element."""
    return [el for el in scan(html) if el[2] >= node[2] and el[3] <= node[3]]


def channels(html, node):
    """Return the links of a block that lead to a channel."""
    out = []
    for el in inside(html, node):
        if el[0] != "a":
            continue
        href = el[1].get("href", "")
        if href.startswith("https://") or href.startswith("mailto:"):
            out.append(href)
    return out


def header_of(html):
    """Return the header element of the page."""
    headers = [el for el in scan(html) if el[0] == "header"]
    return headers[0] if headers else None


def base_records(base):
    """Return the titles, the roles and the skills of the base build."""
    titles, roles, skills = [], [], []

    projects = base / "projects" / "index.html"
    if projects.exists():
        html = projects.read_text(encoding="utf-8", errors="replace")
        titles = [text_of(html, el) for el in by_class(html, "prj-open")]

    experience = base / "experience" / "index.html"
    if experience.exists():
        html = experience.read_text(encoding="utf-8", errors="replace")
        roles = [text_of(html, el) for el in by_class(html, "exp-open")]
        skills = [text_of(html, el) for el in by_class(html, "skill-name")]

    return titles, roles, skills


def check(build, base):
    """Return the lines of the report and the verdict of the check."""
    lines = []
    ok = True

    about = build / "about" / "index.html"
    if not about.exists():
        return [f"FAIL about/index.html is missing from the build"], False
    html = about.read_text(encoding="utf-8", errors="replace")
    text = page_text(html)

    # The anchors of the contract.
    missing = [name for name in IDS if not by_id(html, name)]
    if missing:
        ok = False
        lines.append(f"FAIL the profile page holds no id for {', '.join(missing)}")
    else:
        lines.append(f"OK the profile page holds the ids {', '.join(IDS)}")

    # Every anchor of the site that points into the profile page resolves.
    broken = []
    for page in sorted(build.rglob("*.html")):
        body = page.read_text(encoding="utf-8", errors="replace")
        for href in re.findall(r"<a[^>]+href=\"(/about/#[^\"]*)\"", body):
            fragment = href.split("#", 1)[1]
            if not by_id(html, fragment):
                broken.append(f"{page.relative_to(build).as_posix()} -> {href}")
    if broken:
        ok = False
        lines.append(f"FAIL {len(broken)} anchor(s) of the site point to an id the profile page does not hold:")
        for name in broken[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK every anchor of the site that points into the profile page resolves")

    # The contact block.
    contact = by_id(html, "contact")
    if not contact:
        ok = False
        lines.append("FAIL the profile page holds no contact block")
        header_links = []
        block_links = []
    else:
        block_links = channels(html, contact[0])
        if len(block_links) == CHANNELS:
            lines.append(f"OK the contact block holds {len(block_links)} channel links")
        else:
            ok = False
            lines.append(f"FAIL the contact block holds {len(block_links)} channel links, the contract names {CHANNELS}")

        resume = [
            el for el in inside(html, contact[0])
            if el[0] == "a" and ("download" in el[1] or el[1].get("href", "").endswith(".pdf"))
        ]
        if resume:
            lines.append("OK the contact block holds the link to the resume")
        else:
            ok = False
            lines.append("FAIL the contact block holds no link to the resume")

        dialogs = [
            el for el in inside(html, contact[0])
            if el[0] == "dialog" or el[1].get("role") == "dialog"
        ]
        if dialogs:
            ok = False
            lines.append(f"FAIL the contact block holds {len(dialogs)} dialog(s)")
        else:
            lines.append("OK the contact block holds no dialog")

    # The header and the contact block hold the same channels.
    header = header_of(html)
    header_links = channels(html, header) if header else []
    if header_links and block_links:
        if sorted(header_links) == sorted(block_links):
            lines.append(f"OK the header and the contact block hold the same {len(header_links)} channels")
        else:
            ok = False
            lines.append("FAIL the header and the contact block hold different channels")

    # The mail of the structured data.
    mails = set()
    for body in JSON_LD.findall(html):
        mails.update(EMAIL.findall(body))
    # The header holds the address as a link, so the scheme comes off before
    # the two are compared: the structured data names the address, the header
    # names a link to it.
    mails_in_header = [
        href[len("mailto:"):] for href in header_links if href.startswith("mailto:")
    ]
    if mails and mails_in_header:
        if mails == set(mails_in_header):
            lines.append(f"OK the structured data names the mail of the header ({', '.join(sorted(mails))})")
        else:
            ok = False
            lines.append(f"FAIL the structured data names {', '.join(sorted(mails))} and the header names {', '.join(sorted(mails_in_header))}")
    else:
        ok = False
        lines.append("FAIL the structured data or the header holds no mail address")

    # The letter modal is gone.
    holders = []
    for page in sorted(build.rglob("*.html")):
        body = page.read_text(encoding="utf-8", errors="replace")
        if LETTER_ID in body:
            holders.append(page.relative_to(build).as_posix())
    if holders:
        ok = False
        lines.append(f"FAIL {len(holders)} page(s) hold the letter dialog:")
        for name in holders[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no page holds the letter dialog")

    found = set()
    for page in sorted(build.rglob("*.html")):
        body = page.read_text(encoding="utf-8", errors="replace")
        for name in LETTER_CLASSES:
            if name in body:
                found.add(page.relative_to(build).as_posix())
    if found:
        ok = False
        lines.append(f"FAIL {len(found)} page(s) hold a part of the letter dialog:")
        for name in sorted(found)[:10]:
            lines.append(f"  {name}")
    else:
        lines.append("OK no page holds a part of the letter dialog")

    if base is not None:
        terms = set()
        for path in sorted(base.rglob("*.js")):
            for name in IDENT.findall(path.read_text(encoding="utf-8", errors="replace")):
                if LETTER in name.lower():
                    terms.add(name)
        code = []
        for path in sorted(build.rglob("*.js")):
            body = path.read_text(encoding="utf-8", errors="replace")
            for name in sorted(terms):
                if re.search(r"\b" + re.escape(name) + r"\b", body):
                    code.append(f"{path.relative_to(build).as_posix()} ({name})")
        if code:
            ok = False
            lines.append(f"FAIL {len(code)} script(s) hold the code of the letter dialog:")
            for name in code[:10]:
                lines.append(f"  {name}")
        else:
            lines.append("OK no script holds the code of the letter dialog")

    # The records of the profile page.
    for anchor, want, what in (("projects", PROJECTS, "project"), ("experience", STOPS, "stop")):
        blocks = by_id(html, anchor)
        if not blocks:
            ok = False
            lines.append(f"FAIL the profile page holds no block of the {what}s")
            continue
        details = [el for el in inside(html, blocks[0]) if el[0] == "details"]
        if len(details) == want:
            lines.append(f"OK the block of the {what}s holds {len(details)} records, each with a details element")
        else:
            ok = False
            lines.append(f"FAIL the block of the {what}s holds {len(details)} records, the contract names {want}")

    skills = by_id(html, "skills")
    if not skills:
        ok = False
        lines.append("FAIL the profile page holds no block of the toolkit")
    else:
        names = by_class(html, "skill-name")
        tiers = by_class(html, "skill-tier")
        if len(names) == SKILLS:
            lines.append(f"OK the toolkit holds {len(names)} skills")
        else:
            ok = False
            lines.append(f"FAIL the toolkit holds {len(names)} skills, the contract names {SKILLS}")
        if len(tiers) == TIERS:
            lines.append(f"OK the toolkit holds {len(tiers)} tiers")
        else:
            ok = False
            lines.append(f"FAIL the toolkit holds {len(tiers)} tiers, the contract names {TIERS}")
        if "24" in text_of(html, skills[0]):
            lines.append("OK the toolkit prints the number 24")
        else:
            ok = False
            lines.append("FAIL the toolkit prints no number 24")

    # No record of the base build is lost.
    if base is not None:
        titles, roles, skills = base_records(base)
        missing = [name for name in titles + roles + skills if name and name not in text]
        if missing:
            ok = False
            lines.append(f"FAIL {len(missing)} record(s) of the base build are missing from the profile page:")
            for name in missing[:20]:
                lines.append(f"  {name}")
        else:
            lines.append(f"OK every one of the {len(titles) + len(roles) + len(skills)} records of the base build is on the profile page")

    return lines, ok


def main(argv):
    """Run the check over the build named on the command line."""
    if not argv:
        print("usage: python qa_profile.py <build> [<base-build>]", file=sys.stderr)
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
    print("PASS the profile page holds its contract" if ok else "FAIL the profile page does not hold its contract")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
