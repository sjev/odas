// The confirm step of a mention. Run by `inv test` with `node --test`.
const test = require("node:test");
const assert = require("node:assert");
const { handlesIn, recipients } = require("../../src/odas/static/mention_confirm.js");

const people = [
    { handle: "team", naam: "Het hele team", team: false },
    { handle: "John.Travolta", naam: "John Travolta", team: true },
    { handle: "Uma.Thurman", naam: "Uma Thurman", team: true },
    { handle: "Vincent.van.Gogh", naam: "Vincent van Gogh", team: false },
];

test("handles skip addresses and drop a closing full stop", () => {
    assert.deepStrictEqual(handlesIn("Mail a@b.nl of @Uma.Thurman. Dank, @uma.thurman!"), ["Uma.Thurman"]);
});

test("team names each team member, and a person named twice is listed once", () => {
    const who = recipients("@team en @Uma.Thurman", people).map(p => p.naam);

    assert.deepStrictEqual(who, ["John Travolta", "Uma Thurman"]);
});

test("an unknown name lists no one", () => {
    const who = recipients("@Vincent.van.Gogh en @Niemand", people);

    assert.deepStrictEqual(who.map(p => p.naam), ["Vincent van Gogh"]);
});
