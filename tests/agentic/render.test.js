import test from 'node:test';
import assert from 'node:assert/strict';
import { QUESTIONS, build } from '../../src/lib/agentic/builder.js';
import { FAILURE_MODES, build as triage } from '../../src/lib/agentic/triage.js';
import { renderArchitecture, renderTriage, escapeHtml } from '../../src/lib/agentic/render.js';

const count = (html, pattern) => html.match(pattern)?.length ?? 0;

const FULL = {
  lat: [2], flow: [1], write: [2], appr: [2], load: [1], cost: [1], early: [0],
  integ: [1], dur: [1], conc: [0], tools: [1], ext: [0, 2], rag: [1], fmt: [1],
  exact: [0], fresh: [2], repeat: [0], cite: [0], mem: [1], users: [0], acc: [0, 2],
  untr: [0], pii: [0], lang: [1], resid: [1], ret: [0], ch: [1], sla: [2], ops: [1],
  eval: [0],
};

test('the empty architecture shows the open title, the path and no risks', () => {
  const html = renderArchitecture(build({}));
  assert.ok(html.includes('Answer the questions about latency and agent actions'));
  assert.equal(count(html, /<li class="s\d"/g), 12);
  assert.equal(count(html, /<div class="ag-comp s\d"/g), 15);
  assert.equal(count(html, /class="ag-risks"/g), 0);
  assert.equal(count(html, /class="ag-decisions"/g), 0);
  assert.equal(count(html, /class="ag-open"/g), 1);
  assert.ok(html.includes(QUESTIONS[0].question));
});

test('a decided architecture names every state, decision and risk', () => {
  const m = build({ lat: [0], write: [2], appr: [0], repeat: [0], rag: [0], users: [2] });
  const html = renderArchitecture(m);

  for (const text of [...m.decisions, ...m.risks]) assert.ok(html.includes(text), text);
  assert.equal(count(html, /class="ag-decisions"/g), 1);
  assert.equal(count(html, /class="ag-risks"/g), 1);
  assert.ok(html.includes('not needed'));
  assert.ok(html.includes('measure or optional'));
  assert.ok(html.includes('clarify'));
  assert.equal(count(html, /class="ag-open"/g), 1);
});

test('a fully answered architecture has no open questions left', () => {
  const html = renderArchitecture(build(FULL));
  assert.equal(count(html, /class="ag-open"/g), 0);
  assert.ok(!html.includes('Nothing yet.'));
});

test('the architecture escapes the text it is given', () => {
  const html = renderArchitecture({
    title: '<script>alert(1)</script>',
    pipe: [['Client & WAF', 1]],
    comps: [['FastAPI', 1, '<b>entry</b>']],
    decisions: ['a < b'],
    risks: ['x > y'],
    open: [],
  });
  assert.equal(count(html, /<script>/g), 0);
  assert.equal(count(html, /<b>entry<\/b>/g), 0);
  assert.ok(html.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
  assert.ok(html.includes('Client &amp; WAF'));
  assert.ok(html.includes('a &lt; b'));
  assert.ok(html.includes('x &gt; y'));
});

test('the empty triage shows the cross-cutting search, the failure modes and what not to do', () => {
  const html = renderTriage(triage({}));
  assert.ok(html.includes('Mark the symptoms on the left'));
  assert.equal(count(html, /class="ag-mode/g), FAILURE_MODES.length);
  assert.equal(count(html, /class="ag-mode ag-hit"/g), 0);
  assert.equal(count(html, /class="ag-alert"/g), 0);
  assert.equal(count(html, /data-cmd/g), 2);
  assert.ok(html.includes('What not to do'));
});

test('a triage with symptoms shows the alerts, the blocks and the hit failure modes', () => {
  const m = triage({ sv: ['0'], lp: ['0'], sy: ['0', '2'], ck: ['0.1'] });
  const html = renderTriage(m);

  assert.equal(count(html, /class="ag-alert"/g), 2);
  assert.ok(html.includes(m.leads[1].text));
  for (const block of m.blocks) {
    assert.ok(html.includes(`${block.stage}: ${block.symptom}`));
    for (const f of block.confirmed) assert.ok(html.includes(f.action));
    for (const f of block.todo) assert.ok(html.includes(f.action));
    for (const command of block.commands) {
      assert.ok(html.includes(escapeHtml(command.split('\n')[0])), command);
    }
  }
  assert.equal(count(html, /class="ag-mode ag-hit"/g), 2);
});

test('the triage escapes the commands it shows', () => {
  const html = renderTriage({
    leads: [{ alert: true, text: '<b>now</b>' }],
    blocks: [
      {
        id: '0',
        symptom: 'a & b',
        stage: '1.1',
        where: '<where>',
        confirmed: [],
        todo: [{ finding: 'f', action: 'a' }],
        commands: ['redis-cli TTL <token_map_key>'],
      },
    ],
    hits: FAILURE_MODES.map(() => false),
  });
  assert.equal(count(html, /<b>now<\/b>/g), 0);
  assert.ok(html.includes('&lt;b&gt;now&lt;/b&gt;'));
  assert.ok(html.includes('redis-cli TTL &lt;token_map_key&gt;'));
  assert.ok(html.includes('a &amp; b'));
});

test('nothing the two tools render is left in Russian', () => {
  const html =
    renderArchitecture(build(FULL)) +
    renderTriage(triage({ sv: ['0'], sc: ['0'], dp: ['0', '1', '2', '3'], lp: ['0'], sy: ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21'] }));

  assert.equal(/[А-Яа-яЁё]/.test(html), false);
});
