// Reading a saved chip filter. Run by `inv test` with `node --test`.
const test = require("node:test");
const assert = require("node:assert");
const { parseHidden } = require("../../src/odas/static/filter_store.js");

test("a saved choice hides the values it names", () => {
    assert.deepStrictEqual(parseHidden('["log","uit"]'), ["log", "uit"]);
});

test("nothing saved, or something unreadable, hides nothing", () => {
    assert.deepStrictEqual(parseHidden(null), []);
    assert.deepStrictEqual(parseHidden("{oops"), []);
    assert.deepStrictEqual(parseHidden('{"log":true}'), []);
});
