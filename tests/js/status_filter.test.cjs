// Which cases a status badge hides. Run by `inv test` with `node --test`.
const test = require("node:test");
const assert = require("node:assert");
const { isHidden, toggled } = require("../../src/odas/static/status_filter.js");

const offered = ["nieuw", "afgerond"];

test("a badge that is off hides the cases with its status, and no other", () => {
    assert.strictEqual(isHidden("afgerond", offered, ["afgerond"]), true);
    assert.strictEqual(isHidden("nieuw", offered, ["afgerond"]), false);
});

test("a case without a status, or with one that has no badge here, always shows", () => {
    assert.strictEqual(isHidden(undefined, offered, ["afgerond"]), false);
    assert.strictEqual(isHidden("wacht", offered, ["wacht"]), false);
});

test("a click turns a status off, and a second click turns it on again", () => {
    assert.deepStrictEqual(toggled([], "nieuw"), ["nieuw"]);
    assert.deepStrictEqual(toggled(["nieuw"], "nieuw"), []);
});

test("a click keeps a choice made on another tab", () => {
    assert.deepStrictEqual(toggled(["wacht"], "nieuw"), ["wacht", "nieuw"]);
});
