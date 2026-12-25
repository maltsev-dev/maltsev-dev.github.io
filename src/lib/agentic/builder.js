/**
 * What to build: the rule engine of the agent architecture builder.
 *
 * The page asks thirty questions about a planned agent system. This module
 * turns the answers into a request path, a set of components, the decisions
 * that follow from the answers, and the contradictions between them.
 *
 * Nothing here touches the DOM. The page renders the questions from
 * `QUESTIONS` at build time and calls `build` in the browser on every change.
 * `tests/agentic/builder.test.js` checks the engine against the original
 * standalone tool, answer by answer.
 */
import { choose, readHash, writeHash } from './form.js';

/**
 * @typedef {import('./form.js').Question} Question
 * @property {string} section The group the question opens, or an empty string.
 * @property {string} question
 * @property {string} why What the answer decides.
 * @property {string} hint What to measure or find out before answering.
 */

/**
 * The questions, in the order the page asks them.
 *
 * @type {(Question & { section: string, question: string, why: string, hint: string })[]}
 */
export const QUESTIONS = [
  {
    id: 'lat',
    section: 'Product and process',
    question: 'How fast must the answer be?',
    why: 'Synchronous or asynchronous loop',
    hint: 'p95 or p99? To the first token or to the full answer?',
    multi: false,
    options: ['Under 3 seconds', '10–60 seconds', 'Minutes or longer'],
  },
  {
    id: 'flow',
    section: '',
    question: 'How repeatable are the steps?',
    why: 'A chain or an agent loop',
    hint: 'Share of typical scenarios from real logs.',
    multi: false,
    options: ['Fixed script', 'Variable cases', 'Both'],
  },
  {
    id: 'write',
    section: '',
    question: 'What does the agent do in external systems?',
    why: 'Idempotency and confirmations',
    hint: 'List the operations and whether each can be undone.',
    multi: false,
    options: [
      'Read only',
      'Reversible actions: tickets, statuses',
      'Money, contracts, customer emails',
    ],
  },
  {
    id: 'appr',
    section: '',
    question: 'Who confirms the actions?',
    why: 'Pauses, timeouts, escalation',
    hint: 'How long to wait, who covers, what to do on silence.',
    multi: false,
    options: ['Nobody', 'The user themselves', 'A responsible employee'],
  },
  {
    id: 'load',
    section: '',
    question: 'Load',
    why: 'Scaling',
    hint: 'Peak load and the duration of one task.',
    multi: false,
    options: ['Up to 1 request/s', '1–20 requests/s', 'More than 20 requests/s or sharp spikes'],
  },
  {
    id: 'cost',
    section: '',
    question: 'Economics against manual work',
    why: 'Budgets and model choice',
    hint: 'Cost of a successful case, including escalations.',
    multi: false,
    options: ['Large margin', 'At the edge of payback'],
  },
  {
    id: 'early',
    section: '',
    question: 'Where can a request end early?',
    why: 'Saving LLM calls',
    hint: 'Share of such requests in the total flow.',
    multi: true,
    none: 3,
    options: [
      'Greetings and off-topic',
      'Refusal by permissions',
      'A ready answer from cache',
      'None of these',
    ],
  },
  {
    id: 'integ',
    section: 'Orchestration and tools',
    question: 'How to combine LangGraph and Temporal?',
    why: 'What repeats on failure',
    hint: 'Where state lives and what survives a worker restart.',
    multi: false,
    options: ['The whole graph in one Activity', 'Graph steps as separate Activities', 'Not decided yet'],
  },
  {
    id: 'dur',
    section: '',
    question: 'How long does one task live, including waits?',
    why: 'History, timers, deploy',
    hint: 'The longest real case, weekends included.',
    multi: false,
    options: ['Seconds', 'Minutes or hours', 'Days and weeks'],
  },
  {
    id: 'conc',
    section: '',
    question: 'What to do with a new message while the previous one is processing?',
    why: 'Concurrency inside a session',
    hint: 'Account for a double click and a repeated webhook.',
    multi: false,
    options: ['Queue it', 'Interrupt and recompute', 'Reject until the answer'],
  },
  {
    id: 'tools',
    section: '',
    question: 'How many tools does the agent have?',
    why: 'Tool selection and permissions',
    hint: 'Who owns each API and whether a test environment exists.',
    multi: false,
    options: ['Up to 10', '10–30', 'More than 30 or pluggable MCP servers'],
  },
  {
    id: 'ext',
    section: '',
    question: 'Peculiarities of external systems',
    why: 'Retries and compensations',
    hint: 'Limits, timeouts and behavior on partial failure.',
    multi: true,
    none: 4,
    options: [
      'Rate limits',
      'Slow or unstable',
      'No idempotency keys',
      'Several writes in one operation',
      'None of these',
    ],
  },
  {
    id: 'rag',
    section: 'Data and search',
    question: 'Internal documents',
    why: 'Whether RAG is needed and which store',
    hint: 'Volume in chunks in a year, not only now.',
    multi: false,
    options: ['Not needed', 'Up to a million chunks', 'Millions of chunks and more'],
  },
  {
    id: 'fmt',
    section: '',
    question: 'Source formats',
    why: 'Ingestion loop',
    hint: 'Collect the 10 dirtiest files.',
    multi: true,
    options: ['Text, Markdown, API', 'PDF, scans, tables'],
  },
  {
    id: 'exact',
    section: '',
    question: 'Do they search by part numbers, codes, IDs?',
    why: 'Hybrid search',
    hint: 'Examples of real queries with codes.',
    multi: false,
    options: ['Yes', 'No'],
  },
  {
    id: 'fresh',
    section: '',
    question: 'How often do documents change?',
    why: 'Indexing and cache invalidation',
    hint: 'How fast must a deleted document disappear from answers?',
    multi: false,
    options: ['Weekly or less often', 'Daily', 'Almost in real time'],
  },
  {
    id: 'repeat',
    section: '',
    question: 'Do questions repeat?',
    why: 'Answer cache',
    hint: 'Does the answer depend on the user and the date?',
    multi: false,
    options: ['Yes, many are typical', 'Almost all are unique'],
  },
  {
    id: 'cite',
    section: '',
    question: 'Are source links needed in the answer?',
    why: 'Groundedness check',
    hint: 'A link to the document, the page or the fragment?',
    multi: false,
    options: ['Mandatory: no answer without a source', 'Desirable', 'Not needed'],
  },
  {
    id: 'mem',
    section: '',
    question: 'Remember the user between sessions?',
    why: 'Long-term memory',
    hint: 'What to remember and whether the user can erase it.',
    multi: false,
    options: ['No', 'Yes'],
  },
  {
    id: 'users',
    section: 'Security',
    question: 'Who are the users?',
    why: 'Authentication and limits',
    hint: 'Is there SSO or OIDC, where do roles come from.',
    multi: false,
    options: ['Authenticated employees', 'Authenticated customers', 'Anonymous'],
  },
  {
    id: 'acc',
    section: '',
    question: 'Access model',
    why: 'OPA and search filters',
    hint: 'How fast does a revoked permission reach search?',
    multi: true,
    none: 3,
    options: ['Several tenants', 'Document-level permissions', 'Roles for tools', 'None of these'],
  },
  {
    id: 'untr',
    section: '',
    question: 'Does the agent read untrusted content?',
    why: 'Emails, web, user files: prompt injection risk',
    hint: 'Which tools are available after reading such content?',
    multi: false,
    options: ['Yes', 'No'],
  },
  {
    id: 'pii',
    section: '',
    question: 'Is there personal data?',
    why: 'Masking',
    hint: 'Data types and whether models need the original values.',
    multi: false,
    options: ['Yes', 'No'],
  },
  {
    id: 'lang',
    section: '',
    question: 'Languages of queries and documents',
    why: 'Search, embeddings, Presidio',
    hint: 'Mixed languages in one query and transliteration.',
    multi: true,
    options: ['English', 'Russian', 'Other'],
  },
  {
    id: 'resid',
    section: '',
    question: 'What may be sent to cloud LLMs?',
    why: 'Data residency',
    hint: 'Who approves: legal, security, the client?',
    multi: false,
    options: ['Any data', 'Only masked data', 'Nothing: local models only'],
  },
  {
    id: 'ret',
    section: '',
    question: 'Are there requirements for storing and deleting data?',
    why: 'Audit, retention, deletion on request',
    hint: 'Retention periods for conversations, traces and Temporal history.',
    multi: false,
    options: ['Yes', 'No'],
  },
  {
    id: 'ch',
    section: 'Operations',
    question: 'How is the answer delivered?',
    why: 'Channel',
    hint: 'What does the user see after the connection drops?',
    multi: true,
    options: ['Synchronous JSON', 'Streaming SSE', 'Webhook, Slack, Teams'],
  },
  {
    id: 'sla',
    section: '',
    question: 'Availability requirements',
    why: 'Redundancy',
    hint: 'What must work when the LLM is unavailable?',
    multi: false,
    options: ['No hard commitments', '99.5%', '99.9% and above, RPO/RTO defined'],
  },
  {
    id: 'ops',
    section: '',
    question: 'Where will Temporal run, if needed?',
    why: 'Who operates it',
    hint: 'Who is on call and updates the cluster.',
    multi: false,
    options: ['Temporal Cloud', 'Self-hosted'],
  },
  {
    id: 'eval',
    section: '',
    question: 'Are there reference questions, answers and a success metric?',
    why: 'Release acceptance criterion',
    hint: 'Acceptance threshold and who labels the examples.',
    multi: false,
    options: ['Yes', 'No'],
  },
];

/**
 * What a state code means, by index.
 *
 * 0 not needed · 1 needed · 2 measure or optional · 3 clarify
 */
export const STATES = ['not needed', 'needed', 'measure or optional', 'clarify'];

/** The name of the result, by the key the engine picks. */
const TITLES = {
  durable: 'Durable loop: Temporal and LangGraph',
  light: 'Lightweight loop without Temporal',
  open: 'Answer the questions about latency and agent actions',
};

/** How the LLM step of the request path is drawn, by the answer on repeatability. */
const LOOPS = {
  fixed: 'linear graph without a free loop',
  agent: 'agent loop with limits on steps, tokens and time',
  router: 'router: linear branches and a bounded agent',
  open: 'graph type depends on step repeatability',
};

/**
 * The state of a component: needed when the condition holds, not needed when
 * every answer it depends on is there, and "clarify" while one is missing.
 *
 * @param {string[]} deps
 * @param {boolean} condition
 * @param {(k: string) => boolean} has
 * @returns {0 | 1 | 3}
 */
const state = (deps, condition, has) => (condition ? 1 : deps.every(has) ? 0 : 3);

/**
 * Turn the answers into an architecture.
 *
 * @param {Record<string, number[]>} answers Option indexes, by question id.
 * @returns {{
 *   titleKey: 'durable' | 'light' | 'open',
 *   title: string,
 *   pipe: [string, number][],
 *   comps: [string, number, string][],
 *   decisions: string[],
 *   risks: string[],
 *   open: string[],
 * }}
 */
export function build(answers) {
  const has = (k) => (answers[k]?.length ?? 0) > 0;
  const is = (k, i) => Boolean(answers[k]?.includes(i));
  const st = (deps, condition) => state(deps, condition, has);

  const writes = is('write', 1) || is('write', 2);
  const temporal = st(
    ['lat', 'write'],
    writes || is('lat', 2) || is('dur', 1) || is('dur', 2)
  );
  const docs = is('rag', 1) || is('rag', 2);
  const rag = st(['rag'], docs);
  const pii = st(['pii'], is('pii', 0));
  const acl = is('acc', 0) || is('acc', 1) || is('acc', 2);
  const opa = acl || writes ? 1 : has('acc') && has('write') ? 2 : 3;
  const cache = is('repeat', 0) ? 2 : st(['repeat'], false);
  const hitl = st(['write', 'appr'], writes && (is('appr', 1) || is('appr', 2)));
  const loop = is('flow', 0)
    ? LOOPS.fixed
    : is('flow', 1)
      ? LOOPS.agent
      : is('flow', 2)
        ? LOOPS.router
        : LOOPS.open;

  /** @type {[string, number][]} */
  const pipe = [
    ['Client and WAF', 1],
    ['FastAPI: authentication, rate limits', 1],
    ['OPA: permissions', opa],
    ['Presidio: masking', pii],
    ['Semantic Cache', cache],
    ['Temporal Workflow', temporal],
    ['LangGraph Router', 1],
    ['RAG and document permissions', rag],
    [`LLM via LiteLLM: ${loop}`, 1],
    ['Human confirmation', hitl],
    ['Write tools', st(['write'], writes)],
    ['Output checks and answer', 1],
  ];

  /** @type {[string, number, string][]} */
  const comps = [
    ['FastAPI', 1, 'Entry point and authentication'],
    ['LangGraph', 1, loop],
    [
      'Temporal',
      temporal,
      temporal === 1
        ? 'Long tasks or writes: retries and pauses'
        : temporal === 0
          ? 'Short read-only requests'
          : 'Depends on latency and actions',
    ],
    ['PostgreSQL', 1, 'State, audit, deduplication'],
    [
      'pgvector and tsvector',
      is('rag', 2) ? 2 : rag,
      is('rag', 2) ? 'Compare with a separate vector database' : 'Document search',
    ],
    ['Reranker', docs ? 2 : rag, 'Enable if it improves quality on evals; skip on timeout'],
    [
      'Document ingestion worker',
      rag === 1 ? (is('fmt', 1) ? 1 : 2) : rag,
      is('fmt', 1) ? 'Parsing, OCR, tables, chunk checks' : 'Simple ingestion is enough',
    ],
    [
      'Redis',
      is('pii', 0) || is('repeat', 0) || is('ch', 1) ? 1 : st(['pii', 'repeat', 'ch'], false),
      'token_map, cache, token stream',
    ],
    ['Semantic Cache', cache, 'Only after measuring the hit rate and false matches'],
    ['Presidio', pii, 'PII masking; on failure the request is blocked'],
    ['OPA', opa, 'Access policies for data and tools'],
    ['LiteLLM', 1, 'Model aliases, budgets, fallback'],
    ['Local inference', st(['resid'], is('resid', 2)), 'Cloud models are not allowed'],
    [
      'Long-term memory',
      st(['mem'], is('mem', 1)),
      'Separate table: tenant_id, user_id, TTL',
    ],
    ['OTel and Langfuse', 1, 'Traces, cost, quality'],
  ];

  /** @type {string[]} */
  const decisions = [];
  /** @type {string[]} */
  const risks = [];
  const d = (condition, text) => condition && decisions.push(text);
  const r = (condition, text) => condition && risks.push(text);

  d(is('lat', 0), 'Fast path: a time limit on every stage, a fast model, a minimum of calls.');
  d(is('lat', 1), 'Show the user progress by stage, and set an overall deadline.');
  d(
    is('lat', 2),
    'Asynchronous API: 202 and run_id, status by polling or webhook, task cancellation.'
  );
  d(
    temporal === 1 && !is('integ', 0),
    'Run the LLM and the tools in separate Activities, and keep the Workflow deterministic. Do not hide the whole graph in one Activity: a retry will run it again from the start.'
  );
  d(
    temporal === 1,
    'Version the Workflow on deploy, use Continue-As-New for long history, and pass large data by reference.'
  );
  d(
    temporal === 1 && is('ch', 1),
    'Send tokens from the Activity through a separate channel (for example Redis Streams) into SSE: Temporal history is not suitable for streaming.'
  );
  d(
    writes,
    'Keep the idempotency key stable across retries (workflow_id and the step id). If the external system does not accept it, deduplicate and reconcile the result.'
  );
  d(
    hitl === 1,
    'HITL through Signal or Update: show the exact parameters of the action, set a timeout and an escalation, and re-check permissions before execution.'
  );
  d(
    is('exact', 0) && docs,
    'Hybrid search with RRF plus exact match on a separate field of codes (or pg_trgm): tsvector alone is not enough.'
  );
  d(
    is('exact', 1) && docs,
    'Start with vector search, and add hybrid search if evals show misses.'
  );
  d(
    acl && docs,
    'Filter by tenant and permissions inside the search SQL query; check HNSW recall with filters (iterative index scan).'
  );
  d(is('fresh', 0) && docs, 'Batch reindexing on a schedule.');
  d(is('fresh', 1) && docs, 'Daily incremental indexing that deletes what is outdated.');
  d(
    is('fresh', 2) && docs,
    'Upsert and delete by source events, with the index version in the cache key.'
  );
  d(
    cache === 2,
    'The semantic cache searches by embedding similarity (a query hash gives only an exact cache). Filters: tenant, permissions, index, prompt and model versions.'
  );
  d(
    is('pii', 0),
    'Mask before the LLM, the logs and the traces; store the token_map with a TTL and encryption.'
  );
  d(
    is('pii', 0) && (is('lang', 1) || is('lang', 2)),
    'Presidio for non-English languages: its own NLP model, recognizers and completeness tests.'
  );
  d(
    is('lang', 1) || is('lang', 2),
    'Choose embeddings, the reranker and the full-text search configuration for your languages.'
  );
  d(
    is('resid', 1),
    'Send only masked text to the cloud; on a masking error, do not make the call.'
  );
  d(is('resid', 2), 'Point the LiteLLM aliases at local models; estimate GPU and quality.');
  d(is('users', 2), 'Strict rate limit, public documents only.');
  d(
    is('load', 0),
    'Compact start: one API replica and one worker (at least two when an SLA applies).'
  );
  d(
    is('load', 1) || is('load', 2),
    'Several replicas; scale workers by schedule-to-start latency and slot occupancy, and account for the LLM provider limits.'
  );
  d(is('cost', 1), 'A cheap model for routing, per-tenant budgets, no unnecessary reflection.');
  d(
    has('early') && !is('early', 3),
    'Put early exits before RAG and the heavy model; read the cache only after the permission check.'
  );
  d(
    is('sla', 1) || is('sla', 2),
    'At least two replicas, backup models, and a degraded mode when the LLM fails.'
  );
  d(
    is('sla', 2),
    'Highly available PostgreSQL, with regular recovery drills against the RPO/RTO.'
  );
  d(
    temporal === 1 && is('ops', 1),
    'Self-hosted Temporal: budget people for the database, upgrades and monitoring.'
  );
  d(
    is('ret', 0),
    'A storage map: PostgreSQL, Temporal history, traces, cache. For each one, a retention period and a deletion method.'
  );
  d(is('eval', 0), 'Regression evals in CI as a release condition.');

  r(
    is('lat', 0) && hitl === 1,
    'Waiting for a human is incompatible with a 3 s answer: split the fast read path from the asynchronous action path.'
  );
  r(
    is('write', 2) && is('appr', 0),
    'Critical actions without confirmation: add HITL or strict automatic limits.'
  );
  r(is('users', 2) && writes, 'Anonymous users must not be given write tools.');
  r(
    is('exact', 0) && cache === 2,
    'The semantic cache can return an answer about a different part number: for queries with codes, use only the exact key.'
  );
  r(
    is('untr', 0),
    writes
      ? 'Prompt injection through content can trigger an action: tool permissions no wider than the user permissions, an allowlist of recipients, confirmation.'
      : 'Prompt injection through content: treat it as data, not instructions, and check the links in the answer.'
  );
  r(
    is('pii', 0) && temporal === 1,
    'PII can stay in Temporal history: a Payload Codec with encryption, or pass references instead of data.'
  );
  r(
    is('pii', 0) && is('ch', 1),
    'Streaming makes it hard to check the whole answer: buffer the chunks or release them after the check.'
  );
  r(
    is('resid', 2) && is('lat', 0),
    'Local models and a 3 s answer: a load test is needed before the architecture is frozen.'
  );
  r(
    is('lat', 0) && temporal === 1,
    'Temporal adds latency to every step: measure it on a prototype, or serve reads directly.'
  );
  r(is('eval', 1), 'No reference set: collect at least 50–100 examples before the release.');

  d(
    is('integ', 0) && temporal === 1,
    'The graph in one Activity: heartbeat and a checkpointer in PostgreSQL, so that a retry continues from the last saved step.'
  );
  r(
    is('integ', 0) && writes,
    'The whole graph in one Activity and there are writes: a retry can perform the action twice. Move the writes into separate Activities.'
  );
  r(
    is('integ', 0) && hitl === 1,
    'Do not wait for a human inside an Activity: finish it before the pause, the Workflow must wait.'
  );
  d(
    is('integ', 2) && temporal === 1,
    'Build a prototype of both options and test stopping a worker in the middle of a task.'
  );
  d(is('dur', 1) && temporal === 1, 'For long Activities, set a heartbeat, timeouts and cancellation.');
  d(is('dur', 2), 'Workflow timers, Worker Versioning or patching for unfinished runs.');
  r(
    is('dur', 0) && hitl === 1,
    'The task lives for seconds, but a human is needed: clarify the waiting time.'
  );
  d(
    is('conc', 0) && temporal === 1,
    'One Workflow per session; accept messages through Signal or Update and queue them.'
  );
  d(is('conc', 0) && temporal === 0, 'A queue or a per-session lock in Redis.');
  d(is('conc', 1), 'On interrupt, cancel the computation, but do not abort a write that has started.');
  d(is('conc', 2), 'Answer 409 to a parallel request and block input in the interface.');
  d(is('tools', 0), 'A static list of tools with strict argument schemas.');
  d(is('tools', 1), 'A router picks the group of tools, and the model sees only what it needs.');
  d(
    is('tools', 2),
    'A registry and tool selection, pinned versions of MCP servers, an allowlist.'
  );
  r(is('tools', 2) && is('lat', 0), 'A large tool set bloats the prompt and the latency.');
  d(is('ext', 0), 'A rate limiter and a separate queue for calls that are rate limited.');
  d(is('ext', 1), 'Timeouts, backoff, a circuit breaker and a separate pool of workers.');
  r(
    is('ext', 2) && writes,
    'A write without idempotency: disable the automatic retry, check the operation status first, and call a human when the outcome is unclear.'
  );
  d(is('ext', 3) && writes, 'A saga with compensations for a chain of writes; cover the rollback with tests.');
  d(
    is('cite', 0) && docs,
    'Check that the answer rests on the retrieved fragments, otherwise refuse.'
  );
  d(is('cite', 1) && docs, 'Store the ids of the fragments and show the links.');
  r(
    is('cite', 0) && is('rag', 0),
    'Sources are required, but documents are not connected: clarify where to take the links from.'
  );
  r(is('cite', 0) && is('ch', 1), 'The source check conflicts with streaming: check before releasing.');

  const titleKey = temporal === 1 ? 'durable' : temporal === 0 ? 'light' : 'open';
  const open = QUESTIONS.filter((q) => !has(q.id)).map((q) => q.id);

  return { titleKey, title: TITLES[titleKey], pipe, comps, decisions, risks, open };
}

/**
 * The result as Markdown, for a design document or a ticket.
 *
 * @param {Record<string, number[]>} answers
 * @returns {string}
 */
export function markdown(answers) {
  const m = build(answers);
  const list = (items) => items.map((x) => `- ${x}`).join('\n') || '- none';
  const answered = QUESTIONS.filter((q) => answers[q.id]?.length).map(
    (q) => `${q.question} ${answers[q.id].map((i) => q.options[i]).join(', ')}`
  );

  return (
    `# ${m.title}\n\n` +
    `## Answers\n${list(answered)}\n\n` +
    `## Request path\n${list(m.pipe.map((p) => `${p[0]}: ${STATES[p[1]]}`))}\n\n` +
    `## Components\n${list(m.comps.map((c) => `${c[0]}: ${STATES[c[1]]}. ${c[2]}`))}\n\n` +
    `## Decisions\n${list(m.decisions)}\n\n` +
    `## Risks\n${list(m.risks)}\n\n` +
    `## Open questions\n${list(m.open.map((id) => QUESTIONS.find((q) => q.id === id).question))}\n`
  );
}

/**
 * Read the answers out of a URL hash.
 *
 * @param {string} hash
 * @returns {Record<string, number[]>}
 */
export function readAnswers(hash) {
  const raw = readHash(hash, QUESTIONS);
  return Object.fromEntries(Object.entries(raw).map(([id, values]) => [id, values.map(Number)]));
}

export { choose, writeHash };
