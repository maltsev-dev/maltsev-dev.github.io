// What to build: the page of the agent architecture builder.
import { QUESTIONS, build, markdown, readAnswers } from '../lib/agentic/builder.js';
import { renderArchitecture } from '../lib/agentic/render.js';
import { startTool } from './agentic-tool.js';

startTool({
  questions: QUESTIONS,
  readAnswers,
  build,
  markdown,
  render: renderArchitecture,
  value: Number,
  filename: 'architecture.md',
  progress: (model) => `Answered ${QUESTIONS.length - model.open.length} of ${QUESTIONS.length}.`,
});
