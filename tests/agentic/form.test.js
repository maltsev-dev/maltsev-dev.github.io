import test from 'node:test';
import assert from 'node:assert/strict';
import { choose, readHash, writeHash } from '../../src/lib/agentic/form.js';

const SINGLE = { id: 'sv', multi: false, options: ['a', 'b', 'c'] };
const MULTI = { id: 'dp', multi: true, none: 2, options: ['a', 'b', 'None of these'] };
const PLAIN_MULTI = { id: 'fmt', multi: true, options: ['a', 'b'] };

test('a single-answer question keeps one answer and replaces the previous one', () => {
  let answers = choose({}, [SINGLE], 'sv', '1', true);
  assert.deepEqual(answers, { sv: ['1'] });
  answers = choose(answers, [SINGLE], 'sv', '2', true);
  assert.deepEqual(answers, { sv: ['2'] });
});

test('clearing the last answer of a question removes the key', () => {
  const answers = choose({ sv: ['1'] }, [SINGLE], 'sv', '1', false);
  assert.deepEqual(answers, {});
  assert.equal('sv' in answers, false);
});

test('a multi-answer question accumulates answers in the order they were given', () => {
  let answers = choose({}, [PLAIN_MULTI], 'fmt', '1', true);
  answers = choose(answers, [PLAIN_MULTI], 'fmt', '0', true);
  assert.deepEqual(answers, { fmt: ['1', '0'] });
  answers = choose(answers, [PLAIN_MULTI], 'fmt', '1', false);
  assert.deepEqual(answers, { fmt: ['0'] });
});

test('"None of these" clears the other answers of its question', () => {
  const answers = choose({ dp: ['0', '1'] }, [MULTI], 'dp', '2', true);
  assert.deepEqual(answers, { dp: ['2'] });
});

test('an answer clears "None of these"', () => {
  let answers = choose({ dp: ['2'] }, [MULTI], 'dp', '0', true);
  assert.deepEqual(answers, { dp: ['0'] });
  answers = choose(answers, [MULTI], 'dp', '1', true);
  assert.deepEqual(answers, { dp: ['0', '1'] });
});

test('clearing "None of these" empties the question', () => {
  const answers = choose({ dp: ['2'] }, [MULTI], 'dp', '2', false);
  assert.deepEqual(answers, {});
});

test('"None of these" is recognised when the answers are numbers', () => {
  let answers = choose({ dp: [0, 1] }, [MULTI], 'dp', 2, true);
  assert.deepEqual(answers, { dp: [2] });
  answers = choose(answers, [MULTI], 'dp', 1, true);
  assert.deepEqual(answers, { dp: [1] });
});

test('choose does not mutate the answers it is given', () => {
  const before = { dp: ['0'] };
  const after = choose(before, [MULTI], 'dp', '1', true);
  assert.deepEqual(before, { dp: ['0'] });
  assert.notEqual(after, before);
});

test('choose ignores a question it does not know', () => {
  const before = { sv: ['1'] };
  assert.equal(choose(before, [SINGLE], 'nope', '0', true), before);
});

test('readHash reads the answers out of a URL hash', () => {
  const questions = [SINGLE, MULTI];
  assert.deepEqual(readHash('#sv=1&dp=0,2', questions), { sv: ['1'], dp: ['0', '2'] });
  assert.deepEqual(readHash('sv=0', questions), { sv: ['0'] });
  assert.deepEqual(readHash('', questions), {});
  assert.deepEqual(readHash('#', questions), {});
});

test('readHash drops what no question can hold', () => {
  const questions = [SINGLE, MULTI];
  assert.deepEqual(readHash('#sv=1&zz=0&dp=9,-1,x,&sv=2', questions), { sv: ['2'] });
});

test('writeHash writes the answers and reads back to the same object', () => {
  const answers = { sv: ['1'], dp: ['0', '2'] };
  assert.equal(writeHash(answers), 'sv=1&dp=0,2');
  assert.equal(writeHash({}), '');
  assert.deepEqual(readHash(writeHash(answers), [SINGLE, MULTI]), answers);
});
