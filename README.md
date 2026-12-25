# maltsev-dev.github.io

Anatolii Maltsev's site: a static Astro build served from GitHub Pages.

The writing is the bulk of it — sixty-nine posts — and it is meant to be read
without JavaScript. Everything else on the site (theme switching, the filters on
the writing index, the sideways tracks on `/projects/` and `/experience/`) is an
enhancement laid over content that is already on the page.

## Build

```
npm ci
npm run build          # -> dist/
npm run preview        # serves dist/ locally
npm test               # the rule engines of the agentic tools
```

Node 20, Astro 5, static output. No server, no database, no runtime
dependencies in the browser beyond the site's own scripts.

## The agentic tools

`/agentic/` offers two tools, and each one is a page of its own:

- `/agentic/what-to-build/` — thirty questions that draw the architecture of
  an agent: request path, components, decisions, risks.
- `/agentic/how-to-fix/` — twenty-two symptoms of an incident in an agent
  system, each with the plan and the commands for it.

The engines, their data and the markup of the result panels are plain
JavaScript in `src/lib/agentic/`, so Node can run them without a browser. The
questions and the empty result are rendered at build time, and the answers
travel in the URL hash, so a filled tool is a link.

`tests/agentic/` runs the engines against the standalone Russian tools they
were ported from, which sit in `tests/agentic/fixtures/`: for thousands of
random answer sets, the ported engine has to decide exactly what the original
decided. `npm test` runs them, with no dependency beyond Node.

## What gates a deploy

`.github/workflows/` builds on every push to `main`, and the deploy is blocked
by one gate:

```
python _audit_links_astro.py
```

It walks every emitted HTML file in `dist/`, resolves each local `href`/`src`
(and the site's own `og:image` meta tags) against the built output, and fails
the build on anything that does not exist. It also checks the 137 legacy URLs
the previous generator published against `_legacy-urls.json` — those are stubs
that must keep existing, because links from elsewhere still point at them.

To check a build that is not in `dist/`, pass the directory:

```
python _audit_links_astro.py dist-check
```

## Layout

```
src/
  content/posts/      the writing, one Markdown file per post
  content/projects/   the three case studies (frontmatter + legacy HTML)
  data/               milestones, skills, topics, stages, dates
  lib/                llms.txt, schema.org helpers, summarising, tags,
                      agentic/ (the two tools)
  pages/              one file per route
  components/         header, footer, status bar, the architecture figure
  scripts/            os.js (chrome), track.js (the sideways rows),
                      blog-filters.js (the writing index filters), skills.js,
                      agentic-*.js (the tools)
  styles/             global.css, os.css, track.css, skills.css, agentic.css
static/               images, og cards, fonts, robots.txt
tests/agentic/        parity tests of the tools against the originals
```

The content collections live in one directory:

- `src/content/` — the Astro content collections. **This is where posts go.**

The URL set the retired generator published is recorded twice: the 137 legacy
URLs that still ship are listed in `_legacy-urls.json` as 136 stub files, and
the complete list of 392 URLs it once served — including the tag pages that no
longer have stubs — is in `docs/legacy-urls.txt`.

## Adding a post

Drop a Markdown file in `src/content/posts/`. The front matter needs a
`title`, and `date` and `tags` are worth setting:

```
---
title: "What the post is about"
date: "2026-11-11"
tags: ["reliability", "security"]
---
```

Everything else is derived: the summary line on the card, the reading time,
the topic it belongs to, the social card in `static/og/`, and the entry in
`llms.txt`, the sitemap and the RSS feed.

The one thing that is not derived is the **topic**. `src/data/topics.ts`
files every post under one of five subjects by hand, and `unassigned()`
reports the posts no topic claims — so a new post has to be given a home
there as well, or the index and the agent map will disagree.

## The generated files

Three of them are generated and should not be edited by hand:

- `/llms.txt` and `/llm.txt` — the agent map, from `src/lib/llm.ts`.
- `/sitemap.xml` — from `src/pages/sitemap.xml.js`.
- `/rss.xml` — from `@astrojs/rss`.

`static/og/*.png` are the social cards. They are committed to the repository.

## CDN

The site is served from GitHub Pages, and it makes no third-party request at
all. The fonts are self-hosted: `static/fonts/` carries Inter, JetBrains Mono
and Cascadia Mono Art, and `src/styles/fonts.css` declares them with
`font-display: swap`. The site is built to stay legible without them — the
fallbacks are named in `src/styles/global.css` for exactly that reason. Any
new CDN dependency should be added the same way: named fallback, no layout
shift, and nothing the page cannot be read without.
