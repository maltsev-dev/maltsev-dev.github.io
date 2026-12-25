/**
 * The result panels of the two agentic tools, as HTML.
 *
 * A panel is a string rather than a DOM tree, so the page can render the
 * first result at build time and the browser can render the same markup on
 * every change. Every text goes through `escapeHtml`: the commands carry
 * placeholders such as `<workflow_id>`, and a placeholder must be read, not
 * run.
 */
import { QUESTIONS, STATES } from './builder.js';
import { CROSS_SEARCH, DO_NOT, FAILURE_MODES } from './triage.js';

/**
 * Make a text safe to place inside an element.
 *
 * @param {string} text
 * @returns {string}
 */
export function escapeHtml(text) {
  return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

/**
 * A command the reader copies by clicking it.
 *
 * @param {string} command
 * @returns {string}
 */
const command = (command) =>
  `<button type="button" class="ag-cmd" data-cmd title="Click to copy"><code>${escapeHtml(command)}</code></button>`;

/**
 * A list, or the line that says the list is empty.
 *
 * @param {string[]} items
 * @param {string} cls
 * @returns {string}
 */
const list = (items, cls) =>
  items.length
    ? `<ul class="${cls}">${items.map((x) => `<li>${escapeHtml(x)}</li>`).join('')}</ul>`
    : '<p class="ag-none">Nothing yet.</p>';

/**
 * The result of the architecture builder.
 *
 * @param {ReturnType<import('./builder.js').build>} m
 * @returns {string}
 */
export function renderArchitecture(m) {
  // "Needed" is the default, so only the other three states are spelled out.
  const state = (code) =>
    code === 1 ? '' : `<span class="ag-state">${escapeHtml(STATES[code])}</span>`;

  const open = m.open.map((id) => QUESTIONS.find((q) => q.id === id).question);

  return (
    `<h2 id="ag-result-title">${escapeHtml(m.title)}</h2>` +
    '<h3>Request path</h3>' +
    `<ol class="ag-pipe">${m.pipe
      .map(([name, code]) => `<li class="s${code}">${escapeHtml(name)}${state(code)}</li>`)
      .join('')}</ol>` +
    '<h3>Risks and contradictions</h3>' +
    list(m.risks, 'ag-risks') +
    '<h3>Architectural decisions</h3>' +
    list(m.decisions, 'ag-decisions') +
    '<h3>Components</h3>' +
    m.comps
      .map(
        ([name, code, note]) =>
          `<div class="ag-comp s${code}"><span class="ag-comp-name">${escapeHtml(name)}</span> <b>${escapeHtml(STATES[code])}</b><small>${escapeHtml(note)}</small></div>`
      )
      .join('') +
    (open.length
      ? `<h3>Open questions</h3><ul class="ag-open">${open
          .map((q) => `<li>${escapeHtml(q)}</li>`)
          .join('')}</ul>`
      : '')
  );
}

/**
 * The result of the incident triage.
 *
 * @param {ReturnType<import('./triage.js').build>} m
 * @returns {string}
 */
export function renderTriage(m) {
  let html = '';

  for (const lead of m.leads) {
    html += lead.alert
      ? `<div class="ag-alert">${escapeHtml(lead.text)}</div>`
      : `<p>${escapeHtml(lead.text)}</p>`;
  }

  html += '<h3>Cross-cutting search</h3>' + CROSS_SEARCH.map(command).join('');

  if (!m.blocks.length) {
    html += '<p class="ag-none">Mark the symptoms on the left, and the plan will appear here.</p>';
  }

  for (const block of m.blocks) {
    html +=
      `<section class="ag-block"><h2>${escapeHtml(block.stage)}: ${escapeHtml(block.symptom)}</h2>` +
      `<p class="ag-why">Where to look: ${escapeHtml(block.where)}</p>`;

    if (block.confirmed.length) {
      html +=
        '<h3>Confirmed, do it</h3><ul class="ag-ok">' +
        block.confirmed
          .map((c) => `<li>${escapeHtml(c.finding)}. <b>${escapeHtml(c.action)}.</b></li>`)
          .join('') +
        '</ul>';
    }
    if (block.todo.length) {
      html +=
        '<h3>Check</h3><ul class="ag-todo">' +
        block.todo
          .map((c) => `<li>${escapeHtml(c.finding)}. If yes: ${escapeHtml(c.action)}.</li>`)
          .join('') +
        '</ul>';
    }

    html += '<h3>Commands</h3>' + block.commands.map(command).join('') + '</section>';
  }

  html +=
    '<h2>Failure modes</h2>' +
    FAILURE_MODES.map(
      (f, i) =>
        `<div class="ag-mode${m.hits[i] ? ' ag-hit' : ''}"><b>${escapeHtml(f.name)}</b>` +
        `<span class="ag-kind">${f.mode === 'closed' ? 'fails closed' : 'bypasses'}${m.hits[i] ? ' · in your symptoms' : ''}</span>` +
        `<span>${escapeHtml(f.effect)}</span></div>`
    ).join('') +
    '<p class="ag-why">Components from your symptoms are highlighted. Do not disable fail-closed for availability.</p>' +
    '<h2>What not to do</h2>' +
    list(DO_NOT, 'ag-risks');

  return html;
}
