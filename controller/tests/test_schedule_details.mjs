import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

const template = await readFile(new URL('../app/templates/index.html', import.meta.url), 'utf8');
const start = template.indexOf('function closeRuleDetails(');
const end = template.indexOf('function drawSched()', start);
const timeoutMatch = template.match(/const RULE_DETAILS_TIMEOUT_MS=(\d+);/);
assert.notEqual(start, -1, 'schedule details close function exists');
assert.notEqual(end, -1, 'schedule renderer exists');
assert.ok(timeoutMatch, 'schedule details timeout is configured');
const functions = template.slice(start, end);

function createHarness() {
  const timers = new Map();
  const cleared = [];
  const focused = [];
  let nextTimerId = 1;
  let drawCount = 0;
  const context = {
    S: {},
    openRule: null,
    ruleTimer: null,
    RULE_DETAILS_TIMEOUT_MS: Number(timeoutMatch[1]),
    setTimeout(callback, delay) {
      const id = nextTimerId++;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeout(id) {
      cleared.push(id);
      timers.delete(id);
    },
    $() {
      return { classList: { contains: () => false } };
    },
    drawSched() {
      drawCount++;
    },
    document: {
      querySelector(selector) {
        return { focus: () => focused.push(selector) };
      },
    },
  };
  vm.createContext(context);
  vm.runInContext(`${functions};globalThis.actions={toggleRuleDetails,closeRuleDetails};`, context);
  return {
    actions: context.actions,
    timers,
    cleared,
    focused,
    draws: () => drawCount,
  };
}

test('schedule rules stay open for two minutes and then close', () => {
  const harness = createHarness();
  harness.actions.toggleRuleDetails(2);
  assert.equal(harness.draws(), 1);
  assert.equal(harness.timers.size, 1);
  const [timerId, timer] = harness.timers.entries().next().value;
  assert.equal(timer.delay, Number(timeoutMatch[1]));
  assert.equal(timer.delay, 2 * 60 * 1000);
  timer.callback();
  assert.equal(harness.draws(), 2);
  assert.ok(harness.cleared.includes(timerId));
});

test('activating the same night again closes its rules early', () => {
  const harness = createHarness();
  harness.actions.toggleRuleDetails(3);
  const [timerId] = harness.timers.keys();
  harness.actions.toggleRuleDetails(3);
  assert.equal(harness.draws(), 2);
  assert.equal(harness.timers.size, 0);
  assert.ok(harness.cleared.includes(timerId));
  assert.equal(harness.focused.at(-1), '[data-rule-trigger="3"]');
});

test('the explicit close control closes details and restores trigger focus', () => {
  const harness = createHarness();
  harness.actions.toggleRuleDetails(1);
  harness.actions.closeRuleDetails(true);
  assert.equal(harness.draws(), 2);
  assert.equal(harness.timers.size, 0);
  assert.equal(harness.focused.at(-1), '[data-rule-trigger="1"]');
});

test('opening another night replaces the old close timer', () => {
  const harness = createHarness();
  harness.actions.toggleRuleDetails(1);
  const [oldTimerId] = harness.timers.keys();
  harness.actions.toggleRuleDetails(2);
  assert.equal(harness.timers.size, 1);
  assert.ok(harness.cleared.includes(oldTimerId));
});

test('schedule detail markup includes a labeled Close button', () => {
  assert.match(template, /aria-label="Close schedule rules"/);
  assert.match(template, /aria-expanded="\$\{expanded\}"/);
});
