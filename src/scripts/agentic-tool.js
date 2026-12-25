// The behaviour of an agentic tool page.
//
// A tool is a form and a result panel. The page renders both at build time;
// this makes the panel follow the form. The answers also travel in the URL
// hash, so a filled tool is a link that restores itself.
//
// The engine and the markup of the panel belong to the tool; this file holds
// only what the two tools do the same way.
import { choose, writeHash } from '../lib/agentic/form.js';

/**
 * @typedef {object} ToolConfig
 * @property {import('../lib/agentic/form.js').Question[]} questions
 * @property {(hash: string) => Record<string, any[]>} readAnswers
 * @property {(answers: Record<string, any[]>) => any} build
 * @property {(answers: Record<string, any[]>) => string} markdown
 * @property {(model: any) => string} render
 * @property {(value: string) => any} value The type a checkbox value is kept as.
 * @property {string} filename The name the Markdown is saved under.
 * @property {(model: any) => string} [progress] The line above the form.
 * @property {(answers: Record<string, any[]>) => void} [onAnswers] Runs after every change.
 */

/**
 * @param {ToolConfig} config
 */
export function startTool(config) {
  const form = document.getElementById('ag-form');
  const out = document.getElementById('ag-out');
  if (!form || !out) return;

  const result = document.getElementById('ag-result');
  const progress = document.getElementById('ag-progress');
  const status = document.getElementById('ag-status');
  const copy = document.getElementById('ag-copy');
  const save = document.getElementById('ag-save');
  const reset = document.getElementById('ag-reset');
  const jump = document.getElementById('ag-jump');

  const inputs = Array.from(form.querySelectorAll('input'));
  let answers = config.readAnswers(location.hash);

  /** Say a short message to a screen reader. */
  function announce(text) {
    if (status) status.textContent = text;
  }

  /** Make the checkboxes say what the answers say. */
  function sync() {
    for (const input of inputs) {
      const values = answers[input.name] ?? [];
      input.checked = values.includes(config.value(input.value));
    }
    if (config.onAnswers) config.onAnswers(answers);
  }

  /** Draw the result of the answers. */
  function draw() {
    const model = config.build(answers);
    out.innerHTML = config.render(model);
    if (progress && config.progress) progress.textContent = config.progress(model);
  }

  /** Keep the answers in the address of the page. */
  function store() {
    const hash = writeHash(answers);
    history.replaceState(null, '', hash ? `#${hash}` : location.pathname);
  }

  form.addEventListener('change', (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    answers = choose(answers, config.questions, input.name, config.value(input.value), input.checked);
    sync();
    store();
    draw();
  });

  if (reset) {
    reset.addEventListener('click', () => {
      answers = {};
      sync();
      store();
      draw();
      announce('Answers cleared.');
    });
  }

  if (copy) {
    const label = copy.textContent;
    copy.addEventListener('click', async () => {
      const text = config.markdown(answers);
      try {
        await navigator.clipboard.writeText(text);
        copy.textContent = 'Copied';
        announce('Markdown copied.');
        setTimeout(() => {
          copy.textContent = label;
        }, 1600);
      } catch {
        // A browser that refuses the clipboard gets the text to copy by hand.
        const old = out.querySelector('.ag-fallback');
        if (old) old.remove();
        const area = document.createElement('textarea');
        area.className = 'ag-fallback';
        area.readOnly = true;
        area.rows = 12;
        area.value = text;
        out.prepend(area);
        area.select();
      }
    });
  }

  if (save) {
    save.addEventListener('click', () => {
      const url = URL.createObjectURL(new Blob([config.markdown(answers)], { type: 'text/markdown' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = config.filename;
      link.click();
      URL.revokeObjectURL(url);
    });
  }

  // A plain link to the panel would replace the answers in the hash, so the
  // jump is done here: it scrolls, and it moves the focus for a keyboard reader.
  if (jump && result) {
    jump.addEventListener('click', (event) => {
      event.preventDefault();
      result.scrollIntoView({ block: 'start' });
      result.focus({ preventScroll: true });
    });
  }

  sync();
  draw();
}

/**
 * Copy the text of a command when its button is pressed.
 *
 * @param {HTMLElement} out The panel that holds the commands.
 */
export function copyCommands(out) {
  out.addEventListener('click', async (event) => {
    if (!(event.target instanceof Element)) return;
    const button = event.target.closest('[data-cmd]');
    if (!button || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(button.textContent);
      button.classList.add('is-copied');
      setTimeout(() => button.classList.remove('is-copied'), 1200);
    } catch {
      // Nothing to copy to: the command stays selectable.
    }
  });
}
