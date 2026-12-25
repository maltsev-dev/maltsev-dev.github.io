import test from 'node:test';
import assert from 'node:assert/strict';
import { loadLegacy, mulberry32 } from './legacy.js';
import {
  CONTEXT,
  QUESTIONS,
  SYMPTOMS,
  FAILURE_MODES,
  DO_NOT,
  build,
  markdown,
  choose,
  readAnswers,
} from '../../src/lib/agentic/triage.js';

const legacy = loadLegacy(
  'incident-triage.html',
  'globalThis.__legacy={T,B,M,SV,DP,SC,G,NOT,get A(){return A},set A(v){A=v},build,md,sel};'
);

/** The shape of a result: everything but the words, which are translated. */
function shape(result) {
  return {
    leads: result.leads.map((l) => l.alert),
    blocks: result.blocks.map((b) => [b.id, b.confirmed.length, b.todo.length, b.commands.length]),
    hits: result.hits,
  };
}

function legacyShape() {
  const m = legacy.build();
  const selected = legacy.sel();
  // The original runs in its own realm, so its arrays are plain data here.
  return JSON.parse(
    JSON.stringify({
      leads: m.L.map((l) => l[0] === 'alert'),
      blocks: m.blocks.map((b) => [String(b.i), b.ok.length, b.td.length, b.b[4].length]),
      hits: legacy.M.map((r) => r[3].some((i) => selected.includes(i))),
    })
  );
}

/** The number of lines of every section of a Markdown export, in order. */
function markdownShape(text) {
  return text.split('\n## ').map((section) => section.split('\n').filter(Boolean).length);
}

function randomAnswers(rnd) {
  let answers = {};
  for (const q of CONTEXT) {
    if (rnd() > 0.6) continue;
    if (!q.multi) {
      answers = choose(answers, QUESTIONS, q.id, String(Math.floor(rnd() * q.options.length)), true);
      continue;
    }
    for (let i = 0; i < q.options.length; i += 1) {
      if (rnd() < 0.4) answers = choose(answers, QUESTIONS, q.id, String(i), true);
    }
  }
  for (const s of SYMPTOMS) {
    if (rnd() < 0.25) answers = choose(answers, QUESTIONS, 'sy', s.id, true);
  }
  for (const s of SYMPTOMS) {
    if (!answers.sy || !answers.sy.includes(s.id)) continue;
    s.findings.forEach((f, j) => {
      if (rnd() < 0.5) answers = choose(answers, QUESTIONS, 'ck', `${s.id}.${j}`, true);
    });
  }
  return answers;
}

test('the context questions match the original, in order', () => {
  assert.deepEqual(
    CONTEXT.map((q) => [q.id, q.multi, q.options.length]),
    JSON.parse(JSON.stringify(legacy.T.map((t) => [t[0], Boolean(t[2]), t[3].length])))
  );
  assert.deepEqual(
    CONTEXT.map((q) => q.none ?? -1),
    JSON.parse(
      JSON.stringify(
        legacy.T.map((t) => (t[2] ? t[3].findIndex((o) => o.startsWith('Ничего')) : -1))
      )
    )
  );
});

test('every symptom matches the original in shape and has text in English', () => {
  assert.equal(SYMPTOMS.length, legacy.B.length);
  SYMPTOMS.forEach((s, i) => {
    const original = legacy.B[i];
    assert.equal(s.id, String(i));
    assert.ok(s.symptom && s.stage && s.where, `text of symptom ${s.id}`);
    assert.equal(s.findings.length, original[3].length, `findings of symptom ${s.id}`);
    assert.equal(s.commands.length, original[4].length, `commands of symptom ${s.id}`);
    for (const f of s.findings) assert.ok(f.finding && f.action, `finding of symptom ${s.id}`);
    for (const c of s.commands) assert.equal(/[А-Яа-яЁё]/.test(c), false, `command: ${c}`);
    for (const text of [s.symptom, s.stage, s.where, ...s.findings.flatMap((f) => [f.finding, f.action])]) {
      assert.equal(/[А-Яа-яЁё]/.test(text), false, `untranslated: ${text}`);
    }
  });
});

test('the failure modes match the original', () => {
  const MODES = { закрыто: 'closed', пропуск: 'bypass' };
  assert.equal(FAILURE_MODES.length, legacy.M.length);
  FAILURE_MODES.forEach((m, i) => {
    assert.equal(m.mode, MODES[legacy.M[i][1]]);
    assert.deepEqual(m.symptoms, JSON.parse(JSON.stringify(legacy.M[i][3].map(String))));
    assert.ok(m.name && m.effect, `text of failure mode ${i}`);
  });
});

test('the list of what not to do is complete', () => {
  assert.equal(DO_NOT.length, legacy.NOT.length);
  for (const text of DO_NOT) assert.equal(/[А-Яа-яЁё]/.test(text), false, `untranslated: ${text}`);
});

test('no answers leave the plan empty', () => {
  const m = build({});
  assert.deepEqual(m.leads, []);
  assert.deepEqual(m.blocks, []);
  assert.deepEqual(m.hits, FAILURE_MODES.map(() => false));
  const report = markdown({});
  assert.ok(report.startsWith('# Incident report'));
  assert.ok(report.includes('## What not to do'));
});

test('a critical incident with a runaway agent leads with two alerts', () => {
  const m = build({ sv: ['0'], lp: ['0'] });
  assert.deepEqual(
    m.leads.map((l) => l.alert),
    [true, true]
  );
  assert.ok(m.leads[0].text.startsWith('Critical incident'));
  assert.ok(m.leads[1].text.startsWith('Kill switch'));
});

test('a recent change is named for every change but "None of these"', () => {
  const m = build({ dp: ['0', '2'] });
  assert.equal(m.leads.length, 2);
  assert.ok(m.leads[0].text.includes('Roll back the worker'));
  assert.ok(m.leads[1].text.includes('Restore the previous model alias'));
  assert.equal(build({ dp: ['4'] }).leads.length, 0);
});

test('a selected symptom opens its block and splits the findings', () => {
  const m = build({ sy: ['0'], ck: ['0.1'] });
  assert.equal(m.blocks.length, 1);
  const block = m.blocks[0];
  assert.equal(block.id, '0');
  assert.equal(block.confirmed.length, 1);
  assert.equal(block.todo.length, 2);
  assert.equal(block.confirmed[0].action.startsWith('Check the tenant quotas'), true);
  assert.ok(block.commands.length > 0);
});

test('the failure modes of the selected symptoms are hit', () => {
  const m = build({ sy: ['0', '2'] });
  const names = FAILURE_MODES.filter((f, i) => m.hits[i]).map((f) => f.name);
  assert.deepEqual(names, ['WAF, Nginx, Auth, OPA', 'Presidio']);
});

test('the report lists the confirmed findings as done and the rest as open', () => {
  const report = markdown({ sy: ['1'], ck: ['1.0'] });
  assert.ok(report.includes('- [x] '));
  assert.ok(report.includes('- [ ] '));
  assert.ok(report.includes('Where to look: '));
  assert.ok(report.includes('## What not to do'));
});

test('readAnswers keeps the answers a question can hold and drops the rest', () => {
  assert.deepEqual(readAnswers('#sv=0&sy=0,3&ck=0.1,99.9,0.x&zz=1&sc=9&lp='), {
    sv: ['0'],
    sy: ['0', '3'],
    ck: ['0.1'],
  });
  assert.deepEqual(readAnswers(''), {});
});

test('the ported engine decides exactly what the original decided', () => {
  const rnd = mulberry32(20261224);
  const cases = [{}, ...Array.from({ length: 4000 }, () => randomAnswers(rnd))];

  for (const answers of cases) {
    legacy.A = { sv: [], sc: [], dp: [], lp: [], sy: [], ck: [], ...answers };
    assert.deepEqual(shape(build(answers)), legacyShape(), JSON.stringify(answers));
    assert.deepEqual(
      markdownShape(markdown(answers)),
      markdownShape(legacy.md()),
      JSON.stringify(answers)
    );
  }
});
