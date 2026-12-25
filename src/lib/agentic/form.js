/**
 * The form logic the two agentic tools share.
 *
 * A tool keeps its answers in one object: the id of a question maps to the
 * values that are checked. The functions here change that object without
 * touching the DOM, so the rules of a form can be tested on their own.
 *
 * The answers also travel in the URL hash, so a filled form is a link.
 */

/**
 * @typedef {object} Question
 * @property {string} id
 * @property {boolean} multi Whether the question takes several answers.
 * @property {number} [none] Index of the "None of these" option, if it has one.
 * @property {string[]} [options] The values a question can hold, by index.
 */

/** @typedef {Record<string, any[]>} Answers */

/**
 * Apply one click to the answers.
 *
 * A single-answer question holds one value. A multi-answer question holds
 * any number of them, and "None of these" is exclusive with the rest: it
 * clears them when it is checked, and they clear it when they are checked.
 *
 * A value keeps the type it is given: the builder counts options by number,
 * the triage counts them by the string a checkbox carries. "None of these"
 * is compared as text, so the two never disagree about which value it is.
 *
 * @param {Answers} answers
 * @param {Question[]} questions Every question of the tool.
 * @param {string} id The question that was clicked.
 * @param {string | number} value
 * @param {boolean} checked
 * @returns {Answers} A new object; the one passed in is not changed. The same
 *   object comes back when no question has this id.
 */
export function choose(answers, questions, id, value, checked) {
  const question = questions.find((q) => q.id === id);
  if (!question) return answers;

  const current = answers[id] ?? [];
  const none = question.none === undefined ? null : String(question.none);
  /** @type {any[]} */
  let next;

  if (!question.multi) {
    next = checked ? [value] : current.filter((v) => v !== value);
  } else if (!checked) {
    next = current.filter((v) => v !== value);
  } else if (none === null) {
    next = [...current, value];
  } else {
    const rest = current.filter((v) => String(v) !== none);
    next = String(value) === none ? [value] : [...rest, value];
  }

  const after = { ...answers };
  if (next.length) after[id] = next;
  else delete after[id];
  return after;
}

/**
 * Read the answers out of a URL hash.
 *
 * Only what a question can hold is kept: an id no question has, and a value
 * that is not an index into the options of its question, are dropped.
 *
 * @param {string} hash The hash, with or without the leading `#`.
 * @param {Question[]} questions
 * @returns {Answers} Values as strings.
 */
export function readHash(hash, questions) {
  const byId = new Map(questions.map((q) => [q.id, q]));
  /** @type {Answers} */
  const answers = {};

  new URLSearchParams(hash.startsWith('#') ? hash.slice(1) : hash).forEach((raw, id) => {
    const question = byId.get(id);
    if (!question || !question.options) return;
    const values = raw
      .split(',')
      .filter((v) => /^\d+$/.test(v) && Number(v) < question.options.length);
    if (values.length) answers[id] = values;
  });

  return answers;
}

/**
 * Write the answers into the part of a URL that follows the `#`.
 *
 * @param {Answers} answers
 * @returns {string} An empty string when nothing is answered.
 */
export function writeHash(answers) {
  return Object.entries(answers)
    .map(([id, values]) => `${id}=${values.join(',')}`)
    .join('&');
}
