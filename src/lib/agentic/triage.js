/**
 * How to fix: the rule engine of the incident triage.
 *
 * The page shows what an on-call engineer sees during an incident in an agent
 * system. This module turns the marked symptoms and the confirmed findings
 * into the leads that come first, the action plan for every symptom, and the
 * failure modes the symptoms point at.
 *
 * Nothing here touches the DOM. The page renders the questions from the data
 * at build time and calls `build` in the browser on every change.
 * `tests/agentic/triage.test.js` checks the engine against the original
 * standalone tool, answer by answer.
 */
import { choose, writeHash } from './form.js';

/**
 * @typedef {import('./form.js').Question} Question
 * @property {string} [title] The label of the question.
 */

/**
 * What the engineer marks about the incident itself.
 *
 * @type {(Question & { title: string })[]}
 */
export const CONTEXT = [
  {
    id: 'sv',
    title: 'Incident severity',
    multi: false,
    options: ['Data breach or money', 'Degradation for many users', 'Limited impact'],
  },
  {
    id: 'sc',
    title: 'Blast radius',
    multi: false,
    options: ['All tenants', 'One tenant_id or tool_name', 'One request_id', 'Unknown so far'],
  },
  {
    id: 'dp',
    title: 'What changed in the last 30 minutes?',
    multi: true,
    none: 4,
    options: [
      'Code or workers',
      'OPA Rego policies',
      'Prompts or models in LiteLLM',
      'kb_epoch or index migration',
      'None of these',
    ],
  },
  {
    id: 'lp',
    title: 'Is the agent in a loop of paid calls or violating a policy?',
    multi: false,
    options: ['Yes', 'No'],
  },
];

/** The checkboxes of the symptoms, and of the findings under them. */
export const SYMPTOM_QUESTION = { id: 'sy', multi: true };
export const FINDING_QUESTION = { id: 'ck', multi: true };

/** Every question of the tool, for the form logic. */
export const QUESTIONS = [...CONTEXT, SYMPTOM_QUESTION, FINDING_QUESTION];

/**
 * @typedef {object} Symptom
 * @property {string} id
 * @property {string} symptom What the engineer sees.
 * @property {string} stage Where in the system the symptom belongs.
 * @property {string} where Which metrics, logs or traces to open.
 * @property {{ finding: string, action: string }[]} findings What may be the cause, and what to do.
 * @property {string[]} commands Commands for the stack, copied on click.
 */

/** @type {Symptom[]} */
export const SYMPTOMS = [
  {
    id: '0',
    symptom: 'Spike of 403 and 429 at the edge, no requests in FastAPI',
    stage: '1.1 Perimeter',
    where: 'Nginx and WAF metrics, Loki: status 403 or 429',
    findings: [
      {
        finding: 'The WAF blocks a legitimate prompt as SQLi or XSS',
        action:
          'Add an exception for the message field in the JSON body; keep the headers and the URL under check',
      },
      {
        finding: 'The Nginx rate_limit or the tenant_quota in Redis is exhausted',
        action: 'Check the tenant quotas; do not disable them in production',
      },
      {
        finding: 'SSE connections are cut',
        action:
          'proxy_buffering off, keepalive and reconnection with Last-Event-ID; decouple SSE from the Workflow lifetime and take the status from Temporal or Redis',
      },
    ],
    commands: [
      `sum by (status) (count_over_time({app="nginx"} | json | status=~"403|429" [5m]))`,
      `proxy_buffering off;\nproxy_read_timeout 3600s;`,
    ],
  },
  {
    id: '1',
    symptom: '401, 403, 409 or 503 at the entrance',
    stage: '1.2 Authorization and quotas',
    where: 'FastAPI logs, policy_denied_total',
    findings: [
      {
        finding: 'The JWT has expired, the kid does not match, or the Rego agent.api is wrong',
        action: 'Check the JWKS and the kid, run opa test',
      },
      {
        finding:
          '409: the same Idempotency-Key with a different payload, or the previous request is still IN_PROGRESS',
        action: 'This is the protection working: find the original request, do not disable the check',
      },
      {
        finding: '503: OPA or Redis is unavailable (fail-closed)',
        action: 'Check the OPA and Redis healthchecks, restore the service',
      },
    ],
    commands: [
      `sum by (tenant_id) (rate(policy_denied_total[5m]))`,
      `opa test ./policies -v`,
      `redis-cli PING && redis-cli INFO clients`,
    ],
  },
  {
    id: '2',
    symptom: 'PII: [PERSON_1] in the answer, 503 on sanitization, guardrail_blocked is growing',
    stage: '1.3 PII and guardrails',
    where: 'FastAPI traces, guardrail_blocked_total',
    findings: [
      {
        finding: 'The TTL of the demasking keys in Redis expired before the Workflow',
        action: 'The TTL must exceed the maximum Workflow lifetime plus the idempotency window',
      },
      {
        finding: 'Presidio is hung or unavailable',
        action: 'Restart the replica; block the traffic for that time (fail-closed)',
      },
      {
        finding: 'Guardrails timeout in LiteLLM',
        action: 'Check the classifier latency, do not disable the check',
      },
    ],
    commands: [
      `redis-cli TTL <token_map_key>`,
      `temporal workflow describe --workflow-id <id>`,
      `rate(guardrail_blocked_total[5m])`,
    ],
  },
  {
    id: '3',
    symptom: 'Cache: cache_bypass is growing, Redis or FT.SEARCH timeouts',
    stage: '2.1 Cache',
    where: 'cache_bypass_total, redis_command_duration_seconds',
    findings: [
      {
        finding: 'Redis hit maxmemory and is evicting',
        action: 'Check the eviction policy, add memory',
      },
      {
        finding: 'A heavy FT.SEARCH blocks Redis',
        action: 'Turn off the L2 Semantic Cache with a flag, keep the L1 Exact cache',
      },
      {
        finding: 'The cache embedder is slow (100–250 ms)',
        action: 'Check the embedder load and the HNSW index',
      },
      {
        finding: 'Eviction (allkeys-lru) removes critical keys: token_map, idempotency',
        action: 'Move the critical state to a separate Redis or enable noeviction',
      },
    ],
    commands: [
      `redis-cli INFO memory | grep -E "used_memory_human|maxmemory_policy"`,
      `redis-cli INFO stats | grep evicted_keys`,
      `redis-cli SLOWLOG GET 10`,
      `rate(cache_bypass_total[5m])`,
    ],
  },
  {
    id: '4',
    symptom: 'Stale or foreign answers from the cache',
    stage: '2.2 Cache',
    where: 'User complaints, key structure',
    findings: [
      {
        finding: 'The key has no kb_epoch, tenant_id, acl_hash or policy_model_ver',
        action: 'Add the missing fields to the key and invalidate the cache',
      },
      {
        finding: 'A degraded answer or a request with write intent was cached',
        action: 'Do not cache such answers; invalidate the affected ones',
      },
      {
        finding: 'The knowledge base was updated, kb_epoch did not change',
        action:
          'Increase kb_epoch per tenant and with rate limiting: a global flush sends all traffic to the LLM and the database',
      },
    ],
    commands: [`redis-cli INCR <tenant or global kb_epoch key>`],
  },
  {
    id: '5',
    symptom: 'Tasks hang in the Temporal queue, the backlog is growing',
    stage: '3.1 Queues',
    where: 'Temporal UI: Task Queues, Pollers; schedule_to_start_latency',
    findings: [
      {
        finding: 'Pollers = 0: the workers crashed or lost the connection',
        action: 'Start the workers, check the network and the Temporal address',
      },
      {
        finding: 'Heavy tasks occupy the interactive workers',
        action: 'Split the queues into agent-fast and agent-heavy, scale each one',
      },
      {
        finding: 'The worker was killed by memory (OOMKilled)',
        action: 'Lower max_concurrent_activities, raise the container limits',
      },
      {
        finding: 'The backlog is in Activities, not in Workflow Tasks',
        action:
          'Look at the Activity schedule_to_start and the free slots, scale the workers of that queue',
      },
    ],
    commands: [
      `temporal task-queue describe --task-queue agent-fast`,
      `histogram_quantile(0.95, sum by (le, task_queue) (rate(temporal_activity_schedule_to_start_latency_bucket[5m])))`,
      `docker inspect -f '{{.State.OOMKilled}}' <worker_container>`,
      `histogram_quantile(0.95, sum by (le, task_queue) (rate(temporal_workflow_task_schedule_to_start_latency_bucket[5m])))`,
    ],
  },
  {
    id: '6',
    symptom: 'NonDeterministicError, the Workflow Task retries forever',
    stage: '3.2 Nondeterminism',
    where: 'Temporal UI: Running with Workflow Task retries, History',
    findings: [
      {
        finding: 'The graph code changed without workflow.patched() or Worker Versioning',
        action:
          'If the Workflows have not advanced, roll back the worker; otherwise patch forward through workflow.patched() or Worker Versioning, or reset',
      },
      {
        finding: 'The Workflow has I/O, datetime.now() or uuid4()',
        action: 'Move it into an Activity, or use workflow.now() and workflow.uuid4()',
      },
      {
        finding: 'The history has grown too large (warnings start at 10,240 events or 10 MB)',
        action: 'Add continue_as_new by an iteration threshold',
      },
    ],
    commands: [
      `temporal workflow describe --workflow-id <id>`,
      `temporal workflow show --workflow-id <id>`,
      `temporal workflow reset --workflow-id <id> --type LastWorkflowTask --reason "fix"`,
      `temporal workflow list --query 'ExecutionStatus="Running"' --limit 20`,
    ],
  },
  {
    id: '7',
    symptom: 'The graph is in a loop or the Workflow waits for a Signal',
    stage: '3.3 Loop and HITL',
    where: 'Langfuse: dozens of identical calls; Temporal: Waiting for Signal',
    findings: [
      {
        finding: 'The agent repeats the call with the same arguments and the same error',
        action: 'Set a recursion_limit and maximum_attempts, add a kill switch if needed',
      },
      {
        finding: 'The human did not send the approval Signal',
        action: 'Check the interface and the signal delivery, set a wait timer',
      },
      {
        finding: 'The Workflow has no timeouts',
        action: 'workflow_run_timeout and workflow.wait_condition(..., timeout=...)',
      },
    ],
    commands: [
      `temporal workflow signal --workflow-id <id> --name <signal_name> --input '{"approved": false}'`,
      `temporal workflow terminate --workflow-id <id> --reason "loop"`,
    ],
  },
  {
    id: '8',
    symptom: 'LiteLLM: 429, 5xx, growing TTFT, context or format errors',
    stage: '4.1 LLM gateway',
    where: 'litellm_requests_total, llm_ttft_seconds, Generations in Langfuse',
    findings: [
      {
        finding: 'The RPM or TPM of the main provider is exhausted',
        action: 'Check the fallback to the backup deployment in LiteLLM',
      },
      {
        finding: 'ContextWindowExceededError: the RAG or tool output is not truncated',
        action: 'Truncate the history and the chunks by tokens before the call',
      },
      {
        finding: 'Structured Output: Pydantic ValidationError',
        action: 'Check the schema and the prompt, limit the number of retries',
      },
    ],
    commands: [
      `sum by (model) (rate(litellm_requests_total[5m]))`,
      `histogram_quantile(0.95, sum by (le) (rate(llm_ttft_seconds_bucket[5m])))`,
    ],
  },
  {
    id: '9',
    symptom: 'RAG: empty context or foreign documents',
    stage: '5.1 Search and permissions',
    where: 'The hybrid_rag span in Langfuse: documents before and after the filter',
    findings: [
      {
        finding: 'The ACL filters did not reach the SQL (tenant_id, role_ids, group_ids)',
        action: 'Fix the context passing, verify with a control query',
      },
      {
        finding: 'The vector dimension does not match after the embeddings changed',
        action: 'Blue/green index migration; do not mix the models',
      },
      {
        finding: 'The filters cut the result after HNSW and leave nothing',
        action: 'Enable the iterative scan in pgvector and check the recall',
      },
    ],
    commands: [
      `-- substitute your table names\nSELECT vector_dims(embedding) FROM chunks LIMIT 1;`,
      `EXPLAIN (ANALYZE, BUFFERS)\nSELECT id FROM chunks\nWHERE tenant_id = $1 AND acl && $2::text[]\nORDER BY embedding <=> $3 LIMIT 20;`,
      `SET hnsw.iterative_scan = relaxed_order;`,
    ],
  },
  {
    id: '10',
    symptom: 'Slow Reranker or PostgreSQL, too many clients',
    stage: '5.2 Reranker and database',
    where: 'reranker_bypass_total, pg_stat_activity, PgBouncer',
    findings: [
      {
        finding: 'The Reranker times out or returns 5xx',
        action: 'It must fail open: return the top-K from RRF',
      },
      {
        finding: 'The PostgreSQL connection pool is exhausted',
        action: 'Check PgBouncer (transaction pooling) and max_connections',
      },
      {
        finding: 'The HNSW, IVFFlat or GIN indexes degraded',
        action: 'Check the indexes, temporarily lower hnsw.ef_search (at the cost of recall)',
      },
    ],
    commands: [
      `SELECT state, wait_event_type, count(*) FROM pg_stat_activity GROUP BY 1,2 ORDER BY 3 DESC;`,
      `SELECT pid, now()-query_start AS dur, left(query,100) FROM pg_stat_activity WHERE state <> 'idle' ORDER BY dur DESC LIMIT 10;`,
      `-- PgBouncer console\nSHOW POOLS;`,
      `SET hnsw.ef_search = 40;`,
    ],
  },
  {
    id: '11',
    symptom: 'Tools: unknown_outcome, duplicate side effects',
    stage: '6.1 Tool Gateway',
    where: 'tool_inbox and tool_outbox, ToolUnknownOutcomeSpike, Activities in Retry',
    findings: [
      {
        finding: 'The API accepted the request, but the connection dropped before the answer',
        action:
          'Do not restart it by hand: reconcile the state in the external system by idempotency_key or tool_call_id',
      },
      {
        finding: 'The external API has no idempotency',
        action:
          'Move the write to TOOL_QUARANTINED, reconcile by hand, record the result in tool_inbox',
      },
      {
        finding: 'The Credential Broker does not issue a token',
        action: 'Check the broker and the token lifetime',
      },
    ],
    commands: [
      `-- substitute your schema\nSELECT status, count(*) FROM tool_inbox WHERE updated_at > now() - interval '1 hour' GROUP BY 1;`,
      `SELECT tool_call_id, tool_name, tenant_id, status, updated_at FROM tool_inbox WHERE status IN ('UNKNOWN_OUTCOME','TOOL_QUARANTINED') ORDER BY updated_at DESC LIMIT 50;`,
      `SELECT idempotency_key, count(*) FROM tool_inbox GROUP BY 1 HAVING count(*) > 1;`,
    ],
  },
  {
    id: '12',
    symptom: 'Spike of POLICY_DENIED in the Tool Gateway',
    stage: '6.2 Tool policies',
    where: 'The Tool Gateway audit log in Loki, OPA agent.tools metrics',
    findings: [
      {
        finding: 'Prompt injection: a forbidden tool, a foreign tenant_id or too large an amount',
        action:
          'Open the prompt and the chain in Langfuse; under attack, block the session or the user',
      },
      {
        finding: 'A new tool is not in the agent.tools allowlist',
        action: 'Update the policy and run opa test',
      },
      {
        finding: 'There are no audit records (the bypass path lost the telemetry too)',
        action:
          'Write the audit records to PostgreSQL next to tool_inbox, not only to Loki',
      },
    ],
    commands: [
      `{app="tool-gateway"} | json | decision="POLICY_DENIED" | line_format "{{.tenant_id}} {{.tool_name}} {{.reason}}"`,
      `sum by (tool_name) (count_over_time({app="tool-gateway"} | json | decision="POLICY_DENIED" [5m]))`,
    ],
  },
  {
    id: '13',
    symptom: 'Traces, metrics or logs have disappeared',
    stage: '7.1 Observability',
    where: 'otel-collector logs, otelcol_exporter_send_failed_spans',
    findings: [
      {
        finding: 'Langfuse is down or OTel slows the application',
        action: 'Telemetry must fail open: drop the buffer, export asynchronously',
      },
      {
        finding: 'The batch queue overflowed: full texts ended up in the traces',
        action: 'Truncate the attributes, write hashes and counters',
      },
      {
        finding: 'High cardinality: request_id or user_id in labels',
        action: 'Remove them from the labels, keep them in the logs and traces',
      },
    ],
    commands: [
      `{app="otel-collector"} |= "error"`,
      `rate(otelcol_exporter_send_failed_spans[5m])`,
      `curl -s localhost:9090/api/v1/status/tsdb | jq '.data.seriesCountByMetricName[:10]'`,
    ],
  },
  {
    id: '14',
    symptom: 'Answer quality dropped, there are no errors',
    stage: '8.1 Quality',
    where: 'Langfuse: scores by version, evals',
    findings: [
      {
        finding: 'The prompt, the model or the embeddings changed',
        action: 'Roll back the version, run the evals on the reference set',
      },
      {
        finding: 'The document set or the index changed',
        action: 'Check the index version and kb_epoch, run the control queries',
      },
      {
        finding: 'The Reranker went into bypass',
        action: 'Check reranker_bypass_total and the cause of the timeouts',
      },
    ],
    commands: [
      `rate(reranker_bypass_total[5m])`,
      `# Langfuse: compare the scores before and after the prompt or model version change`,
    ],
  },
  {
    id: '15',
    symptom: 'Token spend exploded',
    stage: '8.2 Cost',
    where: 'Spend by LiteLLM keys, cost by tenant in Langfuse',
    findings: [
      {
        finding: 'LLM Activity retries on timeout, each one is paid again',
        action: 'Align the timeout and maximum_attempts; do not retry long calls blindly',
      },
      {
        finding: 'An agent loop or a tenant without a budget',
        action: 'Budgets on LiteLLM virtual keys, a kill switch per tenant',
      },
      {
        finding: 'Bloated context: the history and RAG are not truncated',
        action: 'Truncate by tokens in the Context Builder',
      },
    ],
    commands: [`topk(5, sum by (tenant_id) (increase(<LiteLLM_spend_metric>[1h])))`],
  },
  {
    id: '16',
    symptom: 'Suspected leak between tenants or PII in logs',
    stage: '9.1 Leak',
    where: 'Tool Gateway audit, logs, traces, cached answers',
    findings: [
      {
        finding: 'An answer with the data of another tenant is confirmed',
        action: 'Containment first: close the path, turn off the cache, preserve the evidence',
      },
      {
        finding: 'The source: the cache, the ACL in RAG or a tool',
        action:
          'Identify the affected tenants and documents from the traces, clear the cache through kb_epoch',
      },
      {
        finding: 'PII in logs, traces or Temporal history',
        action:
          'Stop the writing, clean the stores, rotate the secrets, notify the responsible people',
      },
    ],
    commands: [
      `{app="fastapi"} | json | tenant_id="<tenant>" |= "<data_fragment>"`,
      `redis-cli INCR <tenant kb_epoch key>`,
    ],
  },
  {
    id: '17',
    symptom: 'Temporal or its database is unavailable',
    stage: '3.4 Temporal',
    where: 'Frontend healthcheck, Temporal database, worker errors',
    findings: [
      {
        finding: 'The frontend is unavailable, the workers lose the connection',
        action:
          'Check the service, the Temporal database and the network; the API must answer with an error, not hang',
      },
      {
        finding: 'The Temporal database is overloaded or out of space',
        action: 'Check the disk, the connections and the locks',
      },
      {
        finding: 'Requests were in flight',
        action: 'After recovery, reconcile the Running Workflows and the writes through tool_inbox',
      },
    ],
    commands: [
      `temporal operator cluster health`,
      `temporal workflow count --query 'ExecutionStatus="Running"'`,
    ],
  },
  {
    id: '18',
    symptom: 'Document ingestion failures: parsing, duplicates, index lag',
    stage: '5.3 Ingestion',
    where: 'The agent-heavy queue, parser logs, index lag',
    findings: [
      {
        finding: 'The parser crashes on PDF or scans',
        action: 'Quarantine the problem files, do not block the rest',
      },
      {
        finding: 'Duplicate chunks after a repeated upload',
        action: 'Deduplicate by content hash',
      },
      {
        finding: 'The document permissions changed, the index is behind',
        action: 'Force an ACL refresh and check the lag',
      },
    ],
    commands: [
      `-- substitute your schema\nSELECT doc_id, content_hash, count(*) FROM chunks GROUP BY 1,2 HAVING count(*) > 1 LIMIT 20;`,
    ],
  },
  {
    id: '19',
    symptom: 'Simple causes: certificates, JWKS, clocks, tokens',
    stage: '1.4 Infrastructure',
    where: 'TLS errors and 401 after key rotation',
    findings: [
      {
        finding: 'The certificate expired or did not renew',
        action: 'Check the expiry date and reissue it',
      },
      {
        finding: 'JWKS rotation: the clients still hold the old kid',
        action: 'Publish the old and the new key during the rotation',
      },
      {
        finding: 'Clock drift (exp and nbf in the JWT)',
        action: 'Check NTP on the nodes',
      },
    ],
    commands: [
      `echo | openssl s_client -connect <host>:443 -servername <host> 2>/dev/null | openssl x509 -noout -dates`,
      `chronyc tracking`,
    ],
  },
  {
    id: '20',
    symptom: 'PostgreSQL: locks, disk, WAL, replica lag',
    stage: '5.4 PostgreSQL',
    where: 'pg_stat_activity, pg_locks, disk, replication',
    findings: [
      {
        finding: 'Long transactions or locks',
        action: 'Find the blocking pid, terminate it after assessing the consequences',
      },
      {
        finding: 'The disk or the WAL is filling up',
        action: 'Free space, check the replication slots and the archiving',
      },
      {
        finding: 'Replica lag: revoked permissions are still visible in RAG',
        action: 'Read the ACL from the primary or limit the allowed lag',
      },
    ],
    commands: [
      `SELECT pid, pg_blocking_pids(pid) AS blocked_by, left(query,80) FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0;`,
      `SELECT application_name, replay_lag FROM pg_stat_replication;`,
      `SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS retained FROM pg_replication_slots;`,
    ],
  },
  {
    id: '21',
    symptom: 'One tenant floods the queue or the LLM limits',
    stage: '3.5 Noisy neighbor',
    where: 'Metrics by tenant_id, Task Queue, LiteLLM',
    findings: [
      {
        finding: 'One tenant_id accounts for most of the requests',
        action:
          'Limit the concurrency and the quota of the tenant, block it temporarily if needed',
      },
      {
        finding: 'Shared queues and LLM keys without per-tenant limits',
        action: 'Separate queues or per-tenant limits, budgets on the LiteLLM keys',
      },
    ],
    commands: [
      `topk(5, sum by (tenant_id) (rate(http_requests_total[5m])))`,
      `# requires the Search Attribute tenant_id\ntemporal workflow list --query 'ExecutionStatus="Running" AND tenant_id="<tenant>"'`,
    ],
  },
];

/**
 * How a component behaves when it fails: it refuses the request, or it lets
 * the request through without itself.
 *
 * @type {{ name: string, mode: 'closed' | 'bypass', effect: string, symptoms: string[] }[]}
 */
export const FAILURE_MODES = [
  {
    name: 'WAF, Nginx, Auth, OPA',
    mode: 'closed',
    effect: 'Failure returns 401, 403, 503: isolation matters more than availability',
    symptoms: ['0', '1', '12'],
  },
  {
    name: 'Presidio',
    mode: 'closed',
    effect: '503: PII does not leave for the external LLM',
    symptoms: ['2'],
  },
  {
    name: 'Redis: idempotency and quotas',
    mode: 'closed',
    effect: '503: protection from duplicates and overspend',
    symptoms: ['1'],
  },
  {
    name: 'Redis: L1 and L2 cache',
    mode: 'bypass',
    effect: 'The request goes to Temporal without the cache',
    symptoms: ['3', '4'],
  },
  {
    name: 'Reranker',
    mode: 'bypass',
    effect: 'Top-K from pure RRF',
    symptoms: ['10'],
  },
  {
    name: 'Tool Gateway write audit',
    mode: 'closed',
    effect: 'The action is not performed if the audit record is not written',
    symptoms: ['12'],
  },
  {
    name: 'OTel, Langfuse, Loki',
    mode: 'bypass',
    effect: 'Telemetry is dropped, the logic works',
    symptoms: ['13'],
  },
];

/** What to do first, by the severity that was marked. */
export const SEVERITY_NOTES = [
  'Critical incident: containment first (close the path, enable the kill switch, preserve the evidence), diagnosis later. Assign an incident lead and a communication channel.',
  'Assign an incident lead and a communication channel, with updates every 15–30 minutes.',
  'Work the plan and record the steps in the report.',
];

/** The lead for an agent that burns money or breaks a policy. */
export const KILL_SWITCH =
  'Kill switch: block the problem tool_name or tenant_id through a fast flag or the OPA data API (a policy bundle is not delivered instantly). Return the refusal as a non-retryable error, otherwise the Activities go into retries. Cancel the Workflows that are already running separately.';

/** Where to look first, by the blast radius that was marked. */
export const SCOPE_NOTES = [
  'Global problem: look for the shared node (Nginx, OPA, Redis, Temporal, LiteLLM, PostgreSQL) and the last change.',
  'Local problem: look at the policies, quotas and data of this tenant_id or tool.',
  'Single case: open the trace by request_id and trace_id in Langfuse or OTel.',
];

/** What to do about each recent change. */
export const RECENT_CHANGES = [
  'Roll back the worker if the Workflows have not advanced on the new code; otherwise fix forward through workflow.patched() or Worker Versioning.',
  'Run opa test and roll back the policy bundle.',
  'Restore the previous model alias or prompt version in LiteLLM.',
  'Check the vector dimension and the kb_epoch value.',
];

/** Queries that find one request across every service. */
export const CROSS_SEARCH = [
  `{app=~"nginx|fastapi|tool-gateway"} | json | request_id="<id>"`,
  `# requires the Search Attribute request_id\ntemporal workflow list --query 'request_id="<id>"'`,
];

/** What makes an incident worse, whatever the symptom. */
export const DO_NOT = [
  'Do not run FLUSHALL or FLUSHDB in Redis: token_map and idempotency keys will be lost.',
  'Do not restart workers blindly and do not terminate a Workflow with an unfinished write without reconciling.',
  'Do not disable fail-closed components (Presidio, OPA, quotas) for availability.',
  'Do not repeat a write manually before reconciling by idempotency_key.',
  'Do not clean logs and traces until the evidence is preserved.',
];

/**
 * The ids of the symptoms that are marked, in the order of the list.
 *
 * @param {Record<string, string[]>} answers
 * @returns {string[]}
 */
export function selected(answers) {
  const marked = answers.sy ?? [];
  return SYMPTOMS.filter((s) => marked.includes(s.id)).map((s) => s.id);
}

/**
 * Turn the answers into a plan.
 *
 * @param {Record<string, string[]>} answers Values as strings, by question id.
 * @returns {{
 *   leads: { alert: boolean, text: string }[],
 *   blocks: (Symptom & { confirmed: Symptom['findings'], todo: Symptom['findings'] })[],
 *   hits: boolean[],
 * }}
 */
export function build(answers) {
  const get = (id) => answers[id] ?? [];
  const has = (id, value) => get(id).includes(String(value));

  /** @type {{ alert: boolean, text: string }[]} */
  const leads = [];

  const severity = get('sv')[0];
  if (severity !== undefined) {
    leads.push({ alert: severity === '0', text: SEVERITY_NOTES[Number(severity)] });
  }
  if (has('lp', 0)) leads.push({ alert: true, text: KILL_SWITCH });

  const scope = get('sc')[0];
  if (scope !== undefined && Number(scope) < 3) {
    leads.push({ alert: false, text: SCOPE_NOTES[Number(scope)] });
  }
  for (const change of get('dp').filter((x) => Number(x) < 4)) {
    leads.push({ alert: false, text: `Recent change: ${RECENT_CHANGES[Number(change)]}` });
  }

  const blocks = SYMPTOMS.filter((s) => has('sy', s.id)).map((s) => {
    const confirmed = s.findings.filter((f, j) => has('ck', `${s.id}.${j}`));
    const todo = s.findings.filter((f, j) => !has('ck', `${s.id}.${j}`));
    return { ...s, confirmed, todo };
  });

  const hits = FAILURE_MODES.map((m) => m.symptoms.some((id) => has('sy', id)));

  return { leads, blocks, hits };
}

/**
 * The plan as Markdown, for the incident timeline or a postmortem.
 *
 * @param {Record<string, string[]>} answers
 * @returns {string}
 */
export function markdown(answers) {
  const m = build(answers);
  const lines = ['# Incident report\n'];

  for (const lead of m.leads) lines.push(`- ${lead.text}`);

  for (const block of m.blocks) {
    lines.push(`\n## ${block.stage}: ${block.symptom}\nWhere to look: ${block.where}\n`);
    for (const f of block.confirmed) lines.push(`- [x] ${f.finding}. Action: ${f.action}`);
    for (const f of block.todo) lines.push(`- [ ] ${f.finding}. If yes: ${f.action}`);
    lines.push('\n```\n' + block.commands.join('\n\n') + '\n```');
  }

  lines.push('\n## What not to do\n' + DO_NOT.map((x) => `- ${x}`).join('\n'));

  return lines.join('\n') + '\n';
}

/**
 * Read the answers out of a URL hash.
 *
 * @param {string} hash
 * @returns {Record<string, string[]>}
 */
export function readAnswers(hash) {
  /** @type {Record<string, string[]>} */
  const answers = {};
  const context = new Map(CONTEXT.map((q) => [q.id, q]));
  const symptoms = new Map(SYMPTOMS.map((s) => [s.id, s]));
  const isIndex = (value, length) => /^\d+$/.test(value) && Number(value) < length;

  new URLSearchParams(hash.startsWith('#') ? hash.slice(1) : hash).forEach((raw, id) => {
    if (!raw) return;

    if (context.has(id)) {
      const values = raw.split(',').filter((v) => isIndex(v, context.get(id).options.length));
      if (values.length) answers[id] = values;
      return;
    }

    if (id === 'sy') {
      const values = raw.split(',').filter((v) => symptoms.has(v));
      if (values.length) answers.sy = values;
      return;
    }

    if (id === 'ck') {
      const values = raw.split(',').filter((v) => {
        const [symptom, finding] = v.split('.');
        const s = symptoms.get(symptom);
        return Boolean(s) && isIndex(finding ?? '', s.findings.length);
      });
      if (values.length) answers.ck = values;
    }
  });

  return answers;
}

export { choose, writeHash };
