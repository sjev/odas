// The hint list behind `@`. Run by `inv test` with `node --test`.
const test = require("node:test");
const assert = require("node:assert");
const { activeQuery, filterPeople, insertHandle } = require("../../src/odas/static/mention.js");

const people = [
    { handle: "Uma.Thurman", naam: "Uma Thurman" },
    { handle: "Vincent.van.Gogh", naam: "Vincent van Gogh" },
];

test("a lone @ opens the list with everyone", () => {
    const active = activeQuery("Graag @", 7);

    assert.deepStrictEqual(active, { start: 6, query: "" });
    assert.deepStrictEqual(filterPeople(people, active.query), people);
});

test("each letter filters, on the handle or anywhere in the name", () => {
    assert.deepStrictEqual(filterPeople(people, "um").map(p => p.handle), ["Uma.Thurman"]);
    assert.deepStrictEqual(filterPeople(people, "gogh").map(p => p.handle), ["Vincent.van.Gogh"]);
});

test("an address is no mention", () => {
    assert.strictEqual(activeQuery("mail a@b", 8), null);
});

test("picking replaces the typed part and puts the caret after the handle", () => {
    const text = "Graag @um lezen";

    assert.deepStrictEqual(insertHandle(text, 6, 9, "Uma.Thurman"), {
        text: "Graag @Uma.Thurman lezen",
        caret: 18,
    });
    assert.deepStrictEqual(insertHandle("@um", 0, 3, "Uma.Thurman"), {
        text: "@Uma.Thurman ",
        caret: 13,
    });
});
