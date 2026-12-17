// Reading the saved log filter. Run by `inv test` with `node --test`.
const test = require("node:test");
const assert = require("node:assert");
const { parseHidden } = require("../../src/odas/static/log_filter.js");

const types = ["in", "uit", "log"];

test("a saved choice hides the directions it names", () => {
    assert.deepStrictEqual(parseHidden('["log","uit"]', types), ["log", "uit"]);
});

test("nothing saved, or something unreadable, hides nothing", () => {
    assert.deepStrictEqual(parseHidden(null, types), []);
    assert.deepStrictEqual(parseHidden("{oops", types), []);
    assert.deepStrictEqual(parseHidden('{"log":true}', types), []);
});

test("a direction this page has no chip for is ignored", () => {
    assert.deepStrictEqual(parseHidden('["log","in"]', ["in", "uit"]), ["in"]);
});
