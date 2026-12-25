// Loads the original standalone tools and exposes their rule engines.
//
// The two HTML files in `fixtures/` are the Russian originals the site pages
// were ported from. Their scripts run against a stub DOM, so a test can set
// the answers and read what the original engine would have produced. The
// parity tests compare that against the ported engine.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

/**
 * Evaluate the inline script of a fixture and return what `exportLine` put on
 * the sandbox as `__legacy`.
 *
 * @param {string} name File name inside `fixtures/`.
 * @param {string} exportLine Source appended to the script, run in the sandbox.
 * @returns {any} The value of `__legacy` in the sandbox.
 */
export function loadLegacy(name, exportLine) {
  const file = fileURLToPath(new URL(`./fixtures/${name}`, import.meta.url));
  const html = readFileSync(file, 'utf8');
  const match = html.match(/<script>([\s\S]*?)<\/script>/);
  if (!match) throw new Error(`No inline script in ${name}`);

  // Every element the scripts touch is a sink: they write markup into it and
  // hang handlers on it, and no test reads any of it back.
  const stub = () => ({
    innerHTML: '',
    textContent: '',
    onclick: null,
    onchange: null,
    querySelectorAll: () => [],
    prepend() {},
    reset() {},
    scrollIntoView() {},
  });

  const sandbox = {
    document: {
      getElementById: stub,
      getElementsByName: () => [],
      createElement: stub,
    },
    location: { hash: '', pathname: '/' },
    history: { replaceState() {} },
    navigator: {},
    URLSearchParams,
  };

  vm.createContext(sandbox);
  vm.runInContext(`${match[1]}\n;${exportLine}`, sandbox);
  return sandbox.__legacy;
}

/**
 * A small seeded generator, so a failing parity case can be replayed.
 *
 * @param {number} seed
 * @returns {() => number} Values in `[0, 1)`.
 */
export function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
