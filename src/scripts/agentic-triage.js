// How to fix: the page of the incident triage.
import { QUESTIONS, build, markdown, readAnswers } from '../lib/agentic/triage.js';
import { renderTriage } from '../lib/agentic/render.js';
import { startTool, copyCommands } from './agentic-tool.js';

const out = document.getElementById('ag-out');
const confirm = document.getElementById('ag-confirm');
const cards = Array.from(document.querySelectorAll('[data-symptom]'));

/**
 * Show the findings of the marked symptoms, and only those.
 *
 * The cards stay in the DOM and keep their state: a symptom that is marked
 * again comes back with what was already confirmed under it.
 *
 * @param {Record<string, string[]>} answers
 */
function showFindings(answers) {
  const marked = answers.sy ?? [];
  if (confirm) confirm.hidden = marked.length === 0;
  for (const card of cards) {
    card.hidden = !marked.includes(card.dataset.symptom);
  }
}

startTool({
  questions: QUESTIONS,
  readAnswers,
  build,
  markdown,
  render: renderTriage,
  value: String,
  filename: 'incident.md',
  progress: (model) =>
    model.blocks.length === 1 ? '1 symptom marked.' : `${model.blocks.length} symptoms marked.`,
  onAnswers: showFindings,
});

if (out) copyCommands(out);
