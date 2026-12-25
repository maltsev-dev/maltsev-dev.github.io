import test from 'node:test';
import assert from 'node:assert/strict';
import { loadLegacy, mulberry32 } from './legacy.js';
import {
  QUESTIONS,
  STATES,
  build,
  markdown,
  choose,
  readAnswers,
} from '../../src/lib/agentic/builder.js';

const legacy = loadLegacy(
  'agent-architecture.html',
  'globalThis.__legacy={Q,get A(){return A},set A(v){A=v},build,markdown,S};'
);

const LEGACY_TITLES = [
  'Durable-контур: Temporal и LangGraph',
  'Облегчённый контур без Temporal',
  'Ответьте про задержку и действия агента',
];
const TITLE_KEYS = ['durable', 'light', 'open'];

/** The shape of a result: everything but the words, which are translated. */
function shape(result) {
  return {
    title: result.titleKey,
    pipe: result.pipe.map((p) => p[1]),
    comps: result.comps.map((c) => c[1]),
    decisions: result.decisions.length,
    risks: result.risks.length,
    open: result.open,
  };
}

function legacyShape() {
  const m = legacy.build();
  const idOf = new Map(legacy.Q.map((q) => [q[2], q[0]]));
  // The original runs in its own realm, so its arrays are plain data here.
  return JSON.parse(
    JSON.stringify({
      title: TITLE_KEYS[LEGACY_TITLES.indexOf(m.title)],
      pipe: m.pipe.map((p) => p[1]),
      comps: m.comps.map((c) => c[1]),
      decisions: m.D.length,
      risks: m.R.length,
      open: m.open.map((text) => idOf.get(text)),
    })
  );
}

/** The number of lines of every section of a Markdown export, in order. */
function markdownShape(text) {
  return text.split('\n## ').map((section) => section.split('\n').filter(Boolean).length);
}

function randomAnswers(rnd) {
  let answers = {};
  for (const q of QUESTIONS) {
    if (rnd() < 0.45) continue;
    if (!q.multi) {
      answers = choose(answers, QUESTIONS, q.id, Math.floor(rnd() * q.options.length), true);
      continue;
    }
    for (let i = 0; i < q.options.length; i += 1) {
      if (rnd() < 0.5) answers = choose(answers, QUESTIONS, q.id, i, true);
    }
  }
  return answers;
}

test('every question has an id, a hint and options, and no id is used twice', () => {
  const ids = new Set();
  for (const q of QUESTIONS) {
    assert.ok(q.id, 'id');
    assert.ok(q.question, `question of ${q.id}`);
    assert.ok(q.why, `why of ${q.id}`);
    assert.ok(q.hint, `hint of ${q.id}`);
    assert.ok(q.options.length > 0, `options of ${q.id}`);
    assert.equal(ids.has(q.id), false, `duplicate id ${q.id}`);
    ids.add(q.id);
  }
  assert.equal(QUESTIONS.length, legacy.Q.length);
});

test('the questions and their options match the original, in order', () => {
  assert.deepEqual(
    QUESTIONS.map((q) => [q.id, q.section !== '', q.multi, q.options.length]),
    JSON.parse(JSON.stringify(legacy.Q.map((q) => [q[0], q[1] !== '', Boolean(q[4]), q[5].length])))
  );
});

test('"None of these" is marked wherever the original had one', () => {
  for (const q of QUESTIONS) {
    const original = legacy.Q.find((row) => row[0] === q.id);
    const expected = original[4] ? original[5].findIndex((o) => o.startsWith('Ничего')) : -1;
    assert.equal(q.none ?? -1, expected, q.id);
  }
});

test('the four states of a component are named', () => {
  assert.equal(STATES.length, legacy.S.length);
  assert.equal(new Set(STATES).size, STATES.length);
});

test('no answers leave the architecture open and every question open', () => {
  const m = build({});
  assert.equal(m.titleKey, 'open');
  assert.equal(m.open.length, QUESTIONS.length);
  assert.deepEqual(
    m.pipe.map((p) => p[1]),
    [1, 1, 3, 3, 3, 3, 1, 3, 1, 3, 3, 1]
  );
  assert.deepEqual(
    m.comps.map((c) => c[1]),
    [1, 1, 3, 1, 3, 3, 3, 3, 3, 3, 3, 1, 3, 3, 1]
  );
  assert.deepEqual(m.decisions, []);
  assert.deepEqual(m.risks, []);
});

test('a slow agent that writes with approval gets the durable loop', () => {
  const m = build({ lat: [2], write: [1], appr: [2], dur: [1], integ: [1] });
  assert.equal(m.titleKey, 'durable');
  assert.equal(m.pipe.find((p) => p[0].startsWith('Temporal'))[1], 1);
  assert.equal(m.pipe.find((p) => p[0].startsWith('Human'))[1], 1);
  assert.equal(m.comps.find((c) => c[0] === 'Temporal')[1], 1);
  assert.equal(m.risks.length, 0);
  assert.ok(m.decisions.some((d) => d.startsWith('HITL')));
  assert.ok(m.decisions.some((d) => d.startsWith('Asynchronous API')));
});

test('a fast read-only agent runs without Temporal', () => {
  const m = build({ lat: [0], write: [0], flow: [0] });
  assert.equal(m.titleKey, 'light');
  assert.equal(m.pipe.find((p) => p[0].startsWith('Temporal'))[1], 0);
  assert.equal(m.comps.find((c) => c[0] === 'Temporal')[1], 0);
  assert.ok(m.pipe.some((p) => p[1] === 0), 'the write tools are not needed');
  assert.ok(m.decisions.some((d) => d.startsWith('Fast path')));
});

test('critical writes without approval are a risk', () => {
  const m = build({ lat: [1], write: [2], appr: [0] });
  assert.equal(m.titleKey, 'durable');
  assert.ok(m.risks.some((r) => r.startsWith('Critical actions without confirmation')));
});

test('a waiting human and a three-second answer contradict each other', () => {
  const m = build({ lat: [0], write: [1], appr: [1] });
  assert.ok(m.risks.some((r) => r.startsWith('Waiting for a human')));
});

test('readAnswers keeps valid answers as numbers and drops the rest', () => {
  assert.deepEqual(readAnswers('#lat=2&early=0,3&zz=1&rag=9&flow=x'), {
    lat: [2],
    early: [0, 3],
  });
  assert.deepEqual(readAnswers(''), {});
});

test('the ported engine decides exactly what the original decided', () => {
  const rnd = mulberry32(20261224);
  const cases = [{}, ...Array.from({ length: 4000 }, () => randomAnswers(rnd))];

  for (const answers of cases) {
    legacy.A = answers;
    assert.deepEqual(shape(build(answers)), legacyShape(), JSON.stringify(answers));
    assert.deepEqual(
      markdownShape(markdown(answers)),
      markdownShape(legacy.markdown()),
      JSON.stringify(answers)
    );
  }
});

test('every decision and every risk of the original has an English text', () => {
  const rnd = mulberry32(7);
  const seen = { decisions: new Set(), risks: new Set(), comps: new Set(), pipe: new Set() };

  for (let i = 0; i < 4000; i += 1) {
    const answers = randomAnswers(rnd);
    const m = build(answers);
    m.decisions.forEach((d) => seen.decisions.add(d));
    m.risks.forEach((r) => seen.risks.add(r));
    m.comps.forEach((c) => seen.comps.add(c[2]));
    m.pipe.forEach((p) => seen.pipe.add(p[0]));
  }

  const texts = [...seen.decisions, ...seen.risks, ...seen.comps, ...seen.pipe];
  assert.ok(texts.length > 80, `only ${texts.length} texts were produced`);
  for (const text of texts) {
    assert.equal(/[А-Яа-яЁё]/.test(text), false, `untranslated: ${text}`);
  }
});
