/** Checks clipboard success, failure, unavailable APIs, and invalid targets. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");
const source = fs.readFileSync(path.join(__dirname, "..", "copy.js"), "utf8");

function fixture(clipboard, target = { textContent: "  A useful prompt.  " }) {
  const classes = new Set();
  const button = {
    textContent: "Copy prompt",
    disabled: false,
    classList: { add: (value) => classes.add(value) },
    getAttribute: () => "prompt",
    addEventListener: (_, listener) => {
      button.click = listener;
    },
  };
  const timers = new Map();
  let nextTimer = 0;
  vm.runInNewContext(source, {
    navigator: { clipboard },
    document: {
      querySelectorAll: () => [button],
      getElementById: () => target,
    },
    clearTimeout: (id) => timers.delete(id),
    setTimeout: (callback) => {
      timers.set(++nextTimer, callback);
      return nextTimer;
    },
  });
  return { button, classes, timers };
}

test("copies only visible text and restores its label", async () => {
  const copied = [];
  const { button, classes, timers } = fixture({
    writeText: async (text) => copied.push(text),
  });
  assert.ok(classes.has("is-ready"));
  await button.click();
  assert.deepEqual(copied, ["A useful prompt."]);
  assert.equal(button.textContent, "Copied");
  assert.equal(button.disabled, false);
  await button.click();
  assert.equal(timers.size, 1);
  [...timers.values()][0]();
  assert.equal(button.textContent, "Copy prompt");
});

test("clipboard denial leaves manual copying available", async () => {
  const { button } = fixture({
    writeText: async () => {
      throw new Error("Denied");
    },
  });
  await button.click();
  assert.equal(button.textContent, "Select the text to copy");
  assert.equal(button.disabled, false);
});

test("unavailable clipboard and missing targets are not enhanced", () => {
  for (const result of [
    fixture(undefined),
    fixture({ writeText: async () => {} }, null),
  ]) {
    assert.equal(result.classes.size, 0);
    assert.equal(result.button.click, undefined);
  }
});
